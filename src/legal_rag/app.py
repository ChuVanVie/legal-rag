"""API và trang hỏi đáp chạy trên máy (giai đoạn 7).

    uv run python -m legal_rag.app            # mở http://127.0.0.1:8000

    GET  /search?q=...&k=5   tìm điều luật, vài chục ms
    POST /ask {"question"}   trả lời có trích dẫn, khoảng 2-4 phút trên CPU, mỗi lúc một câu
    GET  /progress           câu đang chạy đã tới đâu, kèm các đoạn luật model đang chép
    GET  /examples           câu mẫu, và câu nào đã có sẵn trong cache nên trả lời ngay
    GET  /health

Dùng đúng cấu hình đã chốt: retrieval E39 (E37 nếu máy chưa có model fine-tune), prompt v3, k = 5, điều luật hạng 1 đứng cuối (docs/05 mục G6).
Model sinh (5-6 GB RAM) chỉ được bật khi có câu hỏi đầu tiên chưa nằm trong cache và tắt cùng với app.
Chỉ nghe ở 127.0.0.1: chưa có đăng nhập hay giới hạn tần suất, không mở ra mạng.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from legal_rag import data as D
from legal_rag import laws, trace
from legal_rag.chunking import doc_label
from legal_rag.everyday import expand
from legal_rag.generate import SYSTEM_V3, AnswerV3, CachedClient, build_prompt, fit_diem, generate_v3
from legal_rag.local_llm import LocalAPI
from legal_rag.retrievers.dense import MODELS_DIR
from legal_rag.scope import doc_scopes
from legal_rag.subject import other_subject


def pick_retrieval(models_dir: Path = MODELS_DIR) -> tuple[Path, float]:
    """(config, ngưỡng cảnh báo). Model fine-tune không nằm trong git, máy chưa có thì dùng E37 với e5 gốc.

    Điểm hạng 1 dưới ngưỡng thì dễ tìm trượt. Mỗi ngưỡng gắn với đúng một cấu hình, đổi retrieval thì phải chọn lại
    (docs/05 mục G8 và E39). Trên dev, câu bị cờ trượt 25% với E39 và 32% với E37; câu không bị cờ là 3% và 5%.
    """
    tuned = (models_dir / "e5-small-ft-ep2" / "model.safetensors").exists()
    return D.ROOT / "experiments" / "configs" / ("E39.yaml" if tuned else "E37.yaml"), 3.30 if tuned else 3.25


RETRIEVAL, UNSURE_BELOW = pick_retrieval()
MODEL, K, MAX_WORDS = "gemma-4-e4b-q4", 5, 400  # MAX_WORDS và prompt v3: xem PROMPTS trong generate.py
STATIC = Path(__file__).parent / "static"
EXAMPLES = [
    "Xe máy không đội mũ bảo hiểm bị phạt bao nhiêu?",
    "Hiệu lực pháp lý của di chúc miệng khi người lập di chúc phục hồi sức khỏe?",
    "Thủ đô của nước Pháp là thành phố nào?",
    "Gói thầu mua sắm hàng hóa 14 tỷ có được xem là gói thầu có quy mô nhỏ hay không?",
]


class Busy(Exception):
    pass


class LazyModel:
    """Chỉ bật llama-server khi thật sự phải gọi model; câu đã có trong cache không cần tới nó."""

    def __init__(self):
        self.api: LocalAPI | None = None
        self.on_text = None
        self.load_seconds = 0.0  # lần bật gần nhất mất bao lâu

    @property
    def messages(self) -> LocalAPI:
        if self.api is None:
            t0 = time.perf_counter()
            api = LocalAPI(MODEL, think=False)
            api.on_text = lambda t: self.on_text and self.on_text(t)
            api.__enter__()
            self.api = api
            self.load_seconds = time.perf_counter() - t0
        return self.api

    def close(self) -> None:
        if self.api:
            self.api.__exit__()
            self.api = None


def partial_quotes(draft: str) -> list[dict]:
    """Các đoạn đã và đang chép trong JSON model viết dở: [{source, text}]."""
    out = []
    for m in re.finditer(r'"source"\s*:\s*(\d+)\s*,\s*"text"\s*:\s*"((?:[^"\\]|\\.)*)', draft):
        try:
            out.append({"source": int(m[1]), "text": json.loads(f'"{m[2]}"')})
        except ValueError:  # đang dở một ký tự \uXXXX
            pass
    return out


class Assistant:
    """retriever cần có search(query, k); model cần có messages.parse và close()."""

    def __init__(self, corpus: dict[str, D.Article], retriever, model=None):
        self.corpus, self.retriever, self.model = corpus, retriever, model or LazyModel()
        self.client = CachedClient(MODEL, self.model, "none")
        self.scopes = doc_scopes(corpus)
        self._lock = threading.Lock()  # llama-server chỉ chạy một câu mỗi lúc, và CPU cũng chỉ đủ cho một
        self._ctx: list[str] = []
        self._draft = ""

    @classmethod
    def load(cls) -> Assistant:
        from legal_rag.experiment import build_retriever, load_config
        cfg = load_config(RETRIEVAL)
        if os.environ.get("QDRANT_URL"):  # vector nằm trong Qdrant, kết quả như nhau (docs/05 mục Q1)
            for c in cfg.retriever.components:
                if c.type == "dense":
                    c.backend = "qdrant"
        corpus, groups = laws.active(D.load_corpus(drop_aliases=cfg.drop_aliases))  # kho gốc và luật thêm sau
        return cls(corpus, build_retriever(cfg, corpus, groups))

    def _article(self, aid: str) -> dict:
        a = self.corpus[aid]
        return {"id": a.id, "document": doc_label(a.doc_id), "title": a.title, "text": a.text,
                "scope": self.scopes.get(a.doc_id, {})}

    def _hits(self, query: str, k: int) -> list[tuple[str, float]]:
        """k điều hạng cao nhất, sau khi bỏ các điều ghi rõ là dành cho loại xe khác."""
        hits = self.retriever.search(expand(query), k + 20)
        return ([h for h in hits if not other_subject(query, self.corpus[h[0]].title)] or hits)[:k]

    def search(self, query: str, k: int) -> dict:
        t0 = time.perf_counter()
        hits = self._hits(query, k)
        return {"seconds": round(time.perf_counter() - t0, 3), "unsure": not hits or hits[0][1] < UNSURE_BELOW,
                "results": [self._article(d) | {"rank": i, "score": round(float(s), 4)} for i, (d, s) in enumerate(hits, 1)]}

    def _cached(self, question: str, ctx: list[str]) -> bool:
        prompt = build_prompt(question, [self.corpus[d] for d in ctx], MAX_WORDS, fit_diem, expand(question))
        return self.client.key(SYSTEM_V3, prompt, AnswerV3) in self.client.cache

    def examples(self) -> list[dict]:
        ctx = lambda q: [d for d, _ in self._hits(q, K)][::-1]  # noqa: E731
        return [{"question": q, "ready": self._cached(q, ctx(q))} for q in EXAMPLES]

    def progress(self) -> dict:
        ctx, draft = self._ctx, self._draft
        quotes = [{"article_id": ctx[q["source"] - 1], "text": q["text"]}
                  for q in partial_quotes(draft) if 1 <= q["source"] <= len(ctx)]
        stage = "idle" if not self._lock.locked() else "reading" if not draft else "answering" if '"answer"' in draft else "quoting"
        return {"stage": stage, "quotes": quotes}

    def ask(self, question: str) -> dict:
        t0 = time.perf_counter()
        found = self.search(question, K)
        ctx = [r["id"] for r in found["results"]][::-1]  # hạng 1 đứng cuối, sát câu hỏi
        cached = self._cached(question, ctx)
        # câu có sẵn không cần model, nên trả lời được cả khi model đang bận câu khác
        if not cached and not self._lock.acquire(blocking=False):
            raise Busy
        first: list[float] = []  # lúc model viết ra chữ đầu tiên
        log = {"question": question, "model": MODEL, "retrieval": RETRIEVAL.stem, "status": "error", "answered": False, "cached": cached,
               "unsure": found["unsure"], "sources": [[r["id"], r["score"]] for r in found["results"]], "cited": [], "input_tokens": 0, "output_tokens": 0}
        steps = {"search": found["seconds"], "load": 0.0, "read": 0.0, "write": 0.0}

        def on_text(t: str) -> None:
            first or first.append(time.perf_counter())
            self._draft = t

        try:
            if not cached:  # không đụng tới tiến độ của câu đang chạy
                self._ctx, self._draft = ctx, ""
                self.model.load_seconds, self.model.on_text = 0.0, on_text
            t1 = time.perf_counter()
            g = generate_v3(self.client, question, [self.corpus[d] for d in ctx], MAX_WORDS, expand(question))
            ok = g.status == "ok"
            if first:
                steps["load"] = self.model.load_seconds
                steps |= {"read": first[0] - t1 - steps["load"], "write": time.perf_counter() - first[0]}
            log |= {"status": g.status, "answered": ok and g.found, "cited": g.cited if ok else [],
                    "input_tokens": g.input_tokens, "output_tokens": g.output_tokens}
            quotes = [{"article_id": ctx[q["source"] - 1], "text": q["text"]}
                      for q in g.quotes or [] if q["matches"] and q["valid"]]
            return {"status": g.status, "answered": ok and g.found, "answer": g.answer if ok else "",
                    "cited": g.cited if ok else [], "quotes": quotes if ok and g.found else [],
                    "sources": found["results"], "unsure": found["unsure"], "cached": cached,
                    "usage": {"search_seconds": found["seconds"], "generate_seconds": g.seconds,
                              "input_tokens": g.input_tokens, "output_tokens": g.output_tokens}}
        except (OSError, RuntimeError) as e:
            log["error"] = str(e)
            self.model.close()  # model hỏng thì tắt hẳn, câu sau bật lại từ đầu
            raise
        finally:
            steps["total"] = time.perf_counter() - t0
            trace.write(log | {"seconds": {k: round(v, 3) for k, v in steps.items()}})
            if not cached:
                self._lock.release()

    def close(self) -> None:
        self.model.close()


class AskIn(BaseModel):
    question: str = Field(min_length=3, max_length=500)


def create_app(assistant: Assistant | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.a = assistant or Assistant.load()
        yield
        app.state.a.close()

    app = FastAPI(title="Legal RAG", lifespan=lifespan)
    # chặn trang web khác trỏ tên miền của họ về 127.0.0.1 để đọc API này
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])

    app.mount("/static", StaticFiles(directory=STATIC), name="static")

    @app.get("/", include_in_schema=False)
    def page():
        return FileResponse(STATIC / "index.html")

    @app.get("/health")
    def health():
        return {"status": "ok", "articles": len(app.state.a.corpus), "model": MODEL}

    @app.get("/search")
    def search(q: str = Query(min_length=3, max_length=500), k: int = Query(K, ge=1, le=50)):
        return app.state.a.search(q, k)

    @app.get("/examples")
    def examples():
        return app.state.a.examples()

    @app.get("/progress")
    def progress():
        return app.state.a.progress()

    @app.post("/ask")
    def ask(body: AskIn):
        try:
            return app.state.a.ask(body.question.strip())
        except Busy:
            raise HTTPException(429, "Đang trả lời một câu khác, thử lại sau.") from None
        except (OSError, RuntimeError) as e:  # thiếu file model, hết RAM, server không lên
            raise HTTPException(503, f"Không chạy được model trên máy: {e}") from e

    return app


def main() -> None:
    import uvicorn
    p = argparse.ArgumentParser()
    p.add_argument("--host", default="127.0.0.1", help="chỉ đổi khi chạy trong container")
    p.add_argument("--port", type=int, default=8000)
    a = p.parse_args()
    uvicorn.run(create_app(), host=a.host, port=a.port)


if __name__ == "__main__":
    main()
