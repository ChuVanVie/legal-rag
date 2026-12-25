import json

from legal_rag.generate import Answer
from legal_rag.local_llm import LocalAPI


def reply(content, finish="stop"):
    return {"choices": [{"finish_reason": finish, "message": {"content": content}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5}}


def test_doi_ket_qua_llama_sang_dang_cua_claude():
    api = LocalAPI("gemma-4-e4b-q4")
    r = api.convert(reply(json.dumps({"answer": "a", "found": True, "citations": [1]})), Answer)
    assert r.stop_reason == "end_turn" and r.parsed_output.citations == [1] and r.usage.input_tokens == 10


def test_bi_cat_hoac_json_hong_thi_khong_co_ket_qua():
    api = LocalAPI("gemma-4-e4b-q4")
    cut, bad = api.convert(reply('{"ans', "length"), Answer), api.convert(reply('{"answer": 1}'), Answer)
    assert (cut.stop_reason, cut.parsed_output) == ("max_tokens", None)
    assert (bad.stop_reason, bad.parsed_output) == ("bad_json", None)


def test_streaming_gop_lai_nhu_response_thuong():
    import json

    import pytest

    from legal_rag.local_llm import LocalAPI
    api, seen = LocalAPI("gemma-4-e4b-q4"), []
    api.on_text = seen.append
    ev = [{"choices": [{"delta": {"content": "a"}, "finish_reason": None}]}, {"choices": [{"delta": {"content": "b"}, "finish_reason": None}]},
          {"choices": [{"delta": {}, "finish_reason": "stop"}]}, {"choices": [], "usage": {"prompt_tokens": 3, "completion_tokens": 2}}]
    lines = [b"data: " + json.dumps(e).encode() + b"\n" for e in ev] + [b"\n", b"data: [DONE]\n"]
    r = api.read_stream(lines)
    assert seen == ["a", "ab"] and r["usage"]["prompt_tokens"] == 3
    assert r["choices"][0] == {"finish_reason": "stop", "message": {"content": "ab"}}
    with pytest.raises(RuntimeError):  # đứt giữa chừng không được coi là xong
        api.read_stream(lines[:2])


def test_llm_url_khong_bat_server(monkeypatch):
    from legal_rag import local_llm as L
    monkeypatch.setenv("LLM_URL", "http://llm:8080")
    monkeypatch.setattr(L.subprocess, "Popen", lambda *a, **k: 1 / 0)
    monkeypatch.setattr(L.LocalAPI, "_alive", lambda self: True)
    with L.LocalAPI("gemma-4-e4b-q4", think=False) as api:
        assert api.url == "http://llm:8080"
