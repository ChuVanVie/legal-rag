"""Model mở chạy trên máy (llama.cpp), miễn phí và không cần key. Thay cho Claude API ở giai đoạn 5.

File ở data/local_llm/ (không đưa lên git):
    llama/                          giải nén llama-<bản>-bin-win-cpu-x64.zip (github.com/ggml-org/llama.cpp)
    gemma-4-E4B_q4_0-it.gguf        huggingface.co/google/gemma-4-E4B-it-qat-q4_0-gguf (4,9 GB)

`LocalAPI` có cùng giao diện `messages.parse` mà CachedClient cần, nên cache và phần đánh giá dùng chung.
Server chỉ nghe ở 127.0.0.1 và tắt khi thoát khỏi khối `with`.
Đặt LLM_URL (dùng trong Docker Compose) thì gọi server đã chạy sẵn ở đó, không bật và không tắt gì.
"""

from __future__ import annotations

import json
import os
import secrets
import subprocess
import time
import urllib.error
import urllib.request
from types import SimpleNamespace

from pydantic import ValidationError

from legal_rag import data as D

LOCAL_DIR = D.PROCESSED_DIR.parent / "local_llm"
LOCAL_MODELS = {"gemma-4-e4b-q4": "gemma-4-E4B_q4_0-it.gguf"}
STOP = {"stop": "end_turn", "length": "max_tokens"}


class LocalAPI:
    def __init__(self, model: str, port: int = 8089, ctx: int = 12288, threads: int = 4, max_tokens: int = 1500, think: bool = True):
        self.model, self.max_tokens = model, max_tokens
        self.remote = os.environ.get("LLM_URL")
        self.url = self.remote or f"http://127.0.0.1:{port}"
        self.cmd = [str(LOCAL_DIR / "llama" / "llama-server.exe"), "-m", str(LOCAL_DIR / LOCAL_MODELS[model]),
                    "--host", "127.0.0.1", "--port", str(port), "-c", str(ctx), "-t", str(threads), "--parallel", "1"]
        if not think:  # Gemma vẫn suy nghĩ khi chỉ tắt bằng --reasoning off hay enable_thinking=false
            self.cmd += ["--reasoning-budget", "0"]
        self.key = secrets.token_hex(16)  # server mặc định cho mọi trang web trong trình duyệt gọi vào
        self.messages = self
        self.proc = None
        self.timings: list[dict] = []
        self.on_text = None  # hàm nhận toàn bộ phần đã viết, gọi sau mỗi token; đặt thì chuyển sang streaming

    def _alive(self) -> bool:
        try:
            with urllib.request.urlopen(f"{self.url}/health", timeout=2) as r:
                return r.status == 200
        except (urllib.error.URLError, OSError):
            return False

    def _wait(self) -> None:
        t0 = time.time()
        while not self._alive():
            if time.time() - t0 > 180:
                raise RuntimeError(f"model ở {self.url} chưa sẵn sàng")
            time.sleep(1)

    def __enter__(self) -> LocalAPI:
        if self.remote:
            self._wait()
            return self
        if self._alive():
            raise RuntimeError(f"đã có server khác ở {self.url}; tắt nó trước để chắc chắn đo đúng model")
        self.log = (LOCAL_DIR / "server.log").open("w", encoding="utf-8")
        self.proc = subprocess.Popen(self.cmd, stdout=self.log, stderr=subprocess.STDOUT,
                                     env=os.environ | {"LLAMA_API_KEY": self.key})
        try:
            t0 = time.time()
            while not self._alive():
                if self.proc.poll() is not None or time.time() - t0 > 180:
                    raise RuntimeError(f"llama-server không khởi động được, xem {self.log.name}")
                time.sleep(1)
        except BaseException:
            self.__exit__()
            raise
        return self

    def __exit__(self, *_) -> None:
        if self.remote:
            return
        self.proc.terminate()
        self.proc.wait(timeout=30)
        self.log.close()

    def parse(self, *, system, messages, output_format, max_tokens, **_):
        """Các tham số riêng của Claude (output_config…) bị bỏ qua."""
        body = {
            "messages": [{"role": "system", "content": system}, *messages],
            "max_tokens": min(max_tokens, self.max_tokens), "temperature": 0,
            "response_format": {"type": "json_schema", "json_schema": {
                "name": output_format.__name__, "strict": True, "schema": output_format.model_json_schema()}},
        }
        if self.on_text:
            body |= {"stream": True, "stream_options": {"include_usage": True}}
        req = urllib.request.Request(f"{self.url}/v1/chat/completions", json.dumps(body).encode(),
                                     {"Content-Type": "application/json", "Authorization": f"Bearer {self.key}"})
        with urllib.request.urlopen(req, timeout=1800) as r:
            return self.convert(self.read_stream(r) if self.on_text else json.load(r), output_format)

    def read_stream(self, lines) -> dict:
        """Gộp các mẩu streaming thành một response như khi không streaming."""
        text, finish, last = "", None, {}
        for line in lines:
            if not line.startswith(b"data: ") or line.strip() == b"data: [DONE]":
                continue
            d = json.loads(line[6:])
            if "error" in d:
                raise RuntimeError(f"llama-server: {d['error']}")
            last |= {k: d[k] for k in ("usage", "timings") if d.get(k)}
            for c in d.get("choices", []):
                finish = c.get("finish_reason") or finish
                if delta := c["delta"].get("content"):
                    text += delta
                    self.on_text(text)
        if finish is None or "usage" not in last:
            raise RuntimeError("llama-server ngắt giữa chừng")
        return last | {"choices": [{"finish_reason": finish, "message": {"content": text}}]}

    def convert(self, r: dict, schema):
        c = r["choices"][0]
        self.timings.append(r.get("timings", {}))
        stop, out = STOP.get(c["finish_reason"], c["finish_reason"]), None
        if stop == "end_turn":
            try:
                out = schema.model_validate_json(c["message"]["content"])
            except ValidationError:
                stop = "bad_json"
        u = r["usage"]
        return SimpleNamespace(stop_reason=stop, parsed_output=out,
                               usage=SimpleNamespace(input_tokens=u["prompt_tokens"], output_tokens=u["completion_tokens"]))
