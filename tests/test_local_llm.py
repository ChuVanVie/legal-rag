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
