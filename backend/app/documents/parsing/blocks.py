"""Dựng khối văn bản và bảng từ dòng thô, gắn tên bảng, đơn vị và chú thích vào bảng."""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass

from app.documents.parsing.models import Block, TableBlock, TextBlock

_CAPTION = re.compile(r"^(bảng|biểu)\s*\d*\b", re.IGNORECASE)
_UNIT = re.compile(r"^đơn vị( tính)?\s*[:：]", re.IGNORECASE)
_NOTE = re.compile(r"^(ghi chú|chú thích)\s*[:：]", re.IGNORECASE)


@dataclass(frozen=True)
class RawLine:
    text: str
    page: int | None = None


@dataclass(frozen=True)
class RawTable:
    rows: tuple[tuple[str, ...], ...]
    page: int | None = None


RawItem = RawLine | RawTable


def split_pipe_row(line: str) -> tuple[str, ...] | None:
    """Tách dòng dạng `a | b | c`. Trả None nếu không phải dòng bảng."""
    if line.count("|") < 1:
        return None
    cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
    return tuple(cells) if len(cells) >= 2 else None


def group_pipe_tables(lines: Iterable[RawLine]) -> list[RawItem]:
    """Gom các dòng liên tiếp có dấu `|` (từ 2 dòng, cùng số cột) thành bảng."""
    items: list[RawItem] = []
    run: list[tuple[str, ...]] = []
    run_page: int | None = None
    pending: list[RawLine] = []

    def flush() -> None:
        nonlocal run, pending
        if len(run) >= 2 and len({len(row) for row in run}) == 1:
            items.append(RawTable(tuple(run), run_page))
        else:
            items.extend(pending)
        run, pending = [], []

    for line in lines:
        row = split_pipe_row(line.text) if line.text else None
        if row is not None and (not run or len(row) == len(run[0])):
            if not run:
                run_page = line.page
            run.append(row)
            pending.append(line)
            continue
        flush()
        if row is not None:
            run, pending, run_page = [row], [line], line.page
        else:
            items.append(line)
    flush()
    return items


def build_blocks(items: Iterable[RawItem]) -> tuple[Block, ...]:
    """Chuyển các mục thô thành khối. Tên bảng, đơn vị và chú thích kề bảng được gắn vào bảng."""
    seq = list(items)
    blocks: list[Block] = []
    text: list[RawLine] = []

    def flush_text() -> None:
        nonlocal text
        page: int | None = None
        lines: list[str] = []
        for raw in text:
            if lines and raw.page != page:
                blocks.append(TextBlock(tuple(_trim(lines)), page))
                lines = []
            page = raw.page
            lines.append(raw.text)
        if lines:
            blocks.append(TextBlock(tuple(_trim(lines)), page))
        text = []

    index = 0
    while index < len(seq):
        item = seq[index]
        index += 1
        if isinstance(item, RawLine):
            text.append(item)
            continue
        caption, unit = _pop_table_context(text)
        flush_text()
        notes: list[str] = []
        while index < len(seq):
            nxt = seq[index]
            if not isinstance(nxt, RawLine):
                break
            if _NOTE.match(nxt.text) or (_UNIT.match(nxt.text) and unit is None):
                if _UNIT.match(nxt.text):
                    unit = _after_colon(nxt.text)
                else:
                    notes.append(nxt.text)
                index += 1
            elif not nxt.text and notes:
                break
            else:
                break
        blocks.append(
            TableBlock(
                header=item.rows[0],
                rows=item.rows[1:],
                page=item.page,
                caption=caption,
                unit=unit,
                notes=tuple(notes),
            )
        )
    flush_text()
    return tuple(block for block in blocks if _has_content(block))


def _pop_table_context(text: list[RawLine]) -> tuple[str | None, str | None]:
    """Lấy tên bảng và đơn vị ở các dòng không rỗng ngay trước bảng, bỏ chúng khỏi văn bản."""
    caption: str | None = None
    unit: str | None = None
    while text and not text[-1].text:
        text.pop()
    while text:
        line = text[-1].text
        if unit is None and _UNIT.match(line):
            unit = _after_colon(line)
        elif caption is None and _CAPTION.match(line):
            caption = line
        else:
            break
        text.pop()
    return caption, unit


def _after_colon(line: str) -> str:
    return re.split(r"[:：]", line, maxsplit=1)[1].strip()


def _trim(lines: list[str]) -> list[str]:
    start, end = 0, len(lines)
    while start < end and not lines[start]:
        start += 1
    while end > start and not lines[end - 1]:
        end -= 1
    return lines[start:end]


def _has_content(block: Block) -> bool:
    if isinstance(block, TextBlock):
        return any(block.lines)
    return bool(block.rows)
