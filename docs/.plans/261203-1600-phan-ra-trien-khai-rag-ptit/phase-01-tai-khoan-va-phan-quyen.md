# Phase 01 · Tài khoản và phân quyền

## Mục tiêu

Admin cấp tài khoản theo email với mật khẩu tạm, chọn role và khóa hoặc mở khóa tài khoản. Người dùng đăng nhập bằng email, bắt buộc đổi mật khẩu tạm, đăng xuất và mở phiên theo role. Các phase sau dùng được cùng cơ chế xác thực, kiểm tra role và ghi thống kê.

## Phạm vi

- P1-A sở hữu `backend/app/accounts/`, kiểm thử tài khoản và đề xuất migration tài khoản gồm email, role, `cohort`, trạng thái, `is_change_pass` và mật khẩu đã băm.
- P1-B sở hữu `backend/app/auth/`, kiểm thử xác thực và đề xuất migration phiên. Người ghép chốt thứ tự migration và đăng ký route.
- P1-C sở hữu `frontend/src/auth/` và `frontend/src/admin/users/`. Dùng fixture P0-E.1. Giao thể thức lấy phiên cho các tính năng sau.
- P1-C làm theo `design/login.html`, `design/admin_management_user_set_role.html` và `design/admin_management_modal_add_user.html`, áp dụng quy ước và quyết định G1–G7 trong [Thiết kế giao diện](SUMMARY.md#thiết-kế-giao-diện).
- Riêng P1-C.4 được sửa thêm `frontend/package.json`, `frontend/package-lock.json`, `frontend/vite.config.ts`, `frontend/src/app/app.css`, `frontend/src/app/layouts/` và `frontend/index.html`. Đây là tệp dùng chung nên người ghép review trước khi P2-G và P3-H dùng lại.
- P1-D sở hữu `backend/app/stats/`, kiểm thử thống kê và đề xuất migration bảng `admin_stats_daily`.

## Điều kiện bắt đầu và ghép

| Nhóm | Được bắt đầu khi | Được ghép khi | Song song |
| --- | --- | --- | --- |
| P1-A Tài khoản | P0-A và hợp đồng tài khoản P0-E.1 đã duyệt | Migration tài khoản chạy trên kho kiểm thử, contract test đã qua | P1-B, P1-C, P1-D |
| P1-B Xác thực | P0-A và fixture phiên P0-E.1 đã duyệt | P1-A, migration phiên, kiểm thử xác thực, role và `is_change_pass` | P1-A, P1-C, P1-D bằng fixture |
| P1-C UI tài khoản | P1-C.4 bắt đầu ngay vì chỉ cần `design/` và P0-B. P1-C.1 đến P1-C.3 cần fixture P0-E.1 đã duyệt và khung của P1-C.4 | P1-A, P1-B và P1-D để kiểm tra luồng thật | P1-A, P1-B, P1-D |
| P1-D Thống kê | P0-A và hợp đồng `admin.stats` P0-E.1 đã duyệt | P1-A cho số tài khoản và P1-B cho kiểm tra quyền Admin | P1-A, P1-B, P1-C |

## Đầu việc

### P1-A · Tài khoản và cấp quyền

- [ ] **P1-A.1** Tạo bảng và repository cho tài khoản với email duy nhất ở dạng chữ thường, họ tên, role `student`, `lecturer` hoặc `admin`, `cohort` tùy chọn, trạng thái, `is_change_pass` và mật khẩu đã băm. Bàn giao truy vấn tài khoản và hàm so sánh thứ bậc role cho P1-B, P2-D và P3-C.
- [ ] **P1-A.2** Tạo luồng Admin cấp tài khoản lẻ với mật khẩu tạm do Admin nhập và theo lô với mật khẩu tạm sinh cho từng dòng. Tài khoản mới có `is_change_pass=false`. Liệt kê, sửa họ tên, role, khóa tuyển sinh, khóa và mở khóa tài khoản. Trả kết quả theo dòng khi nhập lô, mật khẩu tạm chỉ trả một lần. Ghi nhật ký quản trị.
- [ ] **P1-A.3** Admin đặt lại mật khẩu bằng mật khẩu tạm mới và đặt lại `is_change_pass=false`. Tích hợp thu hồi phiên khi khóa tài khoản, đổi role, đổi hoặc đặt lại mật khẩu.

### P1-B · Xác thực và phiên

- [ ] **P1-B.1** Triển khai đăng nhập bằng email, JWT, trạng thái phiên và cookie mở tệp phạm vi `/uploads/`. Phản hồi đăng nhập trả role và `is_change_pass`. Dùng cùng nguồn xác thực để backend có thể thu hồi cả API và liên kết tệp.
- [ ] **P1-B.2** Triển khai đăng xuất và đổi mật khẩu. Đổi thành công đặt `is_change_pass=true`. Khi `is_change_pass=false`, chặn mọi API trừ đổi mật khẩu và đăng xuất bằng `403 password_change_required`. Chuẩn hóa phản hồi `401`, `403` và giao diện kiểm tra role phía server.
- [ ] **P1-B.3** Áp dụng giới hạn đăng nhập theo IP và email đã chuẩn hóa, kể cả email chưa tồn tại. Kiểm tra `429` và `Retry-After` với cấu hình kiểm thử.

### P1-C · Giao diện đăng nhập và quản trị tài khoản

- [ ] **P1-C.4** Cài `tailwindcss@4.3.5` và `@tailwindcss/vite@4.3.5` vào devDependencies theo G1, thêm plugin vào `vite.config.ts` và chuyển `tailwind-config` của thiết kế thành `@theme` trong `app.css`. Nạp font và Material Symbols trong `index.html`. LoginLayout theo `design/login.html`. AdminLayout dựng thanh bên, thẻ người dùng và nút mở cổng hỏi đáp theo `design/admin_management_user_set_role.html`. ChatLayout dựng thanh bên và đầu trang theo `design/client.html`. Hiển thị thương hiệu "RAG" theo G2. Giữ registry `features.ts` và để các test layout hiện có vẫn đạt.
- [ ] **P1-C.1** Làm đăng nhập bằng email, đăng xuất và điều hướng theo role theo `design/login.html`, áp dụng G2 và G3. Admin vào trang quản trị, sinh viên và giảng viên vào trang hỏi đáp. Bàn giao cách lưu ngữ cảnh phiên theo hợp đồng.
- [ ] **P1-C.2** Làm màn đổi mật khẩu theo G4. Khi `is_change_pass=false` hoặc API trả `password_change_required`, chuyển thẳng tới màn này ở mọi lần đăng nhập cho đến khi đổi xong. Có trạng thái sai mật khẩu hiện tại, mật khẩu mới không hợp lệ và thành công. Thiết kế chưa có màn này, dựng bằng khung và form của `design/login.html`.
- [ ] **P1-C.3** Làm thẻ thống kê tài khoản từ `GET /admin/stats`, danh sách, cấp tài khoản lẻ và theo lô, sửa họ tên, role và khóa tuyển sinh, khóa và mở khóa, đặt lại mật khẩu tạm. Thể hiện lỗi theo dòng và mật khẩu tạm sinh ra khi nhập theo lô. Bảng, modal sửa và modal xác nhận theo `design/admin_management_user_set_role.html`, modal cấp tài khoản theo `design/admin_management_modal_add_user.html`, áp dụng G4 đến G7. Nhập theo lô, kết quả theo dòng và đặt lại mật khẩu chưa có trong thiết kế, dựng bằng modal và bảng cùng kiểu.

### P1-D · Thống kê quản trị

- [ ] **P1-D.1** Tạo bảng `admin_stats_daily` gồm `stat_date`, `metric`, `value`, `updated_at` với khóa chính `(stat_date, metric)` theo ngày Việt Nam. Bàn giao interface tăng bộ đếm an toàn khi gọi đồng thời cho P2-E.4 và P3-G.5, cùng điểm đăng ký nguồn số liệu trực tiếp cho từng module.
- [ ] **P1-D.2** Triển khai `GET /admin/stats` chỉ Admin gọi được theo hợp đồng `admin.stats`. Trả số tài khoản theo trạng thái và role từ P1-A, các bộ đếm theo ngày và số liệu do module khác đăng ký. Kiểm thử quyền, ngày không có dữ liệu và bộ đếm đồng thời.

## Tiêu chí nghiệm thu

Admin tạo được sinh viên, giảng viên và Admin bằng email với mật khẩu tạm, nhập lô báo lỗi từng dòng. Tài khoản chưa đổi mật khẩu tạm bị bắt đổi ở mọi lần đăng nhập và không gọi được API khác. API kiểm tra đúng role, cookie liên kết với phiên có thể thu hồi. Khóa và mở khóa, giới hạn tần suất và thu hồi phiên chạy được. `GET /admin/stats` trả đúng số tài khoản.

## Kiểm tra

- `zsh scripts/verify.sh auth`
- `git diff --check`
- Sau P1-C.4 chạy `npm ls tailwindcss @tailwindcss/vite` và `npm run build` trong `frontend/`, ghi version đã cài.
- Chạy luồng UI với dữ liệu giả lập rồi với backend tích hợp. Ghi mã HTTP và kết quả kiểm tra sau đăng xuất, khóa tài khoản, đổi mật khẩu tạm hoặc đặt lại mật khẩu vào [nhật ký kế hoạch](SUMMARY.md#tiến-độ).
- Mở tệp thiết kế và trang tương ứng trên `npm run dev` ở cùng độ rộng cửa sổ. Ghi ảnh chụp hoặc sai khác còn lại vào nhật ký kế hoạch.

## Chạy lại và phục hồi

Tạo tài khoản fixture có email cố định cho mỗi role và dùng kho kiểm thử riêng. Khi biên phiên thay đổi, cập nhật fixture và kiểm thử thu hồi trước khi giao P2-F hoặc P3-G.

## Điều kiện hoàn tất

Các endpoint tài khoản, phiên và thống kê đã ghép. Kết quả thử phân quyền, đổi mật khẩu tạm và mở phiên đã ghi nhận. P2 và P3 nhận được interface kiểm tra phiên, role, thứ bậc role và ghi thống kê.
