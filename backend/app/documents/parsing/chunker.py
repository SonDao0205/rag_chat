"""Chia khối đã trích xuất thành chunk theo hợp đồng chat.internal.chunk (P2-B.2, P2-B.3).

Văn bản chia theo ranh giới dòng và câu, tối đa `max_chars` ký tự, chồng lắp
100–150 ký tự. Bảng chia theo dòng: mỗi chunk lặp tên bảng, tiêu đề cột, đơn vị
tiền và chú thích. Định danh chunk là hàm của phiên bản, thứ tự và nội dung nên
nạp lại cùng nội dung cho cùng `chunk_id`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from app.documents.parsing.models import (
    Chunk,
    ChunkMeta,
    ExtractedDocument,
    Location,
    TableBlock,
    TextBlock,
    chunk_id_for,
)

_CHAPTER = re.compile(r"^(chương|phần|mục)\s+([ivxlc]+|\d+)\b", re.IGNORECASE)
_ARTICLE = re.compile(r"^điều\s+\d+[a-z]?\b", re.IGNORECASE)
_TABLE_LABEL = re.compile(r"^(bảng|biểu)\s*\d+", re.IGNORECASE)
_SENTENCE_END = re.compile(r"(?<=[.!?;])\s+")
_NUMBER_VN = re.compile(r"^\d{1,3}(?:\.\d{3})+$|^\d+$")


@dataclass(frozen=True)
class ChunkConfig:
    """Tham số chia đoạn, chọn giá trị cụ thể trên tập phát triển."""

    max_chars: int = 800
    min_overlap: int = 100
    max_overlap: int = 150

    def __post_init__(self) -> None:
        if not 0 <= self.min_overlap <= self.max_overlap < self.max_chars:
            raise ValueError("Cần 0 <= min_overlap <= max_overlap < max_chars.")


@dataclass
class _Unit:
    text: str
    joiner: str
    page: int | None
    paragraph: int


def chunk_document(
    document: ExtractedDocument, meta: ChunkMeta, config: ChunkConfig | None = None
) -> list[Chunk]:
    """Chia tài liệu thành chunk có định danh ổn định, gắn metadata của `meta`."""
    cfg = config or ChunkConfig()
    version_id = meta.resolved_version_id
    drafts: list[_Draft] = []
    state = _SectionState()
    for block in document.blocks:
        if isinstance(block, TextBlock):
            drafts.extend(_chunk_text_block(block, state, cfg))
        else:
            drafts.extend(_chunk_table(block, state, cfg))
    drafts.extend(state.flush(cfg))

    chunks: list[Chunk] = []
    for index, draft in enumerate(drafts):
        chunks.append(
            Chunk(
                chunk_id=chunk_id_for(version_id, index, draft.text),
                version_id=version_id,
                doc_id=meta.doc_id,
                version=meta.version,
                chunk_index=index,
                text=draft.text,
                location=Location(draft.page, draft.section, draft.paragraph),
                token_count=len(draft.text.split()),
                group_id=meta.group_id,
                group_context_enabled=meta.group_context_enabled,
                doc_context_enabled=meta.doc_context_enabled,
                access_role=meta.access_role,
                cohorts=meta.cohorts,
                effective_date=meta.effective_date,
                expires_on=meta.expires_on,
                table=draft.table,
            )
        )
    return chunks


@dataclass
class _Draft:
    text: str
    page: int | None
    section: str | None
    paragraph: int | None
    table: dict[str, Any] | None = None


class _SectionState:
    """Gom dòng của một mục (chương/điều) rồi chia thành chunk khi gặp tiêu đề mới."""

    def __init__(self) -> None:
        self.chapter: str | None = None
        self.article: str | None = None
        self.units: list[_Unit] = []
        self.has_body = False
        self.paragraph = 1

    def label(self) -> str | None:
        parts = [part for part in (self.chapter, self.article) if part]
        return ", ".join(parts) if parts else None

    def flush(self, cfg: ChunkConfig) -> list[_Draft]:
        units, self.units, self.has_body = self.units, [], False
        section = self.label()
        return [
            _Draft(text, page, section, paragraph) for text, page, paragraph in _pack(units, cfg)
        ]


def _label(text: str) -> str:
    words = text.split()
    return " ".join([words[0].capitalize(), *words[1:]]) if words else text


def _chunk_text_block(block: TextBlock, state: _SectionState, cfg: ChunkConfig) -> list[_Draft]:
    out: list[_Draft] = []
    if state.units and block.page is not None and state.units[-1].page != block.page:
        # Sang trang mới: đóng chunk để trích dẫn không trỏ nhầm trang.
        out.extend(state.flush(cfg))
    for line in block.lines:
        if not line:
            if state.has_body:
                state.paragraph += 1
            continue
        if _CHAPTER.match(line) or _ARTICLE.match(line):
            if state.has_body:
                out.extend(state.flush(cfg))
            chapter = _CHAPTER.match(line)
            if chapter:
                state.chapter = _label(chapter.group(0))
                state.article = None
            else:
                match = _ARTICLE.match(line)
                assert match is not None
                state.article = _label(match.group(0))
            state.paragraph = 1
        else:
            state.has_body = True
        for index, sentence in enumerate(_split_long(line, cfg.max_chars)):
            state.units.append(
                _Unit(sentence, "\n" if index == 0 else " ", block.page, state.paragraph)
            )
    return out


def _split_long(line: str, limit: int) -> list[str]:
    """Tách dòng dài hơn `limit` theo câu, rồi theo khoảng trắng nếu câu vẫn quá dài."""
    if len(line) <= limit:
        return [line]
    pieces: list[str] = []
    for sentence in _SENTENCE_END.split(line):
        while len(sentence) > limit:
            cut = sentence.rfind(" ", 0, limit)
            cut = cut if cut > 0 else limit
            pieces.append(sentence[:cut].strip())
            sentence = sentence[cut:].strip()
        if sentence:
            pieces.append(sentence)
    return pieces


def _pack(units: list[_Unit], cfg: ChunkConfig) -> list[tuple[str, int | None, int]]:
    """Gói đơn vị vào chunk tối đa max_chars, chồng lắp min..max_overlap ký tự."""
    chunks: list[tuple[str, int | None, int]] = []
    current: list[_Unit] = []
    fresh = 0  # số đơn vị cuối của `current` chưa từng nằm trong chunk trước
    for unit in units:
        if current and _length(current) + len(unit.joiner) + len(unit.text) > cfg.max_chars:
            if fresh:
                chunks.append(_emit(current, fresh))
            carry = _overlap(current, cfg)
            if carry and _length(carry) + len(unit.joiner) + len(unit.text) > cfg.max_chars:
                carry = []
            current, fresh = carry, 0
        current.append(unit)
        fresh += 1
    if current and fresh:
        chunks.append(_emit(current, fresh))
    return chunks


def _length(units: list[_Unit]) -> int:
    return sum(len(u.text) for u in units) + sum(len(u.joiner) for u in units[1:])


def _emit(units: list[_Unit], fresh: int) -> tuple[str, int | None, int]:
    text = units[0].text + "".join(u.joiner + u.text for u in units[1:])
    first_new = units[len(units) - fresh]
    return text, first_new.page, first_new.paragraph


def _overlap(units: list[_Unit], cfg: ChunkConfig) -> list[_Unit]:
    """Lấy các đơn vị cuối tạo chồng lắp trong [min_overlap, max_overlap] ký tự nếu có."""
    taken: list[_Unit] = []
    for unit in reversed(units):
        candidate = [unit, *taken]
        if _length(candidate) > cfg.max_overlap:
            break
        taken = candidate
        if _length(taken) >= cfg.min_overlap:
            break
    return taken


def _chunk_table(block: TableBlock, state: _SectionState, cfg: ChunkConfig) -> list[_Draft]:
    """Mỗi dòng bảng là một chunk, lặp tên bảng, tiêu đề cột, đơn vị và chú thích."""
    out = state.flush(cfg)
    caption = block.caption
    label = _TABLE_LABEL.match(caption) if caption else None
    section = _label(label.group(0)) if label else state.label()
    header = block.header
    for row in block.rows:
        pairs = [
            (name or f"Cột {i + 1}", value)
            for i, (name, value) in enumerate(zip(header, row, strict=False))
        ]
        parts = [f"{caption}." if caption else None]
        parts.append("; ".join(f"{h}: {v}" for h, v in pairs if v) + ".")
        if block.unit:
            parts.append(f"Đơn vị: {block.unit}.")
        parts.extend(block.notes)
        text = " ".join(part for part in parts if part)
        row_dict = {h: v for h, v in pairs}
        numbers = {h: _to_int(v) for h, v in pairs if _NUMBER_VN.match(v)}
        table: dict[str, Any] = {"caption": caption, "row": row_dict}
        if numbers:
            table["numbers"] = numbers
        if block.unit:
            table["unit"] = block.unit
        out.append(_Draft(text, block.page, section, 1, table))
    return out


def _to_int(value: str) -> int:
    return int(value.replace(".", ""))
