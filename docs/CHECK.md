# Rà soát tính khả thi và khả năng sử dụng thật

Tài liệu này ghi nhận các lần rà soát ngày 03/12/2026. Các quyết định mới về tài khoản, giới hạn nạp, xóa tài liệu và lịch sử phiên nằm trong [bảng G1–G11](.plans/261203-1600-phan-ra-trien-khai-rag-ptit/SUMMARY.md#quyết-định-thiết-kế-đã-chốt).

Rà soát bộ tài liệu thiết kế trong `docs/` ngày 03/12/2026. Thư mục `backend/` và `frontend/` đang trống nên các nhận xét dựa trên tài liệu, chưa kiểm chứng bằng mã chạy thử.

Thiết kế kỹ thuật đủ để triển khai. Lịch hiện tại gần như không thể hoàn thành, và nếu đưa cho sinh viên dùng thật thì còn các lỗ hổng chức năng, vận hành và pháp lý dưới đây.

## Các mục đã cập nhật trong báo cáo

### Rà soát bổ sung cho bản đầu

| Mục | Thiết kế đã cập nhật |
| --- | --- |
| 1. Làm rõ câu hỏi | Lưu câu chờ, trả mã làm rõ, nối phần bổ sung và dùng khóa từ hồ sơ nếu phù hợp. [API](API.md#kết-quả-hỏi-đáp), [dữ liệu](DATABASE.md#3-siêu-dữ-liệu-và-trích-dẫn) |
| 2. Phân loại | Phân loại bằng quy tắc trước khi gọi Planner. [Luồng hỏi đáp](WORKFLOW.md#2-luồng-hỏi-đáp-trực-tuyến) |
| 3. BM25 | Dùng bộ nhớ của một worker, dựng lại từ PostgreSQL và giữ nguyên số hiệu văn bản khi tách token. [Dữ liệu](DATABASE.md) |
| 4. Dense | Lọc ChromaDB theo `version_id`, giữ `chunk_id` để hợp nhất và trích dẫn. [Dữ liệu](DATABASE.md#4-vòng-đời-phiên-bản) |
| 5. Bảng học phí | Chia theo dòng, giữ tiêu đề cột, đơn vị và chú thích. [Chia đoạn](DATABASE.md#2-tiền-xử-lý-và-chia-đoạn) |
| 6. Tiếng Việt | Đánh giá ứng viên Generator, gồm Llama 3 nếu endpoint hỗ trợ, trên tập phát triển trước khi chốt. [Nghiệm thu](REQUIREMENTS.md#5-nghiệm-thu-chất-lượng) |
| 7. Lịch học và thi | Chỉ tra cứu thông báo chung. [Phạm vi](PROJECT.md) |
| 8. Câu nhắc tham khảo | Bổ sung câu nhắc cạnh vùng hỏi đáp và ca kiểm thử. [Giao diện](REQUIREMENTS.md#4-giao-diện) |
| 9. Bộ lọc chủ đề | Tra toàn bộ nguồn đủ điều kiện ở bản đầu. Lượt tìm thêm tăng số ứng viên. [Luồng hỏi đáp](WORKFLOW.md#2-luồng-hỏi-đáp-trực-tuyến) |
| 10. Khởi động lại | Đưa tác vụ nạp đang chạy dở về hàng chờ và giữ `job_id`. [Dữ liệu](DATABASE.md#4-vòng-đời-phiên-bản) |
| 11. Docker | Tùy chọn, với kiểm tra tạo lại container khi dùng để bàn giao. [Môi trường chạy](PROJECT.md), [nghiệm thu](REQUIREMENTS.md#6-lưu-trữ-khi-chạy-local-và-docker) |
| 12. Khởi tạo đối tượng | Ghi rõ thành phần dùng chung được khởi tạo một lần trong worker. [Kiến trúc](ARCHITECTURE.md#tiến-trình-chạy-bản-đầu) |

Bản đầu dùng endpoint riêng cho ba vai trò mô hình, trả một phản hồi chat, gỡ và khôi phục bằng trạng thái, đặt lại mật khẩu bằng mã Admin trao trực tiếp và sao lưu nhất quán. PDF và TXT đã duyệt mở qua `/uploads/` sau kiểm tra quyền. Đã duyệt các thay đổi API và schema ở mức thiết kế. [Hợp đồng API](API.md), [kế hoạch](PLAN.md), [nghiệm thu](REQUIREMENTS.md)

### Rà soát trước

Các mục dưới đây đã có phương án trong báo cáo và tài liệu thiết kế. Phần rà soát bên dưới ghi nhận vấn đề tại thời điểm đọc bản thiết kế ban đầu. Ô kiểm theo dõi việc triển khai và kiểm thử. [Báo cáo](AICourse.md), [kế hoạch triển khai](PLAN.md)

| Mục | Cập nhật |
| --- | --- |
| 1. Ngày hết hiệu lực và phiên bản tương lai | Thêm ngày kết thúc, mốc bắt đầu và phạm vi áp dụng. [Dữ liệu](DATABASE.md#4-vòng-đời-phiên-bản) |
| 2. Sửa metadata, lịch sử và khôi phục | Thêm thao tác quản trị riêng cho từng mục. [API](API.md) |
| 3. Thứ tự phiên bản | Chọn theo hiệu lực và đối tượng áp dụng, giữ định danh phiên bản để đối chiếu. [Dữ liệu](DATABASE.md#4-vòng-đời-phiên-bản) |
| 4. Nạp bất đồng bộ | Nhận tác vụ bằng `202`, theo dõi ba trạng thái và lưu kết quả tác vụ. [Luồng nạp](WORKFLOW.md#1-luồng-nạp-tài-liệu) |
| 5. Mở tệp gốc | Phục vụ đúng phiên bản đã duyệt qua API kiểm tra quyền. [API](API.md) |
| 6. Quyền đọc | Kiểm tra nhóm được đọc theo tài liệu cho cả truy xuất và mở tệp. [Bảo mật](SECURITY.md#1-xác-thực-và-phân-quyền) |
| 7. Cấp và quản trị tài khoản | Admin cấp tài khoản, đổi nhóm, khóa và hỗ trợ đặt lại mật khẩu. [Bảo mật](SECURITY.md#1-xác-thực-và-phân-quyền) |
| 8. Giới hạn tần suất | Áp dụng theo IP, định danh, tài khoản và quota tùy thao tác. [Bảo mật](SECURITY.md#1-xác-thực-và-phân-quyền) |
| 9. Dữ liệu cá nhân trong nguồn | Loại tệp chứa danh sách cá nhân hoặc đưa vào kho bản đã che và được duyệt. [Bảo mật](SECURITY.md#2-tệp-tải-lên) |
| 10. Nhật ký và phản hồi | Ghi nhật ký quản trị và liên kết đánh giá với câu trả lời. [Bảo mật](SECURITY.md#4-bí-mật-và-nhật-ký) |
| 11. Lỗi chat | Chốt cách frontend xử lý kết quả nghiệp vụ, giới hạn tần suất, lỗi dịch vụ và quá hạn. [API](API.md#kết-quả-hỏi-đáp) |
| 12. Faithfulness | Báo số mẫu chấm, độ bao phủ và tỷ lệ từ chối nhầm cùng điểm. [Nghiệm thu](REQUIREMENTS.md#5-nghiệm-thu-chất-lượng) |

## 1. Tiến độ

- [ ] **Thời gian còn lại quá ngắn.** Các mốc thu thập và nạp tài liệu (19/11–02/12/2026) đã qua mà repo chưa có mã. Còn khoảng 13 ngày đến 16/12 để làm đăng nhập, nạp tài liệu, Hybrid Search, Planner, Generator, Validator, giao diện, bộ 80–100 câu có nhãn, đánh giá Ragas và báo cáo với 4 người.
- [ ] **Thứ tự các mốc bị ngược.** Đánh giá Ragas nằm ở 07–09/12, trong khi phần điều phối kéo đến 16/12 và giao diện làm 10–16/12. Lúc đánh giá chưa có hệ thống hoàn chỉnh để đo đầu cuối. Phase 1 (đăng nhập) được đưa lên đầu thứ tự triển khai nhưng vẫn mang mốc 10–16/12.
- [ ] **Chia việc quá nhỏ cho 4 người.** [PLAN.md](PLAN.md) có khoảng 20 nhóm việc và nhiều worktree. Công ghép mã và đồng bộ hợp đồng giữa các nhóm sẽ chiếm phần lớn thời gian.
- [ ] **Đề xuất thứ tự làm.** Dựng bản tối thiểu chạy được từ đầu đến cuối trước (nạp tài liệu → Dense + BM25 → Generator có trích dẫn → giao diện). Sau đó mới bổ sung Planner, Validator và các vòng thử lại.

## 2. Lỗi thiết kế làm sai chức năng khi dùng thật

- [ ] **Hỏi lại để làm rõ không hoạt động.** `POST /chat` chỉ nhận `question`. Sau khi hệ thống trả `clarification_required`, phần trả lời bổ sung của người dùng được gửi như một câu hỏi mới và mất ngữ cảnh câu trước. Thiết kế cũng không lưu lịch sử hội thoại nên câu hỏi nối tiếp như "còn khóa 2022 thì sao?" không hiểu được. Cần thêm `conversation_id`, bảng lưu hội thoại và quy định số lượt trước được gửi kèm.
- [ ] **Quy chế áp dụng theo khóa nhưng mỗi `doc_id` chỉ có một bản active.** Sinh viên khóa cũ thường vẫn theo quy chế hoặc chương trình cũ, học phí cũng thay đổi theo năm học. Khi bản cũ chuyển sang `superseded` và bị loại khỏi truy xuất, sinh viên khóa cũ nhận câu trả lời sai nhưng vẫn có trích dẫn hợp lệ. Cần thêm metadata đối tượng áp dụng (khóa, hệ, năm học) và cho phép nhiều bản cùng có hiệu lực.
- [ ] **Thiếu ngày hết hiệu lực và xử lý văn bản có hiệu lực trong tương lai.** Lịch thi và thông báo hết giá trị sau một thời gian nhưng metadata không có ngày hết hiệu lực. Văn bản ban hành trước ngày hiệu lực đang để "chốt trong review". Thiếu hai điểm này, hệ thống sẽ trả lịch thi cũ hoặc áp dụng quy định trước ngày có hiệu lực.
- [ ] **Admin không sửa được metadata và không nạp lại được tài liệu đã gỡ.** Hash trùng luôn trả "đã tồn tại", nên khi Admin nhập sai `effective_date` hoặc muốn đưa lại tài liệu đã gỡ với cùng tệp thì bị chặn. API thiếu thao tác sửa metadata, khôi phục tài liệu và xem lịch sử phiên bản.
- [ ] **Thứ tự phiên bản chưa có quy tắc.** `version` do Admin nhập tự do. Nạp một bản cũ hơn bản đang active sẽ công bố bản cũ và đẩy bản mới hơn sang `superseded`. Cần quy định so sánh theo `effective_date` hoặc theo số phiên bản.
- [ ] **Nạp tài liệu đồng bộ sẽ quá thời gian chờ.** `POST /documents` chỉ trả `201` khi tài liệu đã sẵn sàng. Một PDF vài trăm trang phải trích xuất, chia đoạn và chạy bge-m3 trên CPU, có thể mất vài phút, vượt thời gian chờ HTTP thông thường. Nên trả `202` kèm mã job và trạng thái `processing`, `ready`, `failed` để giao diện theo dõi.
- [ ] **Thiếu thao tác mở tệp gốc.** Trích dẫn chỉ hiển thị đoạn trích. Muốn đối chiếu văn bản gốc thì cần endpoint tải hoặc xem tệp trong `uploads/` có kiểm tra quyền.
- [ ] **"Quyền đọc" được nhắc nhiều nhưng chưa có mô hình dữ liệu.** Hệ thống chỉ có hai vai trò và mọi người dùng đều đọc được mọi tài liệu. Cần chọn một trong hai hướng. Hướng thứ nhất là bỏ điều kiện quyền đọc theo tài liệu. Hướng thứ hai là thêm danh sách quyền truy cập cho từng tài liệu, ví dụ tài liệu nội bộ chỉ dành cho cán bộ.

## 3. Rủi ro kỹ thuật

- [ ] **Mục tiêu p50 ≤ 4,5 giây khó đạt.** Câu đơn giản vẫn qua phân loại, embedding truy vấn, BM25, Cross-Encoder trên 10–15 ứng viên, Generator và Validator, tức ít nhất 2–3 lần gọi LLM nối tiếp cộng bge-reranker-v2-m3 trên CPU. Nếu dùng Llama 3 qua Ollama trên máy cá nhân thì gần như không đạt. Tài liệu cũng chưa ghi cấu hình phần cứng (CPU/GPU, RAM).
- [ ] **Bước phân loại câu hỏi chưa có người làm.** Chưa rõ bước này dùng quy tắc hay gọi LLM, và nếu gọi LLM thì thuộc vai trò nào. Bước này quyết định câu hỏi có bị coi là mơ hồ hoặc ngoài phạm vi, nên ảnh hưởng trực tiếp đến tỷ lệ từ chối nhầm.
- [ ] **Chưa tính đến nhiều người dùng đồng thời.** Chỉ có phép đo tuần tự 100 lượt. Embedding và Cross-Encoder chạy trong tiến trình FastAPI sẽ chặn event loop nếu không đưa ra thread pool hoặc worker riêng. Khi chạy nhiều worker uvicorn, mỗi worker nạp lại bge-m3 và reranker (mỗi mô hình khoảng 2 GB), và quy tắc khởi tạo một lần chỉ đúng trong từng tiến trình. Cần đặt mục tiêu số người dùng đồng thời và kiểm thử tải tối thiểu.
- [ ] **Chỉ mục BM25 chưa rõ cách lưu và đồng bộ.** Nếu giữ trong bộ nhớ, cần cơ chế nạp lại khi công bố phiên bản mới và bảo đảm các worker thấy cùng dữ liệu. Cách tách từ tiếng Việt (theo âm tiết hay theo từ) chưa chốt và ảnh hưởng đến việc tìm mã văn bản dạng `123/QĐ-HV`.
- [ ] **Lọc ChromaDB bằng danh sách `chunk_id` cần thử sớm.** Mỗi truy vấn phải truyền danh sách tối đa khoảng 6.000 `chunk_id`, và một câu hỏi có thể có đến 4 truy vấn con. Phương án đơn giản hơn là lưu `doc_id` và `version` trong metadata ChromaDB để lọc, còn PostgreSQL vẫn quyết định bản nào được công bố. Hiệu năng cách hiện tại chưa được đo.
- [ ] **Chia đoạn theo ký tự làm vỡ bảng học phí.** Cắt 500–800 ký tự tách dòng dữ liệu khỏi tiêu đề cột nên số liệu mất ngữ cảnh. Bảng cần cách chia riêng, ví dụ mỗi dòng kèm lại tiêu đề cột.
- [ ] **Llama 3 trả lời tiếng Việt và giữ định dạng trích dẫn chưa ổn định**, nhất là bản 8B. Cần thử trên tập phát triển trước khi chốt mô hình cho Generator.
- [ ] **Lịch học và lịch thi theo từng cá nhân nằm ngoài khả năng của RAG.** Dữ liệu này nằm trong hệ thống quản lý sinh viên, vốn đã ghi là ngoài phạm vi. Nên giới hạn phần lịch ở các thông báo chung.

## 4. Bảo mật và vận hành

- [ ] **Quy trình tài khoản chưa có.** Chưa có cách cấp tài khoản cho hàng nghìn sinh viên (nhập hàng loạt hoặc SSO của trường), đổi và quên mật khẩu, khóa tài khoản và thu hồi token. API thiếu thao tác quản lý người dùng.
- [ ] **Chưa giới hạn tần suất gọi.** `/auth/login` có thể bị dò mật khẩu và `/chat` có thể bị lạm dụng để tiêu quota LLM. Cần giới hạn theo IP, theo tài khoản và đặt quota cho mỗi người dùng.
- [ ] **Tài liệu nguồn có thể chứa dữ liệu cá nhân.** Thông báo học bổng và danh sách thi thường có họ tên, mã sinh viên và điểm. Che PII trong câu hỏi không ngăn hệ thống trả nội dung này cho người khác. Cần quy định loại tài liệu chứa danh sách cá nhân khỏi kho hoặc che PII ngay lúc nạp.
- [ ] **Thiếu nhật ký thao tác quản trị và kênh phản hồi.** Chưa ghi ai nạp hoặc gỡ tài liệu và vào lúc nào. Chưa có nút đánh giá câu trả lời để phát hiện câu sai khi chạy thật.
- [ ] **Thiếu phương án sao lưu và khôi phục.** PostgreSQL, `uploads/` và ChromaDB cần được sao lưu nhất quán theo cùng thời điểm. Nên ghi rõ ChromaDB có thể dựng lại từ nội dung chunk trong PostgreSQL, giống cách đã ghi cho BM25.

## 5. Điều kiện pháp lý khi dùng với người dùng thật

- [ ] **Bảo vệ dữ liệu cá nhân.** Hệ thống lưu tài khoản, câu hỏi và nhật ký của sinh viên, và có thể gửi câu hỏi tới nhà cung cấp LLM ở nước ngoài. Vì vậy hệ thống thuộc phạm vi Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15 và Nghị định 356/2025/NĐ-CP, có hiệu lực từ 01/01/2026. Khi triển khai thật cần thông báo xử lý dữ liệu hoặc lấy sự đồng ý của người dùng, lập đánh giá tác động xử lý dữ liệu và xem xét quy định chuyển dữ liệu ra nước ngoài khi dùng API nước ngoài. Chạy mô hình cục bộ qua Ollama giúp tránh phần chuyển dữ liệu ra nước ngoài. [Luật 91/2025/QH15](https://chinhphu.vn/?docid=214590&pageid=27160), [Nghị định 356/2025/NĐ-CP](https://vanban.chinhphu.vn/?docid=216387&pageid=27160)
- [ ] **Sự cho phép của PTIT.** Sản phẩm mang tên "Trợ lý PTIT" và phục vụ sinh viên thật cần nhà trường cho phép dùng tên, dùng tài liệu và gửi tài liệu nội bộ tới nhà cung cấp bên ngoài. Giao diện cần hiển thị câu nhắc thông tin chỉ mang tính tham khảo. Ý này có trong [PROJECT.md](PROJECT.md) nhưng chưa thành yêu cầu giao diện trong [REQUIREMENTS.md](REQUIREMENTS.md).

## 6. Chỗ chưa nhất quán giữa các tài liệu

- [ ] **Trạng thái lỗi của API chat.** [API.md](API.md) chỉ có 3 trạng thái nghiệp vụ, còn lỗi dịch vụ và quá thời gian trả qua HTTP `503` và `504`. [REQUIREMENTS.md](REQUIREMENTS.md) lại coi "lỗi dịch vụ" là một trạng thái hiển thị của giao diện. Cần chốt cách frontend nhận và phân biệt hai loại phản hồi.
- [ ] **Cách đo Faithfulness.** Chấm trên câu đã trả lời có thể che khuất tỷ lệ câu hợp lệ bị từ chối. Báo cáo cùng số mẫu, độ bao phủ trả lời và tỷ lệ từ chối nhầm.
- [ ] **Quy tắc "chỉ khởi tạo các class 1 lần duy nhất".** Câu này trong [ARCHITECTURE.md](ARCHITECTURE.md) quá rộng vì DTO và session theo request vẫn phải tạo mới. [CONVENTIONS.md](CONVENTIONS.md) đã giới hạn đúng cho Service, Repository và client dùng chung, nên sửa ARCHITECTURE cho khớp.

## 7. Ưu tiên xử lý

Nếu sản phẩm chỉ dùng làm đồ án demo, các mục 4 và 5 có thể ghi thành giới hạn đã biết trong báo cáo. Ba lỗi ở mục 2 gồm hỏi lại để làm rõ, quy chế theo khóa và nạp tài liệu đồng bộ vẫn cần sửa vì chúng làm sai chức năng ngay khi demo.

---

## Cập nhật lúc 15:17 ngày 03/12/2026

Rà soát lại `README.md`, `AGENTS.md` và các tài liệu trong `docs/` trừ đề cương gốc AICourse. Mục tiêu được dùng để đánh giá là một bản hoàn chỉnh nhất có thể chạy được, phục vụ số người dùng thấp. Thư mục `backend/` và `frontend/` vẫn trống.

### Đánh giá chung

Bộ tài liệu đã khớp nhau ở phần lớn nghiệp vụ. 12 mục trong bảng "Các mục đã cập nhật" xuất hiện nhất quán trong API, DATABASE, SECURITY, REQUIREMENTS và PLAN. Phạm vi áp dụng theo khóa cũng đã được bổ sung. Quy mô 30–50 văn bản và khoảng 6.000 chunk đủ nhỏ để chạy trên một máy với một tiến trình backend, nên thiết kế khả thi về kỹ thuật. Rủi ro lớn nhất là khối lượng việc so với 13 ngày còn lại, cộng với một số điểm chưa chốt khiến người viết mã phải dừng lại hỏi.

### Mục cũ đã xử lý trong tài liệu

Các ý quy chế theo khóa, ngày hết hiệu lực, sửa metadata và khôi phục, thứ tự phiên bản, nạp bất đồng bộ, mở tệp gốc, quyền đọc, quy trình tài khoản, giới hạn tần suất, dữ liệu cá nhân trong nguồn, nhật ký và phản hồi, trạng thái lỗi của API chat, cách đo Faithfulness và quy tắc khởi tạo class trong ARCHITECTURE đã có phương án nhất quán. Các ý này chỉ còn chờ triển khai và kiểm thử.

### Mục cũ còn mở

- [ ] **Hỏi lại để làm rõ vẫn chưa hoạt động.** `POST /chat` vẫn chỉ nhận `question` và DATABASE chưa có chỗ lưu câu hỏi đang chờ làm rõ. Vấn đề nặng hơn bản cũ vì DATABASE mục 4 nay dựa vào việc hỏi lại để chọn phạm vi khóa, hệ hoặc năm học. Sinh viên hỏi "điều kiện tốt nghiệp là gì?" sẽ nhận `clarification_required`, trả lời "khóa 2022" và hệ thống coi đó là một câu hỏi mới. Cách gọn cho bản đầu là trả thêm mã yêu cầu trong kết quả `clarification_required`, cho `POST /chat` nhận mã đó kèm phần bổ sung, rồi ghép câu gốc với phần bổ sung trước bước phân loại. Lưu khóa và hệ đào tạo trong hồ sơ tài khoản sinh viên khi Admin cấp tài khoản sẽ giảm phần lớn các lần phải hỏi lại. Cả hai thay đổi đều chạm hợp đồng API và schema nên cần duyệt theo [AGENTS.md](../AGENTS.md).
- [ ] **Độ trễ và phần cứng.** Tài liệu chưa ghi máy chạy và chưa chốt mô hình cho từng vai trò. Mỗi câu đi qua ít nhất phân loại, Generator và Validator, câu nhiều ý thêm Planner. Bước "kiểm tra bao phủ" trong [WORKFLOW.md](WORKFLOW.md) chưa ghi có gọi LLM hay không. Mốc p50 ≤ 4,5 giây chỉ thực tế khi dùng API LLM có độ trễ thấp và đã đo bge-m3 cùng reranker trên máy chạy thật. Llama 3 qua Ollama trên CPU máy cá nhân không đạt mốc này. Gộp phân loại vào cùng lần gọi Planner, để một lần gọi trả cả tuyến xử lý lẫn truy vấn con, bớt được một lượt gọi cho mọi câu.
- [ ] **Cách phân loại câu hỏi.** P3-B đã nhận phần này nhưng vẫn chưa chốt dùng quy tắc hay LLM.
- [ ] **BM25.** Chưa ghi cách lưu, cách nạp lại khi công bố và cách tách từ tiếng Việt. Với một tiến trình backend, BM25 có thể nằm trong bộ nhớ và được dựng lại từ PostgreSQL mỗi khi có phiên bản đổi trạng thái. Cách tách từ cần giữ nguyên mã văn bản dạng `123/QĐ-HV`.
- [ ] **Lọc ChromaDB bằng danh sách `chunk_id`.** WORKFLOW và DATABASE vẫn truyền tập `chunk_id` lấy từ PostgreSQL. Lưu thêm mã phiên bản trong metadata ChromaDB rồi lọc theo danh sách phiên bản đủ điều kiện, thường chỉ vài chục mục, sẽ gọn hơn. PostgreSQL vẫn quyết định phiên bản nào được phục vụ.
- [ ] **Bảng học phí.** DATABASE mục 2 vẫn chỉ có quy tắc chia theo ký tự. PLAN mới có bước đối chiếu sau trích xuất, chưa có quy tắc chia bảng riêng.
- [ ] **Chất lượng tiếng Việt của Llama 3** vẫn cần thử trên tập phát triển trước khi chốt Generator.
- [ ] **Lịch học và lịch thi cá nhân.** [PROJECT.md](PROJECT.md) vẫn liệt kê lịch học, lịch thi trong phạm vi tra cứu. Nên ghi rõ phạm vi chỉ gồm thông báo chung.
- [ ] **Nhiều người dùng đồng thời và sao lưu** chưa có trong tài liệu. Phần đề xuất bên dưới có cách xử lý cho quy mô thấp.
- [ ] **Câu nhắc thông tin chỉ mang tính tham khảo** vẫn chưa thành yêu cầu giao diện trong [REQUIREMENTS.md](REQUIREMENTS.md) mục 4.
- [ ] **Điều kiện pháp lý** giữ nguyên nhận xét cũ. Nếu chỉ chạy cho nhóm nhỏ trong phạm vi đồ án, ghi thành giới hạn đã biết trong báo cáo.
- [ ] **Tiến độ.** Repo vẫn trống và còn 13 ngày đến 16/12. [PLAN.md](PLAN.md) vẫn có 19 nhóm việc, và mốc chạy Ragas 07–09/12 vẫn đứng trước lúc Phase 3 xong.

### Chỗ chưa nhất quán mới phát hiện

- [ ] **Bộ lọc chủ đề không có trường dữ liệu.** Bước truy xuất trong WORKFLOW và DATABASE mục 4 lọc `chunk_id` theo chủ đề, lượt bổ sung nới bộ lọc chủ đề. DATABASE mục 3 không có trường chủ đề cho tài liệu, phiên bản hay chunk, và chưa tài liệu nào ghi ai suy ra chủ đề từ câu hỏi. Có thể thêm trường chủ đề với danh mục cố định (quy chế, học phí/học bổng, thủ tục, thông báo) và để Planner trả chủ đề. Với 30–50 văn bản, bỏ bộ lọc này trong bản đầu ít ảnh hưởng chất lượng truy xuất.
- [ ] **Rà soát dữ liệu cá nhân không có chỗ trong luồng nạp.** SECURITY mục 2 và WORKFLOW bước 2 yêu cầu ghi nhận Admin đã rà soát và giữ tệp ở vùng tạm cho tới khi duyệt. `POST /documents` không có trường xác nhận rà soát, tác vụ nạp chỉ có `processing`, `ready`, `failed`, và API không có thao tác duyệt. Cách đơn giản là bắt buộc trường xác nhận đã rà soát trong form nạp, thêm bước quét mẫu PII có cấu trúc (mã sinh viên, CCCD, số điện thoại) và cho tác vụ `failed` với mã lỗi riêng khi phát hiện. Cách này không cần thêm trạng thái chờ duyệt.
- [ ] **Mở tệp từ trích dẫn khi dùng JWT.** API trả `file_url` để mở tệp, còn đăng nhập trả JWT. Nếu frontend gửi JWT qua header `Authorization`, liên kết mở tab mới sẽ không mang token và nhận `401`. [API.md](API.md) đang để hình thức giữ phiên trên frontend chờ duyệt, nên cần chốt cùng lúc. Ba cách khả thi là giữ phiên bằng cookie `HttpOnly`, frontend tải tệp bằng `fetch` rồi mở từ blob, hoặc backend cấp URL có chữ ký ngắn hạn.
- [ ] **Tác vụ nạp sau khi khởi động lại.** REQUIREMENTS mục 1 yêu cầu kiểm tra trạng thái tác vụ sau khởi động lại, DATABASE yêu cầu mỗi phiên bản chỉ có một tác vụ chạy. Tài liệu chưa ghi cách xử lý tác vụ còn `processing` khi tiến trình dừng giữa chừng. Với một tiến trình xử lý nạp, lúc khởi động chỉ cần đưa các tác vụ `processing` về hàng chờ. Khi có nhiều tiến trình, nhận tác vụ bằng `SELECT ... FOR UPDATE SKIP LOCKED` của PostgreSQL.
- [ ] **Bộ đếm giới hạn tần suất.** SECURITY yêu cầu bộ đếm dùng chung giữa các tiến trình, nhưng bảng công nghệ không có kho đếm. Với một tiến trình backend, bộ đếm trong bộ nhớ là đủ. Khi cần giữ qua khởi động lại hoặc chạy nhiều tiến trình, dùng một bảng PostgreSQL. Nên sửa câu trong SECURITY theo cách được chọn.
- [ ] **Mô tả mã `404`.** Bảng lỗi trong API.md chỉ ghi `404` cho thao tác quản trị, trong khi endpoint tệp trả `404` cho người dùng không có quyền đọc.
- [ ] **Docker chưa có trong bảng công nghệ.** REQUIREMENTS mục 6 và P1-A dùng Docker cho nghiệm thu lưu trữ, nhưng bảng công nghệ trong PROJECT không có Docker. Cần ghi Docker là tùy chọn hay bắt buộc.
- [ ] **Công cụ cho Definition of Done chưa chốt.** AGENTS.md yêu cầu build, type checking, lint và test thành công. Tài liệu chưa chốt công cụ cho từng việc, frontend dùng JavaScript hay TypeScript, thư viện đọc PDF/DOCX, ORM và migration, thư viện BM25, cách tách từ tiếng Việt và thư viện JWT. AGENTS.md cấm tự cài dependency mới, nên mỗi agent sẽ phải dừng lại hỏi ở từng hạng mục. Chốt danh sách phụ thuộc trong P1-A trước khi chia worktree sẽ tránh tình trạng này.
- [ ] **Tên tệp AGENT.md.** Tiêu đề bên trong ghi `AGENTS.md` nhưng tệp tên `AGENT.md`. Codex và nhiều agent khác chỉ tự nạp tệp `AGENTS.md`, nên quy tắc trong tệp có thể bị bỏ qua khi làm trong worktree. Nếu đổi tên, cần sửa các liên kết `../AGENT.md` trong CONVENTIONS, WORKFLOW, PLAN và SUMMARY.
- [ ] **CONVENTIONS dẫn tới quy tắc đã bỏ.** CONVENTIONS ghi khởi tạo Service, Repository và client dùng chung "theo quy tắc kiến trúc", nhưng ARCHITECTURE không còn quy tắc khởi tạo. Nên thêm một dòng ngắn vào ARCHITECTURE hoặc bỏ cụm này.

### Đề xuất cho bản chạy được với số người dùng thấp

- **Một tiến trình backend.** Chạy FastAPI với một worker uvicorn. bge-m3 và reranker nạp một lần, các bước suy luận chạy trong thread pool để event loop vẫn nhận request. BM25 và bộ đếm giới hạn tần suất nằm trong bộ nhớ. Tiến trình xử lý nạp chạy như luồng nền hoặc tiến trình riêng đọc bảng tác vụ trong PostgreSQL. Cấu hình này loại bỏ các vấn đề đồng bộ giữa nhiều worker nêu ở mục 3 cũ.
- **Gỡ tài liệu chỉ đổi trạng thái.** Giữ vector và chunk khi gỡ để khôi phục chỉ cần đổi trạng thái trong PostgreSQL. Bản đầu có thể bỏ nhánh `202` dựng lại chỉ mục khi khôi phục.
- **Phản hồi chat một lần.** Frontend hiển thị trạng thái đang xử lý và chờ một phản hồi trong tối đa 20 giây. Luồng tiến độ để sau bản đầu.
- **Phạm vi áp dụng tối giản.** Phạm vi gồm "chung" hoặc danh sách khóa, khóa lấy từ hồ sơ tài khoản và chỉ hỏi lại khi tài khoản không có khóa. Hệ đào tạo và năm học thêm khi tài liệu thực tế cần.
- **Đặt lại mật khẩu.** Ghi rõ Admin tạo mã và trao trực tiếp cho người dùng, vì dự án không có dịch vụ email cho "kênh nội bộ đã xác minh".
- **Sao lưu.** Một script dừng ghi, dump PostgreSQL, sao chép `uploads/` và thư mục ChromaDB vào cùng một thư mục có dấu thời gian. Ghi rõ ChromaDB và BM25 dựng lại được từ chunk trong PostgreSQL.

Gom 19 nhóm việc trong PLAN thành 4 luồng theo người gồm backend nền, xác thực và quản trị tài liệu, nạp và truy xuất, điều phối mô hình (phân loại, Planner, Generator, Validator, Decision Gate), giao diện cùng bộ câu hỏi đánh giá. Lịch đề xuất dưới đây ưu tiên có bản chạy đầu cuối sớm.

| Ngày | Đầu ra chạy được |
| --- | --- |
| 03–05/12 | Nền mã và danh sách phụ thuộc đã chốt, đăng nhập Admin/User, nạp tệp qua tác vụ nền, Dense + BM25, Generator có trích dẫn, giao diện chat tối thiểu. Một câu hỏi đi hết từ giao diện đến trích dẫn. |
| 06–09/12 | Phiên bản và hiệu lực, nhóm đọc, mở tệp, Cross-Encoder, Validator, từ chối và hỏi lại có ngữ cảnh. Bắt đầu soạn tập phát triển. |
| 10–12/12 | Planner, Decision Gate với lượt bổ sung, retry và fallback, giao diện quản trị, giới hạn tần suất, phản hồi. Chọn τ₁, τ₂ trên tập phát triển. |
| 13–14/12 | Đóng băng cấu hình, chạy Ragas trên tập kiểm thử, đo độ trễ, kiểm thử theo SECURITY mục 5. |
| 15–16/12 | Sửa lỗi, báo cáo, slide và gói bàn giao. |

Nếu chậm tiến độ, có thể ghi thành giới hạn đã biết các phần nhập tài khoản theo lô, Planner (câu nhiều ý truy xuất bằng câu gốc), lượt truy xuất bổ sung, mô hình dự phòng và giao diện xem nhật ký quản trị. Các phần cần giữ vì thiếu chúng hệ thống trả sai ngay khi demo gồm hỏi lại có ngữ cảnh, chọn phiên bản theo hiệu lực và phạm vi, quyền đọc theo nhóm và Validator chặn bản nháp sai.

### Cần chốt trước khi viết mã

1. Máy chạy, mô hình cho Planner, Generator, Validator và mô hình dự phòng.
2. Thay đổi API cho hỏi lại có ngữ cảnh và trường khóa trong tài khoản.
3. Giữ hay bỏ bộ lọc chủ đề.
4. Cách giữ phiên trên frontend và cách mở tệp nguồn.
5. Danh sách phụ thuộc và lệnh build, type checking, lint, test.
6. Lịch rút gọn và cách chia 4 luồng.

---

## Cập nhật lúc 15:48 ngày 03/12/2026

Đọc lại `README.md`, `AGENTS.md` và các tài liệu trong `docs/` trừ đề cương gốc AICourse. Các tài liệu đã được sửa sau bản 15:17, nên phần này ghi lại mục đã đóng, mục còn mở và đề xuất cụ thể cho từng mục. Số dòng ghi theo nội dung tệp lúc 15:48. Thư mục `backend/` và `frontend/` vẫn trống.

### Đánh giá chung

Bộ tài liệu đã thống nhất ở các luồng chính gồm nạp tài liệu, chọn phiên bản theo hiệu lực và khóa, quyền đọc, hỏi lại có mã làm rõ, kiểm chứng và mở tệp nguồn. Với quy mô một máy, một worker và vài chục người dùng, thiết kế khả thi. Phần còn thiếu chủ yếu là thông tin endpoint mô hình, cách tính các ngưỡng, danh sách phụ thuộc và vài chỗ hợp đồng API chưa đủ để viết mã. Tiến độ vẫn là rủi ro lớn nhất.

### Mục đã đóng kể từ bản 15:17

Hỏi lại có ngữ cảnh bằng `clarification_id` và `supplement`, khóa trong hồ sơ sinh viên, phân loại bằng quy tắc, BM25 trong bộ nhớ và giữ trọn mã văn bản, lọc ChromaDB bằng `version_id` với `$in`, bỏ bộ lọc chủ đề ở bản đầu, chia bảng học phí theo dòng, lịch học và lịch thi chỉ gồm thông báo chung, câu nhắc tham khảo trong REQUIREMENTS mục 4, phục hồi tác vụ nạp sau khởi động lại, mô tả mã `404` cho endpoint tệp, Docker là tùy chọn, quy tắc khởi tạo trong ARCHITECTURE, bộ đếm tần suất trong bộ nhớ thống nhất giữa SECURITY và ARCHITECTURE, quy trình sao lưu và mở tệp từ trích dẫn bằng cookie cho `/uploads/`. Các mục này chỉ còn chờ triển khai và kiểm thử, phần chi tiết còn thiếu được ghi ở các mục bên dưới.

### A. Hỏi đáp và điều phối

- [ ] **1. Chưa có thông tin endpoint mô hình.** API.md dòng 3 và 46, PLAN.md dòng 83 vẫn để trống URL, cách xác thực, tên mô hình và định dạng request/response. P3-B đến P3-E không ghép được với mô hình thật khi thiếu các thông tin này. Đề xuất xin ngay thông tin endpoint cho Planner, Generator, Validator và endpoint dự phòng nếu có. Trong lúc chờ, viết một lớp client dùng chung cho cả ba vai trò theo định dạng chat completions kiểu OpenAI, định dạng mà Ollama, vLLM và nhiều dịch vụ khác hỗ trợ, rồi dựng một endpoint giả trả JSON mẫu để các nhóm kiểm thử. Sửa ở API.md mục "API mô hình do người dùng cung cấp".
- [ ] **2. Bộ chấm Ragas chưa có mô hình giám khảo.** PLAN.md dòng 74 yêu cầu giám khảo độc lập với Validator nhưng chưa ghi giám khảo chạy qua endpoint nào. Ragas cần một LLM giám khảo và một mô hình embedding cho Answer Relevancy. Đề xuất dùng một mô hình khác Validator trên endpoint riêng và dùng bge-m3 làm embedding. Việc nối Ragas với endpoint riêng có thể cần thêm gói tích hợp của LangChain, nhóm cần nêu tên gói và giải thích theo CONVENTIONS.md dòng 21 trước khi cài. Sửa ở PLAN.md nhóm P4-B và bảng rủi ro.
- [ ] **3. Ngày đang xét chưa được định nghĩa.** DATABASE.md dòng 48 chọn bản có `effective_date` không sau "ngày đang xét", nhưng chưa tài liệu nào ghi ngày này lấy từ đâu. Đề xuất dùng ngày hiện tại theo giờ Việt Nam. Câu hỏi nêu năm học hoặc ngày khác ở bản đầu vẫn dùng ngày hiện tại và được ghi thành giới hạn đã biết. Nếu còn thời gian, cho Planner trả thêm trường ngày. Sửa ở DATABASE.md mục 4 và WORKFLOW.md bước truy xuất.
- [ ] **4. Chưa có quy tắc nhận biết thiếu khóa sau truy xuất.** DATABASE.md dòng 47 chỉ hỏi lại khi phạm vi ảnh hưởng kết quả, WORKFLOW.md dòng 23 hỏi lại khi "nguồn cho thấy thiếu khóa áp dụng", nhưng chưa ghi cách kiểm tra. Đề xuất khi cả câu hỏi và hồ sơ đều không có khóa, tập phiên bản đủ điều kiện gồm phạm vi chung và mọi phạm vi theo khóa. Nếu các đoạn được giữ lại có đoạn thuộc phiên bản theo khóa, trả `clarification_required` với trường cần bổ sung là khóa. Nếu chỉ có đoạn thuộc phạm vi chung thì trả lời bình thường. Sửa ở WORKFLOW.md bước Decision Gate sau truy xuất.
- [ ] **5. Khóa chưa có định dạng chuẩn.** Sinh viên có thể viết "khóa 2022", "K22" hoặc "D22", trong khi `cohort` và `cohorts` chưa có kiểu dữ liệu. Đề xuất lưu khóa là năm nhập học dạng số nguyên bốn chữ số và viết hàm chuẩn hóa các cách viết phổ biến trước bước phân loại. Sửa ở DATABASE.md mục 3, API.md dòng 12 và 17.
- [ ] **6. Câu hỏi nối tiếp chưa được hỗ trợ.** Mã làm rõ chỉ xử lý câu đang chờ bổ sung. Câu "còn khóa 2021 thì sao?" sau một câu trả lời vẫn được xử lý như câu mới. Đề xuất giữ phạm vi này ở bản đầu, ghi thành giới hạn đã biết trong REQUIREMENTS.md mục 2 và để giao diện nhắc người dùng hỏi câu đầy đủ.
- [ ] **7. Planner chưa có cấu trúc JSON và Plan Validator chưa có cách kiểm tra mức liên quan.** Đề xuất cố định JSON gồm `subqueries` có 1–4 chuỗi và `cohort` khi câu hỏi nêu khóa, kiểm tra bằng Pydantic. Plan Validator viết bằng code, loại truy vấn trùng sau khi chuẩn hóa, giới hạn độ dài và dùng độ tương đồng bge-m3 giữa từng truy vấn con với câu gốc để loại truy vấn lạc đề. Cách này không tốn thêm lượt gọi mô hình. Sửa ở WORKFLOW.md bước lập kế hoạch và REQUIREMENTS.md dòng 16.
- [ ] **8. Kiểm tra bao phủ và τ₁ chưa có cách tính.** Đề xuất đưa điểm reranker qua hàm sigmoid về khoảng 0–1. Mỗi truy vấn con cần ít nhất một đoạn đạt τ₁. Câu đơn chỉ có một truy vấn nên điều kiện trở thành điểm cao nhất đạt τ₁. Lượt bổ sung chỉ chạy lại truy vấn con còn thiếu và tăng top-k mỗi nhánh từ 20 lên 50. Các con số là điểm xuất phát để chỉnh trên tập phát triển. Sửa ở WORKFLOW.md bước Decision Gate và kiểm tra bao phủ.
- [ ] **9. Validator và τ₂ chưa có cách tính.** Đề xuất chia hai lớp. Lớp code kiểm tra mọi `[n]` trỏ tới đoạn có trong ngữ cảnh, câu chứa số liệu có trích dẫn và số liệu xuất hiện trong đoạn được trích. Lớp mô hình trả JSON gắn nhãn có căn cứ hoặc thiếu căn cứ cho từng khẳng định, τ₂ là tỷ lệ khẳng định có căn cứ và mặc định bằng 1. Bản nháp trượt lớp code được sinh lại ngay mà không gọi Validator. Sửa ở WORKFLOW.md bước sinh và kiểm chứng, PLAN.md nhóm P3-D.
- [ ] **10. Retry có thể bị nhân lên.** WORKFLOW.md dòng 38 cho thử lại tối đa một lần, nhưng nhiều thư viện HTTP và SDK mô hình tự retry theo mặc định. Đề xuất tắt retry của thư viện, để pipeline quản lý toàn bộ retry và đặt timeout mỗi lần gọi bằng thời gian còn lại của ngân sách 20 giây. Sửa ở WORKFLOW.md mục 3 và PLAN.md nhóm P3-E.
- [ ] **11. Che PII trong ngữ cảnh làm hỏng câu trả lời.** SECURITY.md dòng 26 che số điện thoại và dãy 12 số trong ngữ cảnh gửi mô hình. Tài liệu thủ tục thường có số điện thoại phòng ban và số tài khoản nộp học phí, nên Generator nhận ngữ cảnh đã che sẽ trả lời thiếu và Validator không đối chiếu được số liệu. Tài liệu nguồn đã qua rà soát PII khi nạp. Đề xuất chỉ che câu hỏi và truy vấn con, ngữ cảnh gửi nguyên văn bản đã duyệt. Nếu nhóm vẫn muốn che ngữ cảnh, dùng danh sách ngoại lệ cho số liên hệ và số tài khoản chính thức. Sửa ở SECURITY.md mục 3.
- [ ] **12. Độ trễ và phần cứng.** Chưa có máy chạy cụ thể. bge-m3 và bge-reranker-v2-m3 mỗi mô hình khoảng 568 triệu tham số, ước lượng khoảng 5 GB RAM cho cả hai khi chạy fp32, cần đo lại. Câu có bốn truy vấn con có thể phải xếp hạng lại tới 60 cặp trên CPU. Đề xuất ghi máy chạy tối thiểu 16 GB RAM, đo trong tuần đầu thời gian embedding, reranker và một lần gọi mỗi vai trò. Gộp ứng viên của các truy vấn con, bỏ trùng rồi xếp hạng lại trong một lô. Nếu số đo vượt mốc p50 ≤ 4,5 giây, báo cáo số đo thực tế cùng cấu hình máy. Sửa ở PROJECT.md bảng công nghệ và REQUIREMENTS.md dòng 46.
- [ ] **13. Chọn mô hình Generator.** Đề xuất thử 2–3 ứng viên trên khoảng 30 câu của tập phát triển theo tiêu chí ở REQUIREMENTS.md dòng 37 và chốt trước 09/12 để còn thời gian chọn τ₁, τ₂. Sửa ở PLAN.md nhóm P3-C.

### B. Dữ liệu và nạp tài liệu

- [ ] **14. Rà soát PII chưa có chỗ trong API và dữ liệu.** SECURITY.md dòng 19 và WORKFLOW.md dòng 8 yêu cầu ghi nhận rà soát và chỉ dùng tệp đã duyệt. `POST /documents` chưa có trường xác nhận, tác vụ nạp chưa có bước duyệt và API chưa có thao tác duyệt. Đề xuất thêm trường bắt buộc `pii_reviewed` trong form nạp, thiếu thì trả `422`, lưu người xác nhận và thời điểm vào phiên bản. Tác vụ nạp quét mẫu mã sinh viên và CCCD, nếu khớp thì chuyển `failed` với mã `pii_detected`. Số điện thoại và email chỉ ghi cảnh báo vì thường là thông tin liên hệ công khai. Sửa ở API.md dòng 17, DATABASE.md mục 3 và WORKFLOW.md bước 2.
- [ ] **15. Trình đọc tệp chưa giữ được cấu trúc bảng.** DATABASE.md dòng 22 yêu cầu tách bảng học phí theo dòng. Trình đọc DOCX và PDF mặc định qua LangChain trả về văn bản phẳng nên mất cấu trúc dòng và cột. Đề xuất đọc bảng trong DOCX bằng thư viện đọc trực tiếp cấu trúc bảng, ví dụ python-docx. Bảng trong PDF do Admin chuyển tay sang DOCX, đối chiếu với bản gốc rồi nạp, trường nguồn gốc ghi PDF gốc. Các thư viện đọc tệp là phụ thuộc mới và cần giải thích theo CONVENTIONS.md dòng 21 trước khi cài. Sửa ở DATABASE.md mục 2 và PLAN.md nhóm P2-B.
- [ ] **16. Tách từ cho BM25.** DATABASE.md dòng 23 tách theo khoảng trắng và dấu câu, tức theo âm tiết. Từ nhiều âm tiết như "học phí" bị tách thành hai token rời, nên đoạn chứa "học" và "phí" ở xa nhau vẫn được điểm cao. Đề xuất thêm token ghép từ hai âm tiết liền kề bên cạnh token âm tiết và áp dụng giống nhau cho tài liệu và câu hỏi. Thư viện chấm BM25 chưa được chọn. Với khoảng 6.000 đoạn, nhóm có thể tự viết công thức BM25 bằng Python chuẩn hoặc chọn một gói và giải thích theo CONVENTIONS. Sửa ở DATABASE.md mục 2 và PLAN.md nhóm P2-C.
- [ ] **17. Nạp tài liệu và hỏi đáp tranh CPU.** Luồng nạp chạy bge-m3 trong cùng tiến trình với hỏi đáp. Một tài liệu vài trăm trang có thể giữ CPU nhiều phút và đẩy câu hỏi đang chờ quá 20 giây. Đề xuất giới hạn số luồng suy luận dành cho luồng nạp, nạp kho ban đầu trước khi mở cho người dùng và đo độ trễ nghiệm thu khi không có tác vụ nạp. Sửa ở ARCHITECTURE.md mục "Tiến trình chạy bản đầu".
- [ ] **18. Sao lưu với ChromaDB nhúng trong backend.** REQUIREMENTS.md dòng 57 yêu cầu dừng ChromaDB an toàn, trong khi ChromaDB Persistent chạy trong tiến trình backend. Đề xuất script sao lưu dừng hẳn backend, sao chép PostgreSQL dump, `uploads/`, vùng tạm và thư mục ChromaDB rồi khởi động lại. Với số người dùng thấp, vài phút gián đoạn ngoài giờ chấp nhận được và script đơn giản hơn nhiều. Sửa ở REQUIREMENTS.md mục 6.
- [ ] **19. Đường dẫn lưu tệp có thể trùng.** API.md dòng 40 lấy ví dụ `/uploads/tailieu.pdf`. Hai phiên bản cùng tên tệp có thể ghi đè nhau. Đề xuất backend lưu theo mẫu `uploads/{doc_id}/{version_id}/{file_hash}.{ext}` và đặt ràng buộc duy nhất cho đường dẫn trong PostgreSQL để endpoint tệp tra ngược nhanh. Sửa ở DATABASE.md mục 3 và ví dụ trong API.md.

### C. API, phiên và giao diện

- [ ] **20. Mount StaticFiles tại `/uploads/` dễ lộ tệp khi cấu hình sai.** SECURITY.md dòng 20 dựa vào một lớp kiểm tra bao phủ toàn bộ mount. Nếu lớp này bỏ sót một đường đi, mọi tệp kể cả tài liệu đã gỡ và tài liệu dành cho cán bộ đều mở được. Đề xuất bỏ mount và viết một route thường `GET /uploads/{path:path}` kiểm tra phiên, quyền và trạng thái rồi trả `FileResponse`. Đường dẫn trong API.md dùng tiếp được. Nếu cần yêu cầu Range, kiểm tra phiên bản Starlette đang dùng có hỗ trợ Range cho `FileResponse`. Sửa ở SECURITY.md dòng 20, ARCHITECTURE.md dòng 15 và PLAN.md nhóm P2-D.
- [ ] **21. Admin không mở được tệp chưa đến ngày hiệu lực.** Endpoint tệp kiểm tra hiệu lực và nhóm đọc cho mọi tài khoản, kể cả Admin. Admin cần mở bản sắp có hiệu lực để đối chiếu bảng học phí trước ngày áp dụng. Đề xuất cho vai trò Admin mở mọi phiên bản đã lưu trong `uploads/` từ giao diện quản trị và ghi nhật ký. Hỏi đáp của Admin vẫn theo nhóm đọc. Sửa ở SECURITY.md dòng 9 và 20.
- [ ] **22. Cách giữ JWT ở frontend và CORS chưa được ghi.** Đăng nhập trả JWT trong body và đặt cookie cho `/uploads/`. Tài liệu chưa ghi frontend giữ JWT ở đâu, còn API.md dòng 40 cho phép frontend gọi backend ở origin khác. Khi khác origin, trình duyệt chỉ lưu cookie nếu request đăng nhập gửi kèm credentials và backend bật CORS có credentials cho đúng origin. Đề xuất bản chạy thật phục vụ bản build React từ cùng origin với backend, khi phát triển dùng proxy của công cụ build frontend. JWT giữ trong bộ nhớ và `sessionStorage`, đăng xuất xóa cả hai, xóa cookie và thu hồi phiên. Sửa ở API.md dòng 9 và 40, SECURITY.md dòng 21.
- [ ] **23. Thiếu `GET /auth/me`.** Sau khi tải lại trang, frontend cần biết vai trò, nhóm đọc, khóa và phiên còn hiệu lực hay không. Đề xuất thêm `GET /auth/me` trả các trường này và trả `401` khi phiên hết hạn. Sửa ở API.md bảng thao tác.
- [ ] **24. Thiếu giới hạn đầu vào và phân trang.** Đề xuất `question` và `supplement` tối đa 1.000 ký tự, `rating` nhận `up` hoặc `down`, lý do tối đa 500 ký tự. `GET /users` có `limit`, `offset` và tìm theo định danh vì danh sách sinh viên có thể lên hàng nghìn. Danh sách 30–50 tài liệu chưa cần phân trang. Sửa ở API.md.
- [ ] **25. Phản hồi không đủ dữ liệu để tra soát.** DATABASE.md dòng 35 và SECURITY.md dòng 37 chỉ lưu định danh nguồn và cấu hình cùng đánh giá. Khi nhận đánh giá xấu, người phụ trách không biết câu hỏi và câu trả lời đã gửi. Đề xuất lưu câu hỏi đã che PII và nội dung câu trả lời cùng `answer_id`, áp dụng thời hạn lưu ở mục 27. Sửa ở DATABASE.md mục 3 và SECURITY.md mục 4.
- [ ] **26. Thiết kế giao diện chưa được tham chiếu.** README.md dẫn tới thiết kế Stitch, còn REQUIREMENTS.md mục 4 và các nhóm P1-C, P2-E, P3-G chưa nhắc tới. Đề xuất ghi liên kết này làm căn cứ giao diện trong REQUIREMENTS.md mục 4 và cột đầu ra của ba nhóm trong PLAN.md.

### D. Bảo mật và vận hành

- [ ] **27. Các giá trị vận hành chưa chốt.** PLAN.md dòng 81–82 và SECURITY.md dòng 11, 17, 38 còn để mở. Bảng dưới là giá trị khởi đầu cho số người dùng thấp. Bộ đếm trong bộ nhớ reset khi khởi động lại, mức này chấp nhận được ở quy mô hiện tại. WORKFLOW.md dòng 15 trừ quota trước khi chạy pipeline, nên cần ghi thêm việc hoàn quota khi trả `503` hoặc `504`.

| Hạng mục | Giá trị đề xuất |
| --- | --- |
| JWT và phiên | 12 giờ |
| Mã đặt mật khẩu | 72 giờ, dùng một lần |
| Câu hỏi chờ làm rõ | 30 phút |
| Đăng nhập | 5 lần sai mỗi 15 phút theo định danh, 20 lần theo IP |
| Chat | 10 câu mỗi phút và 100 câu mỗi ngày cho mỗi tài khoản, hoàn quota khi trả `503` hoặc `504` |
| Upload | 20 MB |
| Tài liệu đã gỡ | 90 ngày |
| Log ứng dụng | 30 ngày |
| Câu hỏi, câu trả lời và phản hồi | 90 ngày |
| Nhật ký quản trị | Suốt thời gian vận hành |

- [ ] **28. Nhập tài khoản theo lô chưa có định dạng.** API.md dòng 12 chưa ghi định dạng tệp nhập và cách trao mã đặt mật khẩu cho nhiều tài khoản. Đề xuất nhận CSV gồm định danh, họ tên, nhóm đọc và khóa, trả CSV chứa mã dùng một lần cho từng tài khoản để Admin phát rồi xóa tệp. Đọc và ghi CSV bằng module `csv` của Python chuẩn. Sửa ở API.md dòng 12 và SECURITY.md dòng 7.
- [ ] **29. Người dùng đồng thời chưa có ca kiểm thử.** ARCHITECTURE.md dòng 20 đã đưa suy luận vào thread pool, còn REQUIREMENTS.md chỉ đo tuần tự. Đề xuất ghi mục tiêu 10 người hỏi cùng lúc và thêm ca kiểm thử gửi đồng thời 10 câu bằng script Python dùng `urllib` và `concurrent.futures`, kiểm tra không có lỗi `5xx` và mọi phản hồi về trong 20 giây. Sửa ở REQUIREMENTS.md mục 5.
- [ ] **30. Cách triển khai HTTPS chưa được ghi.** SECURITY.md dòng 21 và 46 nhắc HTTPS cho cookie và cấu hình TLS. Đề xuất demo trên `localhost` bằng HTTP. Khi mở ra mạng trường, đặt backend sau reverse proxy có HTTPS do trường cấp hoặc nhóm cấu hình, công cụ cụ thể chọn khi biết hạ tầng. Sửa ở REQUIREMENTS.md mục 6.
- [ ] **31. Điều kiện pháp lý.** Đề xuất bản đầu chỉ mở cho nhóm thử nghiệm có tài khoản do Admin cấp. Lấy đồng ý xử lý dữ liệu ở lần đăng nhập đầu và lưu thời điểm đồng ý. Ưu tiên endpoint mô hình đặt trong nước hoặc có cam kết không dùng dữ liệu để huấn luyện. Trước khi mở cho sinh viên rộng rãi, xin phép PTIT và lập hồ sơ đánh giá tác động theo Luật 91/2025/QH15. Sửa ở SECURITY.md mục 3 và REQUIREMENTS.md mục 7.

### E. Tài liệu và quy trình

- [ ] **32. Danh sách phụ thuộc và công cụ kiểm tra.** AGENTS.md yêu cầu build, type checking, lint và test thành công, đồng thời cấm tự cài phụ thuộc. Tài liệu chưa chọn thư viện đọc PDF và DOCX, ORM và migration, JWT, bcrypt, HTTP client gọi mô hình, công cụ build React, JavaScript hay TypeScript, công cụ lint và type checking. Đề xuất P1-A lập một bảng phụ thuộc theo mẫu ở CONVENTIONS.md dòng 21 và được duyệt một lần trước khi chia worktree. Ghi lệnh kiểm tra tương ứng vào CONVENTIONS.md mục "Phụ thuộc và kiểm tra". Sửa ở PLAN.md nhóm P1-A.
- [ ] **33. Tên tệp AGENT.md.** Tiêu đề trong tệp ghi `AGENTS.md`, còn tên tệp là `AGENT.md`. Codex và một số agent khác chỉ tự nạp `AGENTS.md`. Đề xuất đổi tên tệp và sửa liên kết ở SUMMARY.md dòng 7, CONVENTIONS.md dòng 3, WORKFLOW.md dòng 49 và PLAN.md dòng 93.
- [ ] **34. Chỉ tiêu trích dẫn.** PLAN.md dòng 80 đã giải thích hai mốc. Đề xuất ghi trong REQUIREMENTS.md dòng 44 rằng mọi khẳng định chính trong câu trả lời đã gửi phải có trích dẫn vì Validator chặn bản thiếu, còn độ đúng của trích dẫn đo thủ công với mốc ≥ 95%.
- [ ] **35. Gán nhãn tập đánh giá theo `chunk_id` dễ mất giá trị.** `chunk_id` đổi mỗi lần chỉnh kích thước chunk trên tập phát triển. Đề xuất gán nhãn theo `doc_id`, phiên bản và đoạn văn bản trích nguyên văn, khi chấm thì tìm chunk chứa đoạn đó. Bắt đầu soạn ngay khi có danh mục nguồn, khoảng 25 câu mỗi người, đóng băng tập kiểm thử trước 12/12. Sửa ở REQUIREMENTS.md mục 5 và PLAN.md nhóm P4-A.

### F. Tiến độ

- [ ] **36. Lịch và phân công.** Phase 1 vẫn mang mốc 10–16/12 dù được đưa lên đầu, mốc Phase 2 đã qua và repo vẫn trống. Đề xuất dùng lịch 13 ngày ở bản 15:17 và giao bốn luồng cố định. P2-A cả nhóm cùng làm trong 03–04/12. P4-B, P4-C và P4-D làm chung từ 13/12. Ghi ngày mới cho từng phase trong PLAN.md.
  - Người 1 làm backend nền, xác thực và quản trị tài liệu gồm P1-A, P1-B, P2-D và phần API của P3-F.
  - Người 2 làm nạp và truy xuất gồm P2-B, P2-C và P3-A.
  - Người 3 làm điều phối mô hình gồm P3-B, P3-C, P3-D, P3-E và phần Decision Gate của P3-F.
  - Người 4 làm giao diện và đánh giá gồm P1-C, P2-E, P3-G và P4-A.

### Phân loại các đề xuất

- Cần duyệt vì đổi hợp đồng API, schema hoặc quy tắc quyền theo AGENTS.md gồm 5, 14, 19, 21, 23, 24, 25, 28 và 31.
- Cần nhóm chốt giá trị hoặc lựa chọn gồm 1, 2, 11, 12, 13, 15, 22, 27, 32, 34 và 36.
- Các mục còn lại có thể sửa thẳng vào tài liệu gồm 3, 4, 6, 7, 8, 9, 10, 16, 17, 18, 20, 26, 29, 30, 33 và 35.
