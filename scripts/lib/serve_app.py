#!/usr/bin/env python3
"""Chạy backend bằng uvicorn trên một cổng cho việc phục hồi thử và diễn tập.

Cấu hình đọc từ môi trường (restore.sh nạp từ tệp .env đích qua rag_ops.py exec).
Mặc định chạy đúng như vận hành thật: parser, bge-m3 và Cross-Encoder thật, API mô hình thật.
`--fake-models` thay bằng embedder băm, reranker từ vựng và mô hình kịch bản, để diễn tập
sao lưu/phục hồi khi máy không có API mô hình hay bộ nhớ đệm HuggingFace. Chỉ dùng cho diễn tập.
Luôn chạy một worker (giới hạn tốc độ nằm trong bộ nhớ). Ghi log INFO để verify_restore đọc
dòng "Dựng lại BM25".
"""

from __future__ import annotations

import argparse
import json
import logging
import re
import sys
from collections.abc import Sequence
from pathlib import Path

import uvicorn

BACKEND_DIR = Path(__file__).resolve().parents[2] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import load_settings  # noqa: E402
from app.main import create_app  # noqa: E402

SOURCE_BLOCK = re.compile(r"<<<NGUỒN (\d+) \|.*?>>>\n(.*?)\n<<<HẾT NGUỒN", re.S)
FAKE_EMBEDDER_DIM = 256


class ScriptedModel:
    """ModelClient giả: planner giữ câu hỏi, generator trích nguồn đầu, validator duyệt hết."""

    async def complete(  # noqa: PLR0913
        self,
        role: object,
        messages: Sequence[object],
        *,
        response_format: object = None,
        deadline: float | None = None,
        request_id: str | None = None,
    ) -> object:
        from app.models import ModelReply, ModelRole

        content = messages[-1].content  # type: ignore[attr-defined]
        body: dict[str, object]
        if role is ModelRole.PLANNER:
            body = {"queries": [{"text": content[:500], "intent": "tra_cuu", "cohort": None}]}
        elif role is ModelRole.GENERATOR:
            blocks = SOURCE_BLOCK.findall(content)
            if not blocks:
                body = {"answer": "Không có căn cứ.", "claims": []}
            else:
                number, text = blocks[0]
                sentence = text.strip().split("\n")[0]
                body = {
                    "answer": f"{sentence.rstrip('.')} [{number}].",
                    "claims": [{"text": sentence.rstrip("."), "sources": [int(number)]}],
                }
        else:
            claims = dict.fromkeys(re.findall(r"claim_\d+", content))
            body = {
                "claims": [{"claim_id": c, "supported": True, "issue": "none"} for c in claims],
                "score": 0.95,
            }
        return ModelReply(json.dumps(body, ensure_ascii=False), "fake", role)  # type: ignore[arg-type]


def install_fakes() -> None:
    from app.chat.module import configure_chat
    from app.documents.backends import IndexingAdapter, ParsingAdapter
    from app.documents.module import configure_documents
    from app.indexing import Bm25Index, DenseIndex, HashingEmbedder
    from app.retrieval import LexicalFakeReranker

    settings = load_settings()
    dense = DenseIndex(settings.chroma_path, HashingEmbedder(FAKE_EMBEDDER_DIM))
    configure_documents(parser=ParsingAdapter(), indexer=IndexingAdapter(dense, Bm25Index()))
    configure_chat(model=ScriptedModel(), reranker=LexicalFakeReranker())  # type: ignore[arg-type]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--fake-models", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    if args.fake_models:
        install_fakes()
    uvicorn.run(create_app(load_settings()), host=args.host, port=args.port, workers=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
