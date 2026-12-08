"""Xác thực và phiên đăng nhập của Phase 01.

Gói này gồm kho phiên, giới hạn tần suất đăng nhập, chính sách mật khẩu,
tiện ích cookie và dependency FastAPI cho router. Việc băm mật khẩu bằng
bcrypt và ký JWT bằng PyJWT nằm sau biên giao diện ở app.auth.crypto,
chờ người dùng duyệt thư viện.
"""
