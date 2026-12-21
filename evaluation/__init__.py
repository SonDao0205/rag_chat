"""Bộ đánh giá RAG đầu cuối (Phase 04, P4-B).

Chạy qua ứng dụng backend thật (`app.main.create_app`). Gói `app` nằm ở `backend/`, nên thêm
thư mục đó vào `sys.path` để `python -m evaluation.run` chạy được từ thư mục gốc repo.
"""

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
REPO_DIR = BACKEND_DIR.parent

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))
