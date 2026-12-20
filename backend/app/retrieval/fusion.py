"""Hợp nhất xếp hạng Dense và BM25 bằng Reciprocal Rank Fusion."""

from __future__ import annotations

from collections.abc import Sequence

RRF_K = 60


def reciprocal_rank_fusion(
    rankings: Sequence[Sequence[str]], *, k: int = RRF_K
) -> dict[str, float]:
    """Điểm RRF theo chunk_id: tổng 1/(k + hạng) qua các bảng xếp hạng (hạng từ 1).

    Mỗi bảng xếp hạng đã theo thứ tự tốt nhất trước; chunk_id lặp trong cùng
    một bảng chỉ tính lần đầu.
    """
    fused: dict[str, float] = {}
    for ranking in rankings:
        seen: set[str] = set()
        rank = 0
        for chunk_id in ranking:
            if chunk_id in seen:
                continue
            seen.add(chunk_id)
            rank += 1
            fused[chunk_id] = fused.get(chunk_id, 0.0) + 1.0 / (k + rank)
    return fused
