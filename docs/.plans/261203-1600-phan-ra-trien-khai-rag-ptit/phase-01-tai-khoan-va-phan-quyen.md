# Phase 01 · Tài khoản và phân quyền

## Mục tiêu

Admin cấp tài khoản và người dùng đăng nhập, đăng xuất và mở phiên theo vai trò. Các phase sau dùng được cùng cơ chế xác thực và xác định nhóm đọc.

## Phạm vi

- P1-A sở hữu `backend/app/accounts/`, kiểm thử tài khoản và đề xuất migration nhóm tài khoản, nhóm đọc và mã đặt lại.
- P1-B sở hữu `backend/app/auth/`, kiểm thử xác thực và đề xuất migration phiên. Người ghép chốt thứ tự migration và đăng ký route.
- P1-C sở hữu `frontend/src/auth/` và `frontend/src/admin/users/`. Dùng fixture P0-C. Giao thể thức lấy phiên cho các tính năng sau.

## Điều kiện bắt đầu và ghép

| Nhóm | Được bắt đầu khi | Được ghép khi | Song song |
| --- | --- | --- | --- |
| P1-A Tài khoản | P0-A và hợp đồng tài khoản P0-C sẵn sàng | Migration tài khoản chạy trên kho kiểm thử, contract test đã qua | P1-B, P1-C |
| P1-B Xác thực | P0-A và fixture phiên P0-C sẵn sàng | P1-A, migration phiên, kiểm thử xác thực và quyền | P1-A, P1-C bằng fixture |
| P1-C UI tài khoản | P0-B và fixture auth P0-C sẵn sàng | P1-A và P1-B để kiểm tra luồng thật | P1-A, P1-B |

## Đầu việc

### P1-A · Tài khoản và cấp quyền

- [ ] **P1-A.1** Tạo bảng và repository cho tài khoản, vai trò, nhóm đọc, `cohort` tùy chọn, trạng thái và mật khẩu đã băm. Bàn giao truy vấn tài khoản cho P1-B.
- [ ] **P1-A.2** Tạo luồng Admin cấp tài khoản lẻ và theo lô, liệt kê, đổi nhóm hoặc khóa tuyển sinh và khóa tài khoản. Trả kết quả theo dòng khi nhập lô, ghi nhật ký quản trị.
- [ ] **P1-A.3** Tạo mã một lần để Admin trao trực tiếp, lưu bản băm và hạn. Tích hợp thu hồi phiên khi khóa tài khoản, đổi hoặc đặt lại mật khẩu.

### P1-B · Xác thực và phiên

- [ ] **P1-B.1** Triển khai đăng nhập, JWT, trạng thái phiên và cookie mở tệp phạm vi `/uploads/`. Dùng cùng nguồn xác thực để backend có thể thu hồi cả API và liên kết tệp.
- [ ] **P1-B.2** Triển khai đăng xuất, đổi mật khẩu và dùng mã đặt lại. Chuẩn hóa phản hồi `401`, `403`, lỗi mã hết hạn hoặc đã dùng và giao diện kiểm tra vai trò phía server.
- [ ] **P1-B.3** Áp dụng giới hạn đăng nhập và đặt lại mật khẩu theo IP và định danh. Kiểm tra `429` và `Retry-After` với cấu hình kiểm thử.

### P1-C · Giao diện đăng nhập và quản trị tài khoản

- [ ] **P1-C.1** Làm đăng nhập, đăng xuất và điều hướng theo vai trò. Bàn giao cách lưu ngữ cảnh phiên theo hợp đồng.
- [ ] **P1-C.2** Làm đổi mật khẩu và màn hình nhập mã đặt lại với các trạng thái hết hạn, sai mã và thành công.
- [ ] **P1-C.3** Làm danh sách, cấp tài khoản lẻ và theo lô, nhập khóa, đổi nhóm và khóa tài khoản. Thể hiện lỗi theo dòng khi nhập theo lô.

## Tiêu chí nghiệm thu

Admin tạo được sinh viên và cán bộ, nhập lô báo lỗi từng dòng. API kiểm tra đúng vai trò, cookie liên kết với phiên có thể thu hồi và mã đặt lại chỉ dùng một lần. Các ca giới hạn tần suất và thu hồi phiên chạy được.

## Kiểm tra

- `zsh scripts/verify.sh auth`
- `git diff --check`
- Chạy luồng UI với dữ liệu giả lập rồi với backend tích hợp. Ghi mã HTTP và kết quả kiểm tra sau đăng xuất, khóa tài khoản hoặc đổi mật khẩu vào [nhật ký kế hoạch](SUMMARY.md#tiến-độ).

## Chạy lại và phục hồi

Tạo tài khoản fixture có định danh cố định và dùng kho kiểm thử riêng. Khi biên phiên thay đổi, cập nhật fixture và kiểm thử thu hồi trước khi giao P2-F hoặc P3-G.

## Điều kiện hoàn tất

Các endpoint tài khoản và phiên đã ghép. Kết quả thử phân quyền và mở phiên đã ghi nhận. P2 và P3 nhận được interface kiểm tra phiên, vai trò và nhóm đọc.
