import json

import pytest

from legal_rag import data as D
from legal_rag.data import Article
from legal_rag.everyday import expand, legal_terms
from legal_rag.generate import build_prompt, fit_diem


@pytest.mark.parametrize("question, want", [
    ("Ô tô vượt đèn đỏ bị phạt bao nhiêu?", ["không chấp hành hiệu lệnh của đèn tín hiệu giao thông"]),
    ("Xe máy VƯỢT ĐÈN ĐỎ?", ["không chấp hành hiệu lệnh của đèn tín hiệu giao thông", "xe mô tô, xe gắn máy"]),
    ("Mất sổ đỏ thì làm sao?", ["giấy chứng nhận quyền sử dụng đất, quyền sở hữu nhà ở và tài sản khác gắn liền với đất"]),
    ("Nhậu xong lái ô tô", ["điều khiển xe trên đường mà trong máu hoặc hơi thở có nồng độ cồn"]),
])
def test_them_tu_cua_luat(question, want):
    assert legal_terms(question) == want
    assert expand(question).startswith(question + " ")


@pytest.mark.parametrize("question", [
    "Xe máy không đội mũ bảo hiểm bị phạt bao nhiêu?",   # câu mẫu trong app, không được đổi
    "Kinh doanh rượu bia cần điều kiện gì?",             # không lái xe
    "Quy định về lắp đặt đèn đỏ trên tàu cá?",           # không phải vượt đèn
    "Tốc độ xe máy tối đa trong khu dân cư?",            # "độ xe" nằm trong "tốc độ xe"
    "Thủ tục ly hôn?",
])
def test_cau_khong_lien_quan_giu_nguyen(question):
    assert expand(question) == question


def test_khong_lap_lai_tu_da_co():
    assert expand("Bằng lái (giấy phép lái xe) hết hạn?") == "Bằng lái (giấy phép lái xe) hết hạn?"


def test_chon_dung_khoan_dua_cho_model():
    other = "\n".join(f"{i}. Phạt tiền ô tô vượt quá tải trọng đèn đỏ mức {i}, {'chữ ' * 60}." for i in range(1, 9))
    a = Article("x+1", "x", "1", "Điều 1. Ô tô", other + "\n9. Phạt tiền 5 triệu:\na) Không chấp hành hiệu lệnh của đèn tín hiệu giao thông, " + "chữ " * 60)
    q = "Ô tô vượt đèn đỏ bị phạt bao nhiêu?"
    assert "hiệu lệnh" not in build_prompt(q, [a], 100, fit_diem)
    p = build_prompt(q, [a], 100, fit_diem, expand(q))
    assert "hiệu lệnh" in p and p.endswith(f"<cau_hoi>{q}</cau_hoi>")  # model vẫn đọc câu gốc


def test_bo_cau_hoi_doi_thuong():
    sets = json.loads((D.ROOT / "experiments" / "everyday_questions.json").read_text(encoding="utf-8"))
    qs = [x["q"] for s in sets.values() for x in s]
    assert (len(sets["design"]), len(sets["holdout"])) == (21, 22) and len(set(qs)) == 43
