"""Module P2-F: phục vụ /uploads/ có kiểm tra quyền.

Người ghép thêm FILES_MODULE vào MODULES của app/core/modules.py và gán
app.state.uploaded_file_catalog bằng hiện thực UploadedFileCatalog của P2-D
trong setup của module catalog. Thiếu catalog thì route trả 503.
"""

from __future__ import annotations

from app.core.modules import AppModule
from app.documents.files.router import router

FILES_MODULE = AppModule(name="document_files", router=router)
