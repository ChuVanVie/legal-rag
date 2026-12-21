from __future__ import annotations

from typing import Protocol


class Retriever(Protocol):
    """Giao diện chung (docs/04-cong-nghe.md mục 1)."""

    def search(self, query: str, k: int) -> list[tuple[str, float]]:
        """[(article_id, score)], điểm cao đứng trước."""
        ...

    def search_many(self, queries: list[str], k: int) -> list[list[tuple[str, float]]]:
        """Tìm nhiều câu một lúc (nhanh hơn). Mặc định gọi search từng câu."""
        ...
