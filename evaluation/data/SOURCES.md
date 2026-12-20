# Nguồn kho tài liệu đánh giá

Toàn bộ tài liệu trong kho đánh giá là **tự soạn, giả lập** ("Tự soạn, giả lập"). Không có dữ liệu thật,
không có thông tin cá nhân, không sao chép từ tài liệu chính thức của trường nào.
Số hiệu văn bản, mức tiền và thời hạn chỉ phục vụ kiểm thử.

Danh sách tệp, phiên bản, quyền đọc, khóa áp dụng, hiệu lực và `sha256` nằm ở `corpus_manifest.json`
(sinh bởi `evaluation/dataset_tools/build_manifest.py`).

## Tệp trong `evaluation/data/corpus/` (tự soạn cho P4-A)

| Tệp | Số hiệu | Ghi chú |
|---|---|---|
| `hoc-phi-mau-2025-2026.txt` | 245/TB-HV | Học phí 2025-2026, bản cũ để thử hiệu lực theo ngày |
| `quy-che-hoc-bong-mau-2025.1.docx` | 40/QĐ-HV | Học bổng bản 2025.1 (DOCX có bảng) |
| `hoc-bong-doanh-nghiep-k2023.docx` | 56/TB-CTSV | Học bổng doanh nghiệp, chỉ khóa 2023, hết hạn 2026-12-01 |
| `quy-che-thi-mau-2026.1.txt` | 61/QĐ-HV | Quy chế thi |
| `thu-tuc-xac-nhan-sinh-vien-mau.txt` | 40/TB-CTSV | Xác nhận, bảo lưu, thôi học |
| `thong-bao-nop-hoc-phi-hk1-2026.txt` | 91/TB-TC | Thông báo có hạn, hết hiệu lực 2026-10-16 |
| `chuan-ngoai-ngu-dau-ra-mau.txt` | 70/QĐ-HV | Chuẩn ngoại ngữ theo khóa |
| `huong-dan-giang-vien-nhap-diem-mau.txt` | 34/QĐ-ĐT | Chỉ giảng viên đọc |
| `du-thao-hoc-phi-2027-2028.txt` | dự thảo | Nhóm `du_thao`, `context_enabled=false`, dùng thử nhóm bị tắt |
| `quy-dinh-hoc-lai-cai-thien-mau.txt` | 72/QĐ-HV | Học lại, cải thiện điểm |
| `huong-dan-dang-ky-hoc-phan-mau.pdf` | 18/TB-ĐT | PDF không dấu, dựng tay, một dòng một lệnh `Tj` |

## Tệp dùng lại từ `fixtures/documents/files/` (không sửa)

Tham chiếu tại chỗ, đường dẫn trong manifest tính từ gốc repo: `quy-che-dao-tao-mau-2025.1.txt`,
`quy-che-dao-tao-mau-2026.1.txt`, `hoc-phi-mau-2026-2027.txt`, `quy-che-hoc-bong-mau.docx`,
`thu-tuc-cap-bang-diem-mau.pdf`, `thong-bao-lich-chung-mau.txt`, `quy-trinh-cham-diem-giang-vien-mau.txt`.
Nguồn của chúng ghi ở `fixtures/documents/catalog.json`.

## Tài liệu thật còn thiếu (chưa tải, chưa xác nhận quyền sử dụng)

Lấy từ `pending_collection` trong `fixtures/documents/catalog.json`:

- Quy chế đào tạo đại học hệ chính quy của PTIT (bản chính thức).
- Thông báo mức thu học phí các năm học của PTIT.
- Quy định học bổng khuyến khích học tập của PTIT.
- Hướng dẫn thủ tục hành chính sinh viên (bảng điểm, xác nhận, tạm hoãn).
- Thông báo lịch học, lịch thi chung từng học kỳ.

Khi có tài liệu thật, chạy lại `build_manifest.py`, kiểm bằng `check.py`, tăng `dataset_version` rồi đóng băng lại.
