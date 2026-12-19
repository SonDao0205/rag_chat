"""Generator (P3-D): prompt tiếng Việt, gọi mô hình qua ModelPort, chuẩn hóa bản nháp có trích dẫn.

Điểm vào: `Generator.generate`. Đo chất lượng: `python -m app.chat.generation.evaluate --mock`.
"""

from __future__ import annotations

from app.chat.generation.errors import DraftFormatError
from app.chat.generation.generator import Generator, citation_id
from app.chat.generation.numbers import extract_numbers, missing_numbers
from app.chat.generation.ports import ModelCallError, ModelPort, ModelReply
from app.chat.generation.types import Claim, GeneratorDraft

__all__ = [
    "Claim",
    "DraftFormatError",
    "Generator",
    "GeneratorDraft",
    "ModelCallError",
    "ModelPort",
    "ModelReply",
    "citation_id",
    "extract_numbers",
    "missing_numbers",
]
