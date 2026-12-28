import pytest

from legal_rag.subject import other_subject

CAR = "Điều 5. Xử phạt người điều khiển xe ô tô và các loại xe tương tự xe ô tô vi phạm quy tắc giao thông đường bộ"
MOTO = "Điều 6. Xử phạt người điều khiển xe mô tô, xe gắn máy (kể cả xe máy điện), các loại xe tương tự xe mô tô vi phạm quy tắc giao thông đường bộ"
MACHINE = "Điều 7. Xử phạt người điều khiển máy kéo, xe máy chuyên dùng vi phạm quy tắc giao thông đường bộ"
BIKE = "Điều 8. Xử phạt người điều khiển xe đạp, xe đạp máy (kể cả xe đạp điện), người điều khiển xe thô sơ khác vi phạm quy tắc"
WALK = "Điều 9. Xử phạt người đi bộ vi phạm quy tắc giao thông đường bộ"


@pytest.mark.parametrize("question, kept", [
    ("Uống rượu bia lái xe máy bị phạt bao nhiêu?", [MOTO]),
    ("Xe hơi vượt đèn đỏ?", [CAR]),
    ("Xe máy chuyên dùng chạy sai làn?", [MACHINE]),
    ("Đi bộ sang đường khi đèn đỏ?", [WALK]),
    ("Xe máy đâm vào người đi xe đạp?", [MOTO, BIKE]),
    ("Vượt đèn đỏ bị phạt bao nhiêu?", [CAR, MOTO, MACHINE, BIKE, WALK]),  # không nêu loại xe thì giữ hết
])
def test_chi_giu_dieu_dung_loai_xe(question, kept):
    assert [t for t in (CAR, MOTO, MACHINE, BIKE, WALK) if not other_subject(question, t)] == kept


@pytest.mark.parametrize("title", [
    "Điều 21. Xử phạt các hành vi vi phạm quy định về điều kiện của người điều khiển xe cơ giới",
    "Điều 10. Cấp đăng ký, biển số xe ô tô",
])
def test_dieu_chung_va_dieu_khong_phai_xu_phat_duoc_giu(title):
    assert not other_subject("Xe máy không có biển số?", title)
