### **1. Mục tiêu (Objectives)**

### **1.1. Mục tiêu tổng quát**

Xây dựng hệ thống trợ lý tự động trả lời câu hỏi dựa trên tài liệu nội bộ của trường học bằng cách ứng dụng kiến trúc **RAG (Retrieval-Augmented Generation)** nâng cao, kết hợp các công nghệ **LangChain, ChromaDB, hệ thống Multi-LLM API** cùng cơ chế **Planning & Verification (Lập kế hoạch & Kiểm chứng)** .

Hệ thống cho phép người dùng đặt câu hỏi bằng ngôn ngữ tự nhiên và nhận được câu trả lời dựa trên nội dung được truy xuất từ các tài liệu chính thức của nhà trường. Thay vì phải tìm kiếm thủ công trong nhiều văn bản khác nhau, người dùng có thể nhanh chóng tiếp cận thông tin liên quan một cách thuận tiện, chính xác và tiết kiệm thời gian.

Thông qua dự án, nhóm hướng đến việc xây dựng một giải pháp ứng dụng trí tuệ nhân tạo vào lĩnh vực giáo dục, hỗ trợ sinh viên, giảng viên và cán bộ nhà trường trong việc tra cứu thông tin. Đặc biệt, việc tích hợp **Multi-LLM API** kết hợp các bước **Lập kế hoạch (Planning)** để phân tách truy vấn phức tạp và **Kiểm chứng (Verification)** câu trả lời trước khi trả về giúp tối ưu hóa hiệu năng, tận dụng ưu thế của nhiều mô hình khác nhau và kiểm soát chặt chẽ độ tin cậy của thông tin.

### **1.2. Mục tiêu cụ thể**

Dự án hướng đến các mục tiêu cụ thể sau:

- **Xây dựng hệ thống quản lý tài liệu:** Cho phép tiếp nhận và xử lý các tài liệu nội bộ của trường học dưới các định dạng phổ biến như PDF, DOCX và TXT.

- **Triển khai quy trình RAG:** Sử dụng LangChain để xây dựng quy trình nạp tài liệu, chia nhỏ văn bản (Text Splitting), chuyển đổi nội dung thành vector Embedding và truy xuất thông tin liên quan khi người dùng đặt câu hỏi.

- **Lưu trữ và tìm kiếm dữ liệu.** Tệp đã duyệt nằm trong `uploads/`. PostgreSQL lưu đường dẫn, tài khoản, phiên bản và nội dung đoạn. ChromaDB lưu vector, `chunk_id` và mã `version_id` phục vụ lọc theo phiên bản.

- **Tích hợp Multi-LLM API & Module Planner (Lập kế hoạch):** Kết nối hệ thống **Multi-LLM API** linh hoạt và tích hợp **Planner** để phân tích câu hỏi phức tạp của người dùng, tự động chia nhỏ thành các bước truy xuất và lập chiến lược xử lý logic tối ưu.

- **Thiết lập cơ chế Decision Gate (Cổng quyết định):** Xây dựng các điểm rẽ nhánh thông minh trong luồng xử lý (ví dụ: quyết định khi nào cần truy xuất lại tài liệu, khi nào cần chuyển tác vụ cho mô hình chuyên sâu, hoặc khi nào dữ liệu đã đủ điều kiện để tổng hợp).

- **Kiểm chứng đầu ra với Validator & Output Verification:** Áp dụng **Validator** để đối chiếu từng khẳng định chính với đoạn nguồn đọc từ PostgreSQL sau bước truy xuất, kiểm tra tính logic và trích dẫn trước khi trả kết quả cho người dùng.

- **Phát triển giao diện hỏi đáp:** Xây dựng giao diện cho phép người dùng nhập câu hỏi, theo dõi quá trình xử lý, nhận câu trả lời và xem nguồn tài liệu tham khảo liên quan.

- **Đánh giá chất lượng hệ thống:** Sử dụng Ragas Framework để đánh giá hiệu quả toàn diện của hệ thống thông qua các chỉ số như Faithfulness, Answer Relevancy, Context Precision và Context Recall.

### **1.3. Phạm vi dự án (làm gì, không làm gì)**

#### **a. Phạm vi thực hiện (In Scope)**

Dự án tập trung phát triển các chức năng chính sau:

| **STT** | **Chức năng**                  | **Mô tả**                                                                                                                   |
| ------- | ------------------------------ | --------------------------------------------------------------------------------------------------------------------------- |
| 1       | Quản lý tài liệu               | Tải lên, tiếp nhận và xử lý tài liệu nội bộ dạng PDF, DOCX,<br>TXT.                                                         |
| 2       | Tiền xử lý dữ liệu             | Trích xuất văn bản, làm sạch dữ liệu và chia nhỏ tài liệu thành<br>các đoạn (Chunks).                                       |
| 3       | Vector Embedding               | <sup>Chuyển đổi các đoạn văn bản thành vector để phục vụ tìm</sup><br>kiếm ngữ nghĩa.                                       |
| 4 | Lưu trữ dữ liệu | ChromaDB lưu vector, `chunk_id` và `version_id`. `uploads/` lưu tệp đã duyệt. PostgreSQL lưu tài khoản, đường dẫn tệp, dữ liệu phiên bản, nội dung đoạn và siêu dữ liệu. |
| 5       | Truy xuất thông tin            | <sup>Tìm kiếm các đoạn tài liệu có nội dung liên quan đến câu hỏi</sup><br>của người dùng.                                  |
| 6 | Tạo câu trả lời (Generator) | Gọi API mô hình riêng do người dùng cung cấp để tổng hợp nguồn và sinh trích dẫn nội dòng. |
| 7       | Giao diện hỏi đáp              | Cho phép người dùng đặt câu hỏi và nhận phản hồi từ hệ<br>thống.                                                            |
| 8       | Trích dẫn nguồn                | Hiển thị tài liệu hoặc đoạn nội dung được sử dụng để tạo câu<br>trả lời.                                                    |

| 9   | Đánh giá RAG                       | Sử dụng Ragas để đánh giá chất lượng truy xuất và sinh câu trả<br>lời.                                           |
| --- | ---------------------------------- | ---------------------------------------------------------------------------------------------------------------- |
| 10 | Phân loại và lập kế hoạch | Dùng quy tắc để phân loại câu hỏi. Planner chia câu phức tạp thành tối đa 4 truy vấn con và Plan Validator kiểm tra kế hoạch. |
| 11  | Cổng quyết định                    | Điều hướng luồng xử lý: bỏ qua Planner, truy xuất lại, từ chối<br>an toàn                                        |
| 12  | Tìm kiếm kết hợp<br>+ Xếp hạng lại | Dense (ChromaDB) + BM25 + RRF, sau đó Cross-Encoder                                                              |
| 13  | Trình xác thực                     | Kiểm tra từng khẳng định có được ngữ cảnh hỗ trợ hay không                                                       |
| 14  | Định tuyến đa<br>LLM               | Cấu hình mô hình riêng cho Planner / Generator / Validator, có<br>fallback khi lỗi                               |
| 15  | Phân quyền và bảo mật | Admin cấp tài khoản, quản lý nhóm đọc theo tài liệu, thu hồi phiên và theo dõi nhật ký quản trị. Kiểm soát dữ liệu cá nhân trong câu hỏi và tài liệu nguồn. |

#### **b. Những nội dung không thực hiện (Out of Scope)**

Để đảm bảo phạm vi phù hợp với thời gian và nguồn lực của đồ án, dự án không tập trung vào các nội dung sau:

- Huấn luyện mô hình ngôn ngữ lớn từ đầu hoặc fine-tuning trên bộ dữ liệu riêng.

- Tra cứu lịch học, lịch thi theo cá nhân. Phạm vi lịch chỉ gồm thông báo chung.

- Không tích hợp trực tiếp với hệ thống quản lý đào tạo (LMS), hệ thống quản lý sinh viên hoặc cơ sở dữ liệu nghiệp vụ của trường.

- Không hỗ trợ xử lý hình ảnh, video, âm thanh hoặc các tài liệu viết tay phức tạp.

- Không triển khai chức năng nhận diện giọng nói hoặc trả lời câu hỏi bằng giọng nói.

- Không đảm bảo trả lời các câu hỏi nằm ngoài phạm vi tài liệu nội bộ đã được cung cấp.

- Không thay thế vai trò tư vấn, giải quyết thủ tục hoặc đưa ra quyết định chính thức của cán bộ nhà trường.

### **2. Tóm tắt (Abstract)**

Tóm tắt bài toán hệ thống :

- **Giải quyết bài toán phân tán dữ liệu:** Tập hợp và xử lý thông tin rải rác từ nhiều tài liệu nội bộ (quy chế đào tạo, học phí, lịch học, thủ tục hành chính).

- **Tự động hóa tra cứu bằng ngôn ngữ tự nhiên:** Cho phép sinh viên và cán bộ nhà trường đặt câu hỏi trực tiếp thay vì phải tìm kiếm thủ công trong hàng loạt văn bản.

- **Đảm bảo tính chính xác và minh bạch:** Trả lời bám sát ngữ cảnh tài liệu gốc kết hợp trích dẫn nguồn tham khảo rõ ràng, hạn chế tối đa tình trạng AI tự suy diễn sai lệch.

- **Nâng cao hiệu suất và chất lượng tiếp cận thông tin:** Rút ngắn thời gian tìm kiếm, chuẩn hóa chất lượng phản hồi (được kiểm chứng qua bộ chỉ số Ragas) và tối ưu trải nghiệm hỗ trợ trong môi trường giáo dục.

### **3. Phương pháp (Methodology)**

### **<mark>3.1. Kiến trúc tổng thể hệ thống RAG</mark>**

Hệ thống được thiết kế theo kiến trúc **Retrieval-Augmented Generation (RAG) có kiểm soát (Agentic/Self-Corrective RAG)** , tách biệt thành hai luồng xử lý độc lập là **Luồng nạp dữ liệu ngoại tuyến (Offline Data Ingestion Pipeline)** và **Luồng suy luận và truy vấn trực tuyến (Online Reasoning & Retrieval Pipeline)** :

- **Luồng nạp dữ liệu (Ingestion Pipeline).** API kiểm tra yêu cầu nạp, lưu tác vụ và trả HTTP `202` kèm `job_id`. Admin theo dõi các trạng thái `processing`, `ready` và `failed`. Tiến trình nạp chỉ đưa tệp đã rà soát dữ liệu cá nhân vào kho. Lưu tệp đã duyệt trong `uploads/` và lưu đường dẫn, nội dung đoạn và metadata trong PostgreSQL. Kiểm tra ChromaDB và BM25 trước khi công bố phiên bản. Tài liệu đã nạp xong có thể chờ đến ngày hiệu lực mới xuất hiện. [Luồng nạp](WORKFLOW.md#1-luồng-nạp-tài-liệu)

- **Luồng suy luận, truy vấn và kiểm soát chất lượng (Reasoning, Retrieval & Guardrail Pipeline):** Thay vì đưa trực tiếp kết quả truy xuất vào mô hình sinh ngôn ngữ, luồng trực tuyến được tổ chức thành quy trình khép kín gồm 4 giai đoạn:
  1.  Lập kế hoạch và kiểm chứng kế hoạch: Planner chỉ xử lý câu hỏi nhiều ý, so sánh hoặc cần kết hợp điều kiện/thời hạn. Planner tạo tối đa 4 truy vấn con theo JSON. Plan Validator kiểm tra JSON hợp lệ, tính liên quan với câu hỏi gốc, loại truy vấn trùng và phạm vi tài liệu. Nếu không đạt, thử lại một lần; nếu vẫn lỗi, dùng câu hỏi gốc để truy xuất

  2. **Truy xuất ngữ nghĩa (Semantic Retrieval).** PostgreSQL chọn các phiên bản đủ quyền đọc, hiệu lực và phạm vi. Lọc ChromaDB và BM25 theo mã `version_id`, rồi dùng `chunk_id` để hợp nhất và đọc nội dung nguồn.

  3. **Tổng hợp và sinh câu trả lời (Generation).** Gửi câu hỏi và đoạn nguồn đến endpoint riêng của Generator để tạo câu trả lời kèm trích dẫn.

  4. **Kiểm chứng đầu ra.** Gọi endpoint riêng của Validator để kiểm tra độ bám sát nguồn và trích dẫn. Nếu bản nháp thiếu căn cứ, pipeline có thể truy xuất thêm hoặc từ chối theo quy tắc.

Xem sơ đồ kiến trúc trong [đề cương nguồn](AI%20Course.pdf). Phương án lưu trữ cập nhật được trình bày ở mục 3.3 và [thiết kế dữ liệu](DATABASE.md).

### **3.1.1. Trạng thái luồng trực tuyến**

| **Trạng thái** | **Điều kiện chuyển**                                                        | **Chuyển tới**                                                                  |
| -------------- | --------------------------------------------------------------------------- | ------------------------------------------------------------------------------- |
| Phân loại      | Một ý, tra cứu trực tiếp, mã/số hiệu cụ thể                                 | Truy xuất (bỏ qua<br>Planner)                                                   |
| Phân loại      | Nhiều ý, so sánh hoặc kết hợp điều<br>kiện/thời hạn                         | Lập kế hoạch                                                                    |
| Phân loại      | Câu hỏi mơ hồ, thiếu đối tượng/thời điểm<br>hoặc có nhiều cách hiểu hợp lý. | Làm rõ câu hỏi; yêu<br>cầu người dùng bổ<br>sung thông tin, không<br>tựsuyđoán. |
| Phân loại      | Câu hỏi ngoài phạm vi tài liệu nội bộ hoặc<br>yêu cầu hệthốngkhônghỗ trợ.   | Từ chối an toàn và<br>nêu rõphạm vi hỗ trợ.                                     |
| Lập kế hoạch   | JSON hợp lệ; 1–4 truy vấn con liên quan,<br>khôngtrùng                      | Kiểm chứng kế hoạch                                                             |
| Kiểm chứng kế  | Đạt cấu trúc, liên quan và giới hạn phạm vi                                 | Truy xuất theo kế                                                               |

| hoạch                      |                                                            | hoạch                                                    |
| -------------------------- | ---------------------------------------------------------- | -------------------------------------------------------- |
| Kiểm chứng kế<br>hoạch<br> | Không đạt sau 1 lần thử lại<br>                            | Truy xuất bằng câu<br>hỏigốc<br>                         |
| Truyxuất<br>               | Điểm cao nhất ≥ τ₁ và đủ bằngchứng<br>                     | Kiểm tra độbaophủ<br>                                    |
| Truy xuất                  | Điểm < τ₁ hoặc thiếu ý và còn lượt bổ sung                 | Tăng top-k trong tập phiên bản đủ điều kiện |
| Truy xuất<br>              | Vẫn dưới τ₁ hoặc thiếu căn cứ sau lượt bổ<br>sung<br>      | Từ chối an toàn                                          |
| Kiểm tra độ bao<br>phủ<br> | Đủ căn cứ, không có mâu thuẫn chưa phân<br>giải<br>        | Sinh câu trả lời<br>                                     |
| Kiểm tra độ bao<br>phủ     | Thiếu căn cứ, chưa dùng lượt bổ sung                       | Truy xuất lại 1 lần                                      |
| Kiểm tra độ bao<br>phủ     | Còn thiếu hoặc tài liệu mâu thuẫn<br>                      | Từ chối an toàn, nêu<br>giới hạn<br>                     |
| Sinh câu trả lời           | Có câu trả lời kèm trích dẫn<br>                           | Kiểm chứngđầu ra<br>                                     |
| Sinh câu trả lời<br>       | Ngữ cảnh khôngcó thôngtin cần thiết<br>                    | Từ chối an toàn<br>                                      |
| Kiểm chứng đầu ra          | Khẳng định chính được hỗ trợ, trích dẫn<br>hợplệ,điểm ≥ τ₂ | Phản hồi                                                 |
| Kiểm chứng đầu ra          | Đủ bằng chứng nhưng lỗi có thể sửa; chưa<br>sinh lại       | Sinh lại một lần với<br>cùngngữ cảnh                     |
| Kiểm chứng đầu ra          | Thiếu căn cứ; chưa dùng lượt truy xuất bổ<br>sung          | Truy xuất bổ sung<br>một lần                             |
| Kiểm chứngđầu ra           | Vẫn khôngđạt sau lượt bổ sung/sửa                          | Từ chối an toàn                                          |

Pipeline cho phép tối đa một lượt truy xuất bổ sung và một lượt sinh lại khi đủ bằng chứng. Ngân sách mỗi request là 20 giây. Chọn ngưỡng τ₁ và τ₂ trên tập phát triển rồi cố định khi kiểm thử.

Phân loại bằng quy tắc cục bộ. Khi thiếu khóa áp dụng, dùng thông tin hồ sơ sinh viên hoặc trả `clarification_id` để người dùng bổ sung. Lượt tiếp theo kết hợp câu đã lưu và phần bổ sung trước khi phân loại. Giao diện hiển thị đang xử lý rồi nhận một phản hồi cuối. HTTP `200` gồm `answered`, `clarification_required` hoặc `refused`. HTTP `429` hiển thị giới hạn tần suất hoặc quota, `503` hiển thị lỗi dịch vụ và `504` hiển thị quá hạn. [Hợp đồng API](API.md)

### **Bảng xử lý lỗi:**

| **Lỗi**                     | **Cách xử lý**                                                                  |
| --------------------------- | ------------------------------------------------------------------------------- |
| Timeout hoặc HTTP 5xx       | Thử lại 1 lần với backoff tăng dần; sau đó chuyển<br>mô hình dự phòng.          |
| HTTP 429 từ API mô hình | Dùng endpoint dự phòng đã cấu hình nếu có. Planner có thể tiếp tục với câu gốc. Generator hoặc Validator hết phương án trả lỗi dịch vụ. |
| Tất cả mô hình dự phòng lỗi | Không sinh câu trả lời; báo dịch vụ tạm thời không<br>khả dụng, ghi logđã mask. |
| Planner trả JSON lỗi        | Sửa prompt và thử lại 1 lần; nếu vẫn lỗi, truy xuất<br>câu hỏigốc.              |
| Không tìm thấy tài liệu     | Mở rộng truy xuất tối đa 1 lần; nếu vẫn thiếu bằng                              |

|                            | chứng, từ chối an toàn.                                                                              |
| -------------------------- | ---------------------------------------------------------------------------------------------------- |
| Tài liệu mâu thuẫn         | Không tự chọn nguồn nếu metadata hiệu lực không<br>phângiải được; nêu mâu thuẫn và từ chối kết luận. |
| Trích dẫn không hợp lệ     | Validator chặn; cho Generator sửa 1 lần với cùng<br>ngữ cảnh. Nếu còn lỗi, từ chối.                  |
| PostgreSQL, ChromaDB hoặc embedding lỗi | Dừng sinh câu trả lời, báo lỗi dịch vụ và ghi nhật ký đã lọc dữ liệu nhạy cảm. |
| Validator không khả dụng   | Thử mô hình dự phòng một lần trong thời gian còn lại. Nếu vẫn lỗi, báo lỗi dịch vụ và giữ bản nháp trong backend. |
| Request quá 20 giây        | Dừng pipeline, trả `504` và ghi nhật ký. |

### **3.2. Tiền xử lý dữ liệu và chia đoạn (chunking)**

Để đảm bảo dữ liệu đầu vào sạch sẽ và tối ưu cho quá trình tìm kiếm ngữ nghĩa, các tài liệu thô trải qua các bước tiền xử lý sau:

- **Trích xuất văn bản:** Sử dụng các thư viện chuyên dụng (PyPDFLoader cho định dạng PDF, Docx2txtLoader cho Word, và TextLoader cho văn bản thuần) để đọc nội dung, đồng thời trích xuất các thông tin siêu dữ liệu (metadata) gồm tên tệp gốc, số trang và **tiêu đề chương/mục** . Việc gắn kèm tiêu đề mục giúp bước _Lập kế hoạch truy vấn_ lọc dữ liệu theo ngữ cảnh chính xác hơn và cung cấp căn cứ minh bạch cho lớp _Kiểm duyệt đầu ra_ .

- **Làm sạch dữ liệu (Text Cleaning):** Loại bỏ các ký tự đặc biệt lỗi mã hóa, khoảng trắng dư thừa, các dòng ngắt trang vô nghĩa và chuẩn hóa bảng mã Unicode tiếng Việt nhằm đảm bảo tính toàn vẹn ngôn ngữ của văn bản.

- **Chiến lược chia đoạn (Chunking Strategy):** Áp dụng phương pháp phân tách đệ quy theo ký tự (RecursiveCharacterTextSplitter). Phương pháp này ưu tiên cắt văn bản theo cấu trúc tự nhiên như đoạn văn (\n\n), dòng mới (\n), dấu chấm câu trước khi cắt theo ký tự đơn lẻ. Nhóm thiết lập lập kích thước mỗi đoạn (chunk_size) khoảng **500 – 800 ký tự** kết hợp độ chồng lắp (chunk_overlap) khoảng **100 – 150 ký tự** để bảo toàn mạch ngữ cảnh giữa các đoạn liền kề, tránh làm đứt gãy ý nghĩa của các điều khoản quy chế.

- **Bảng học phí.** Tách riêng bảng và chia theo dòng nguyên vẹn. Lặp tiêu đề cột, đơn vị tiền và chú thích áp dụng trong mỗi đoạn. Đối chiếu giá trị và vị trí với tệp gốc trước khi công bố. [Quy tắc chia đoạn](DATABASE.md#2-tiền-xử-lý-và-chia-đoạn)

### **3.3. Embedding và cơ sở dữ liệu vector**

Để máy tính có thể hiểu và so sánh sự tương đồng về mặt ý nghĩa thay vì chỉ khớp từ khóa thông thường, các đoạn văn bản được biểu diễn trong không gian vector đa chiều:

- **<mark>Mô hình nhúng (Embedding Model):</mark>** <mark>Sử dụng mô hình nhúng đa ngôn ngữ hỗ trợ tốt tiếng Việt từ hệ sinh thái HuggingFace (như BAAI/bge-m3 hoặc sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2</mark> ). Mô hình ánh xạ từng đoạn văn bản (chunk) thành một vector số thực có số chiều cố định mang đặc trưng ngữ nghĩa của đoạn văn đó.

- **Cơ sở dữ liệu vector (ChromaDB).** Lưu vector và `chunk_id`, kèm `version_id` trong metadata để lọc khi truy xuất.

- **Cơ sở dữ liệu nghiệp vụ (PostgreSQL):** Lưu thông tin tài khoản và vai trò, mật khẩu đã băm bằng bcrypt, đường dẫn tương đối tính từ `uploads/`, phiên bản, nội dung từng đoạn và siêu dữ liệu trích dẫn như tên văn bản, số trang hoặc chương mục. Bản ghi trong PostgreSQL xác định quyền truy xuất, trạng thái công bố và hiệu lực của tài liệu.

### **3.4. Truy xuất (hybrid search, re-ranking)**

Nhằm khắc phục hạn chế của việc tìm kiếm thuần ngữ nghĩa (đôi khi bỏ sót các mã môn học, số hiệu văn bản hoặc thuật ngữ viết tắt đặc thù của trường), hệ thống tiếp nhận **tập các truy vấn con (sub-queries) đã được kiểm chứng từ bước Lập kế hoạch** và thực hiện quy trình truy xuất nâng cao qua hai bước:

- **Tìm kiếm kết hợp (Hybrid Search).** Lấy tập `version_id` đủ điều kiện từ PostgreSQL cho cả hai nhánh truy xuất. Bản đầu tìm trên toàn bộ tập phiên bản đủ điều kiện.
  - **Tìm kiếm dày đặc (Dense Retrieval):** Sử dụng ChromaDB để tìm kiếm các đoạn văn bản có ý nghĩa tương đồng với truy vấn con dựa trên khoảng cách vector.

  - **Tìm theo từ khóa (BM25).** Dựng chỉ mục trong bộ nhớ từ nội dung đoạn trong PostgreSQL khi khởi động và khi công bố thêm chunk. Tách từ và dấu câu nhưng giữ nguyên số hiệu như `123/QĐ-HV` thành một token. Hợp nhất bằng RRF theo `chunk_id` và đọc nguồn từ PostgreSQL.

- **Xếp hạng lại ngữ cảnh (Re-ranking):** Từ tập ứng viên khoảng **top-10 đến top-15** đoạn văn bản thu được từ bước Hybrid Search, hệ thống sử dụng một mô hình **Cross-Encoder Re-ranker** (như BAAI/bge-reranker-v2-m3) để đánh giá lại mức độ liên quan trực tiếp giữa cặp _(Câu hỏi gốc / Truy vấn con, Đoạn văn bản)_ . Chỉ giữ lại **top-3 đến top-5** đoạn có điểm số cao nhất đưa vào mô hình ngôn ngữ lớn, giúp giảm nhiễu ngữ cảnh và cung cấp nguồn đối chiếu chính xác

### **3.5. Sinh câu trả lời và trích dẫn nguồn**

Thay vì chỉ phụ thuộc vào ràng buộc câu lệnh (Prompt) và hiển thị danh sách tài liệu một cách rời rạc ở cuối câu trả lời, quy trình tạo phản hồi được thiết kế thành ba bước chặt chẽ nhằm đảm bảo tính chính xác tuyệt đối:

**Sinh câu trả lời có cấu trúc trích dẫn nội dòng (Inline Citation Generation):** Mô hình đóng vai trò **Generator** (như Llama 3) tiếp nhận câu hỏi và các đoạn ngữ cảnh đã qua xếp hạng lại để tổng hợp câu trả lời. Trong quá trình sinh văn bản, mô hình được yêu cầu gắn thẻ định danh nguồn (ví dụ: [1], [2]) ngay sau **từng khẳng định hoặc số liệu quan trọng** , thay vì chỉ liệt kê chung tên tài liệu ở cuối đoạn. Nếu ngữ cảnh không đủ thông tin, mô hình sẽ kích hoạt phản hồi từ chối chuẩn ( _"Hiện tại hệ thống chưa có dữ liệu chính thức về nội dung này trong tài liệu nội bộ"_ ).

- **Tầng kiểm chứng độc lập (Independent Verification & Output Guardrail):** Vì việc hướng dẫn trong System Prompt không bảo đảm mô hình luôn tuân thủ 100%, câu trả lời nháp trước khi xuất ra sẽ được chuyển qua một mô hình/bộ đánh giá độc lập đóng vai trò **Validator** (sử dụng kỹ thuật _LLMas-a-Judge_ hoặc mô hình _NLI - Natural Language Inference_ ). Lớp này thực hiện hai nhiệm vụ:
  1.  **Kiểm tra tính bám sát ngữ cảnh (Groundedness Check):** Phân tách câu trả lời thành các mệnh đề/khẳng định độc lập và đối chiếu chéo từng khẳng định với đoạn văn bản gốc tương ứng để xác minh mối liên hệ hỗ trợ (entailment), loại bỏ hoàn toàn các thông tin suy diễn ngoài tài liệu.

  2.  **Quy tắc cổng kiểm duyệt (Gating Rule):** Thiết lập ngưỡng điểm tin cậy (ví dụ: toàn bộ các khẳng định chính phải được tài liệu gốc chứng minh). Chỉ những câu trả lời đạt điều kiện mới được phép hiển thị cho người dùng; nếu phát hiện sai lệch hoặc ảo giác (hallucination), hệ thống sẽ chặn câu trả lời, tự động kích hoạt lại luồng truy xuất bổ sung hoặc trả về thông báo từ chối an toàn.

- **Trích dẫn nguồn minh bạch theo từng luận điểm (Claim-level Source Attribution):** Sau khi vượt qua tầng kiểm chứng, hệ thống ánh xạ các thẻ định danh ([1], [2]) sang siêu dữ liệu chi tiết (tên văn bản, chương/mục, số trang, đoạn trích dẫn gốc). Điều này giúp người dùng biết chính xác từng thông tin cụ thể trong câu trả lời được chứng minh bởi đoạn văn bản nào để thuận tiện đối chiếu.

Giao diện ghép origin backend với `file_url` dạng `/uploads/…` để mở trực tiếp PDF hoặc TXT đã duyệt. Lớp kiểm tra quyền xác thực mỗi lượt mở trước khi chuyển cho Static File Server của FastAPI. Người dùng có thể đánh giá từng câu đã nhận. Giao diện hiển thị lời nhắc thông tin chỉ mang tính tham khảo. [Yêu cầu giao diện](REQUIREMENTS.md#4-giao-diện), [quyền mở tệp](SECURITY.md#2-tệp-tải-lên)

### **3.6. Công nghệ sử dụng**

Hệ thống được phát triển theo kiến trúc phân tách Client – Server hiện đại, kết hợp kiến trúc điều phối đa mô hình (Multi-LLM Orchestration) nhằm tối ưu hóa đồng thời độ chính xác, chi phí và tốc độ phản hồi:

- **Giao diện người dùng (Frontend):**
  - **ReactJS:** Xây dựng giao diện web trực quan, linh hoạt, hỗ trợ người dùng tương tác hỏi – đáp dạng chat theo thời gian thực, quản lý tải lên tài liệu và xem trực tiếp các đoạn trích dẫn tham chiếu gắn theo từng luận điểm trong câu trả lời.

- **Hệ thống máy chủ & Điều phối (Backend & Orchestration):**
  - **Python (3.10+):** Ngôn ngữ lập trình chính cho toàn bộ pipeline dữ liệu và các tác vụ AI.

  - **FastAPI và Uvicorn.** Một worker phục vụ API và tệp đã duyệt. Dùng thread pool có giới hạn cho suy luận cục bộ và tác vụ đồng bộ tốn thời gian. Một luồng nạp nhận tác vụ bền vững từ PostgreSQL và đưa tác vụ dở về hàng chờ khi backend khởi động lại.

  - **LangChain và API mô hình riêng.** LangChain hỗ trợ nạp tài liệu. Backend dùng Base URL `http://monback-server:13765/v1`, gọi `/chat/completions` cho Planner, Generator và Validator, và dùng `/models` để lấy danh sách mô hình. Endpoint dự phòng lấy từ cấu hình do người dùng chỉ định. [Địa chỉ API mô hình](API.md#api-mô-hình-do-người-dùng-cung-cấp)

      - **Planner.** Phân rã truy vấn đã được bộ quy tắc nhận diện là phức tạp.

      - **Generator.** Tổng hợp nguồn thành câu trả lời có trích dẫn nội dòng. Thử chất lượng tiếng Việt của Llama 3 trên tập phát triển nếu endpoint hỗ trợ, đối chiếu số liệu và định dạng trích dẫn trước khi chốt mô hình.

      - **Validator (Bộ kiểm chứng độc lập):** Cấu hình một mô hình đánh giá độc lập (hoặc mô hình NLI chuyên biệt) để rà soát tính bám sát ngữ cảnh (groundedness) và chặn các câu trả lời có dấu hiệu ảo giác trước khi xuất ra.

- **Mô hình Embedding, Cơ sở dữ liệu & Truy xuất:**
  - **Mô hình Embedding (BAAI/bge-m3):** Mô hình nhúng đa ngôn ngữ hỗ trợ tiếng Việt vượt trội, ánh xạ văn bản thành vector ngữ nghĩa phục vụ tìm kiếm.

  - **Cơ sở dữ liệu vector (ChromaDB).** Lưu vector nhúng và `chunk_id` để tìm kiếm cosine, kèm `version_id` để lọc.

  - **Cơ sở dữ liệu nghiệp vụ (PostgreSQL):** Lưu tài khoản, vai trò, mật khẩu đã băm và dữ liệu quản lý tài liệu. Cung cấp nội dung đoạn và siêu dữ liệu cho lọc kết quả, BM25 và trích dẫn.

  - **Công cụ tìm kiếm kết hợp & Re-ranking:** Sử dụng thuật toán **BM25** (cho tìm kiếm từ khóa chính xác) và mô hình **bge-reranker-v2-m3 (Cross-Encoder)** để tinh chỉnh thứ hạng các đoạn ngữ cảnh phù hợp nhất.

- **Ragas.** Đo chất lượng truy xuất và câu trả lời trên tập đánh giá.

- **Docker.** Tùy chọn đóng gói và kiểm tra việc lưu trữ khi tạo lại container. Script sao lưu tạo một bộ nhất quán gồm PostgreSQL, tệp nguồn, vùng tạm còn cần và dữ liệu ChromaDB. BM25 và ChromaDB có thể dựng lại từ chunk trong PostgreSQL với cấu hình tương ứng. [Lưu trữ và sao lưu](REQUIREMENTS.md#6-lưu-trữ-khi-chạy-local-và-docker)

### **3.7. Phương pháp đánh giá (chỉ số, bộ câu hỏi)**

Chất lượng và hiệu quả vận hành của hệ thống RAG được đo lường toàn diện thông qua sự kết hợp giữa các chỉ số chất lượng câu trả lời (Ragas Framework), các chỉ số hiệu năng – chi phí hệ thống (System Metrics) và tập kiểm thử câu hỏi thực tế xây dựng từ tài liệu nội bộ:

### **3.7.1. Bộ chỉ số đánh giá chất lượng (Ragas Metrics)**

**Faithfulness (độ bám sát nguồn, mục tiêu ≥ 0,85).** Chấm câu trả lời đã qua Validator trên các mẫu có nhãn cần trả lời. Báo số mẫu được chấm, tổng số mẫu có nhãn cần trả lời, độ bao phủ trả lời và tỷ lệ từ chối nhầm cùng với điểm Faithfulness. Độ bao phủ là số mẫu nhận `answered` chia cho tổng số mẫu cần trả lời. Tỷ lệ từ chối nhầm dùng số mẫu nhận `refused` trên cùng mẫu số. Báo riêng lượt làm rõ và lỗi kỹ thuật. Nếu không có mẫu đủ điều kiện chấm, ghi chưa đo được. [Cách nghiệm thu](REQUIREMENTS.md#5-nghiệm-thu-chất-lượng)

**Answer Relevancy (Độ liên quan - Mục tiêu: ≥ 0.80):** Đánh giá mức độ câu trả lời đi đúng trọng tâm câu hỏi của người dùng, không lan man hoặc trả lời chệch hướng.

**Context Precision (Độ chính xác ngữ cảnh - Mục tiêu: ≥ 0.75):** Đánh giá các đoạn tài liệu thực sự liên quan có được hệ thống truy xuất và xếp hạng ở các vị trí ưu tiên hàng đầu hay không.

**Context Recall (Độ bao phủ ngữ cảnh - Mục tiêu: ≥ 0.75):** Đo lường mức độ hệ thống truy xuất đầy đủ các thông tin cần thiết từ tài liệu để trả lời trọn vẹn câu hỏi so với đáp án chuẩn.

### **3.7.2. Xây dựng bộ dữ liệu kiểm thử (Evaluation Dataset)**

Nhóm biên soạn bộ kiểm thử độc lập gồm 80 – 100 cặp Câu hỏi – Đáp án chuẩn (Ground Truth Q&A) kèm theo đoạn ngữ cảnh tham chiếu và tên tài liệu gốc. Bộ câu hỏi được phân bổ theo 4 nhóm tình huống thực tế:

1. Câu hỏi tra cứu trực tiếp (Factoid - ~40%): Các câu hỏi về mốc thời gian, điều kiện học vụ, học phí, số tín chỉ cụ thể (ví dụ: _"Điều kiện để nhận học bổng khuyến khích học tập là gì?"_ ).

2. Câu hỏi tổng hợp (Multi-chunk - ~30%): Yêu cầu hệ thống phải liên kết thông tin từ nhiều điều khoản hoặc nhiều văn bản khác nhau (ví dụ: _"Thủ tục xin hoãn thi và thời gian nộp hồ sơ quy định ra sao?"_ ).

3. Câu hỏi ngoài phạm vi (Out-of-scope - ~20%): Các câu hỏi không có dữ liệu trong tài liệu nội bộ, dùng để kiểm tra cơ chế từ chối an toàn (Fallback Handling) của hệ thống.

4. Câu hỏi mơ hồ/tổng quát (Ambiguous - ~10%): Kiểm tra khả năng diễn giải ngữ cảnh và tổng hợp thông tin đa chiều của mô hình.

### **3.7.3. Bộ chỉ số đánh giá hiệu năng và chi phí vận hành (System Metrics)**

Đo độ trễ đầu cuối của luồng Planner, truy xuất, Generator và Validator. Ghi cấu hình các endpoint riêng để phản ánh thời gian truyền mạng và suy luận.

- **Độ trễ trung vị (Latency p50 - Mục tiêu: ≤ 4,5 giây):** Thời gian phản hồi đầu cuối (end-to-end) cho 50% các truy vấn thông thường (như câu hỏi tra cứu trực tiếp 1 bước), đảm bảo trải nghiệm tương tác mượt mà cho đa số người dùng.

- **Độ trễ phân vị thứ 95 (Latency p95 - Mục tiêu: ≤ 10 giây):** Ngưỡng thời gian phản hồi tối đa cho 95% truy vấn, bao gồm cả các câu hỏi phức tạp cần phân rã nhiều truy vấn con hoặc kích hoạt vòng lặp truy xuất lại từ tầng kiểm duyệt (Validator).

- **Tỷ lệ lỗi hệ thống (Error Rate):** Tỷ lệ các yêu cầu gặp sự cố kỹ thuật trong quá trình vận hành (như lỗi timeout API từ nhà cung cấp LLM, vượt giới hạn tốc độ rate-limit, hoặc lỗi phân tích cú pháp JSON giữa các bước).

- **Chi phí trung bình trên mỗi câu hỏi (Cost per Query):** Tổng chi phí token đầu vào (input tokens) và đầu ra (output tokens) cộng dồn qua cả ba vai trò Planner, Generator, Validator trên mỗi lượt hỏi – đáp, làm cơ sở để tối ưu hóa việc lựa chọn mô hình phù hợp cho từng tác vụ.

### **3.7.4. Điều kiện kiểm thử chung**

| **Chỉ tiêu**                                    | **Cách đo**                                                                                    | **Điều kiện**                                                                                                  |
| ----------------------------------------------- | ---------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------- |
| Faithfulness ≥ 0,85, Answer Relevancy ≥ 0,80 | Ragas | Chấm trên các mẫu cần trả lời có kết quả `answered`. Báo kèm độ bao phủ, tỷ lệ từ chối nhầm và mẫu số. |
| Độ chính xác ngữ cảnh / Hồi<br>tưởng ≥ 0.75     | Ragas, cần bối cảnh chân lý                                                                    | **Loại câu out-of-scope**khỏi<br>hai chỉ số này                                                                |
| Từ chối đúng câu bẫy ≥ 90%                      | Số câu bẫy bị từ chối ÷ tổng<br>câu bẫy; nhóm gán nhãn thủ<br>công                             | Đo cả tỉ lệ từ chối nhầm câu<br>hợp lệ (nên <**[10]%**)                                                        |
| Độ chính xác trích dẫn                          | Đối chiếu chunk_id trong<br>thẻ [n] với chunk chứa<br>ground truth; kiểm tra tay<br>mẫu 30 câu | Đổi "100%" thành**≥ [95]%**                                                                                    |
| Độ trễ p50 ≤ 4,5s / p95 ≤ 10s                   | Chạy**[100]**truy vấn, từng<br>truy vấn một, đo end-to-end                                     | Ghi rõ cấu hình máy<br>(CPU/GPU, RAM), nhà<br>cung cấp API; p50 tính trên<br>nhóm Factoid, p95 trên toàn<br>bộ |
| Tỷ lệ lỗi < 1%                                  | Lỗi cuối cùng người dùng<br>thấy ÷ tổng request                                                | Chạy**[200]**request; lỗi đã<br>được retry thành công không<br>tính                                            |
| Chi phí cho mỗi truy vấn                        | Cộng token từ log × đơn giá<br>của từng mô hình                                                | Chạy baseline trước, rồi đặt<br>ngưỡng**≤ [x] USD/câu**                                                        |

### **4. Dữ liệu (Data)**

### **4.1. Nguồn dữ liệu và cách thu thập**

**Quy mô dự kiến:** 30–50 văn bản, 500–1.500 trang và 2.000–6.000 chunk. Danh mục chia theo nhóm tài liệu; nhóm cập nhật số lượng thực tế sau khi chốt nguồn.

**Tiêu chí chất lượng:** chỉ nhận PDF có lớp văn bản; loại PDF scan/ảnh. Kiểm tra tối thiểu 20 văn bản đại diện, tỷ lệ lỗi font/mã hóa mục tiêu dưới 5%. Bảng biểu học phí được trích xuất bằng loader phù hợp hoặc chuẩn hóa thủ công và đối chiếu tài liệu gốc.

**Quản lý phiên bản.** Mỗi phiên bản có định danh, phạm vi chung hoặc danh sách khóa, ngày bắt đầu và ngày kết thúc nếu có. Thông báo có thời hạn phải có ngày kết thúc. Trong phạm vi áp dụng, chọn bản đã công bố có ngày bắt đầu gần nhất và đã đến ngày đó. Bản tương lai chờ đến ngày hiệu lực, bản cũ nạp muộn giữ nguyên thứ tự theo ngày. Bản hết hiệu lực bị loại khỏi truy xuất. Quy chế cho các khóa khác nhau có thể cùng được phục vụ. Admin xem lịch sử, sửa metadata, gỡ và khôi phục bằng trạng thái, dùng lại tệp và chỉ mục đang được giữ. [Thiết kế dữ liệu](DATABASE.md#4-công-bố-và-gỡ-phiên-bản)

**Kiểm tra phiên bản.** Nạp bản đang có hiệu lực, bản cũ nạp muộn và một bản có hiệu lực trong tương lai. Hỏi cùng một câu trước ngày hiệu lực, vào ngày bắt đầu và từ ngày hết hiệu lực. Đối chiếu thêm hai khóa có quy chế khác nhau, kiểm tra sửa metadata và khôi phục sau khi gỡ.

| **STT** | **Nhóm tài liệu**      | **Nội dung**                                     | **Số lượng dự kiến** |
| ------- | ---------------------- | ------------------------------------------------ | -------------------- |
| 1       | Quy chế đào tạo        | Quy định học tập, tín chỉ, thi cử, tốt<br>nghiệp | 8–12                 |
| 2       | Học phí và học<br>bổng | Học phí, miễn giảm, học bổng                     | 5–8                  |
| 3       | Thủ tục hành<br>chính  | Bảo lưu, thôi học, chuyển lớp, giấy<br>xác nhận  | 7–10                 |
| 4 | Thông báo | Lịch thi, lịch học và thông báo chung của trường | 10–15 |
| 5       | Các tài liệu khác      | Quy định và hướng dẫn liên quan                  | 3–5                  |

**Nguồn thu thập:** tải văn bản từ cổng thông tin chính thức PTIT (https://ptit.edu.vn/), rà soát đơn vị ban hành và ngày hiệu lực; loại văn bản hết hiệu lực khỏi kho truy xuất.

### **4.2. Cách sử dụng dữ liệu (xây cơ sở tri thức, tập phát triển/kiểm thử)**

Tập dữ liệu sau khi thu thập và làm sạch được phân tách và sử dụng cho ba mục đích chính trong vòng đời phát triển hệ thống RAG:

- **Xây dựng Cơ sở tri thức (Knowledge Base):**
  - Chiếm toàn bộ tập tài liệu gốc đã được duyệt hiệu lực.

  - Các tài liệu này đi qua pipeline tiền xử lý của LangChain: trích xuất văn bản thô, loại bỏ ký tự nhiễu/header/footer dư thừa, chia nhỏ thành các đoạn văn bản có độ chồng lấp (chunking with overlap) để giữ trọn vẹn ngữ nghĩa.

  - Lưu tệp đã duyệt trong `uploads/`. Lưu đường dẫn, nội dung và vị trí đoạn trong PostgreSQL. Lưu vector cùng `chunk_id` và `version_id` trong ChromaDB.

- **Tập phát triển (Development Set):**
  - Bao gồm khoảng **30 đến 50 câu hỏi mẫu** được nhóm tự biên soạn xoay quanh các tình huống thực tế sinh viên thường hỏi (câu hỏi tra cứu trực tiếp một thông tin, câu hỏi tổng hợp thông tin từ nhiều đoạn văn bản và câu hỏi bẫy không có trong tài liệu).

  - Tập dữ liệu này được dùng trong quá trình xây dựng hệ thống để tinh chỉnh các tham số kỹ thuật như kích thước đoạn cắt (chunk_size), độ chồng lắp (chunk_overlap), số lượng đoạn truy xuất hàng đầu (top-k), **ngưỡng điểm tin cậy của tầng kiểm chứng (Validator)** và tối ưu câu lệnh điều hướng (Prompt Engineering) cho **các mô hình đảm nhiệm vai trò Planner, Generator và Validator** .

- **Tập kiểm thử và đánh giá (Evaluation / Test Set):**
  - Bao gồm khoảng **80 đến 100 cặp Câu hỏi – Đáp án chuẩn (Ground Truth Q&A)** độc lập với tập phát triển, được gán nhãn kèm đoạn ngữ cảnh gốc chính xác trong tài liệu.

  - Được sử dụng làm đầu vào cho **Ragas Framework** ở giai đoạn nghiệm thu để đo lường khách quan chất lượng truy xuất và sinh câu trả lời thông qua 4 chỉ số: _Faithfulness, Answer Relevancy, Context Precision_ và _Context Recall_ .

### **4.3. Vấn đề bảo mật, phân quyền và bản quyền**

| **Nội dung**                  | **Biện pháp kỹ**<br>**thuật**                                                                                                                              | **G**<br>**iới hạn cần nêu**<br>**rõ**                                                                                                                                      | **Cách kiểm tra**                                                                                                       |
| ----------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------- |
| Phân quyền | Backend xác minh JWT, phiên và trạng thái tài khoản. Admin cấp tài khoản riêng lẻ hoặc theo lô, khóa tài khoản và cấp mã để đặt lại mật khẩu. Quyền đọc dựa trên nhóm được cấp theo từng tài liệu. | Tự đăng ký bị tắt. Vai trò quản trị và nhóm đọc được kiểm tra riêng. | Kiểm tra phiên bị thu hồi sau khi khóa hoặc đặt lại mật khẩu. Sinh viên không truy xuất hoặc mở được tệp dành riêng cho cán bộ. |
| Ẩn nát PII                    | Regex cho số điện<br>thoại VN, email,<br>CCCD 12 số, mã<br>sinh viên                                                                                       | Chỉ bắt được các<br>mẫu có cấu trúc,<br>**không**<br>bắt được tên<br>người                                                                                                  | Bộ<br>**[30]**<br>câu chứa<br>PII, tỉ lệ được che ≥<br>**[95]%**<br>trước khi gọi<br>API                                |
| Dữ liệu gửi mô hình | Gửi dữ liệu cần thiết đã lọc qua endpoint riêng do người dùng cung cấp. | Chính sách lưu giữ và chuyển tiếp phụ thuộc endpoint. | Kiểm tra payload, quyền dùng dữ liệu và cấu hình dự phòng. |
| Dữ liệu lưu trữ | ChromaDB lưu vector, `chunk_id` và `version_id`. PostgreSQL lưu nghiệp vụ và đường dẫn. Backend phục vụ tệp đã duyệt tại `/uploads/`. | Tệp yêu cầu phiên hợp lệ và quyền đọc tại thời điểm mở. | Kiểm tra link khi có quyền, khi gỡ và sau thu hồi phiên. |
| Tải lên tài liệu | Chỉ nhận<br>PDF/DOCX/TXT,<br>giới hạn dung lượng<br>**[20]**<br>MB, kiểm tra<br>MIME |                | Test với file sai định<br>dạng, file quá lớn |
| Nhật ký | Ưu tiên mã yêu cầu, trạng thái và thời lượng. Che dữ liệu cá nhân nếu cần ghi câu hỏi. | Phân quyền và đặt thời hạn lưu. | Kiểm tra mẫu nhật ký kỹ thuật và nhật ký quản trị. |

Trước khi lập chỉ mục, Admin rà soát cả tệp và metadata để loại danh sách có họ tên, mã sinh viên, điểm hoặc dữ liệu cá nhân khác. Có thể đưa vào kho bản đã che và rà soát lại. Chính sách áp dụng cho cả đoạn trích, tệp mở từ trích dẫn và dữ liệu gửi mô hình.

Giới hạn đăng nhập theo IP và định danh. Giới hạn chat theo IP, tài khoản và quota trước khi gọi mô hình. Nhật ký quản trị ghi người thao tác, thời điểm, đối tượng và kết quả khi cấp hoặc khóa tài khoản, thay đổi quyền, nạp, sửa, gỡ hay khôi phục tài liệu. [Bảo mật và vận hành](SECURITY.md)

### **5. Đầu ra mong muốn (Expected Outcomes)**

### **5.1. Sản phẩm bàn giao**

Kết thúc dự án, nhóm cam kết bàn giao đầy đủ bộ sản phẩm bao gồm hệ thống phần mềm hoàn chỉnh và các tài liệu kỹ thuật đi kèm:

- **Hệ thống ứng dụng RAG hoàn chỉnh:** Ứng dụng web đóng gói đầy đủ mã nguồn (lưu trữ trên GitHub/GitLab), cho phép quản trị viên tải lên/quản lý các tài liệu nội bộ (định dạng PDF, DOCX, TXT) và cho phép người dùng đặt câu hỏi bằng ngôn ngữ tự nhiên, nhận câu trả lời kèm trích dẫn nguồn tài liệu.

- **Kho tri thức mẫu.** ChromaDB lưu vector, `chunk_id` và `version_id`. PostgreSQL chứa đường dẫn tệp, bản ghi phiên bản và nội dung đoạn. Thư mục `uploads/` chứa tệp mẫu đã duyệt để đối chiếu nguồn.

- **Bộ dữ liệu kiểm thử và Đánh giá:** Tệp dữ liệu (định dạng .json hoặc .csv) bao gồm tập câu hỏi – đáp án chuẩn (Ground Truth Q&A) được biên soạn từ tài liệu nội bộ, phục vụ cho việc đo lường chất lượng tự động bằng Ragas Framework.

- **Báo cáo tổng kết và Đánh giá kỹ thuật:** Tài liệu báo cáo chi tiết (định dạng .pdf / .docx) trình bày kiến trúc hệ thống, quy trình thực nghiệm, kết quả phân tích các chỉ số Ragas và đánh giá tối ưu hiệu suất hệ thống.

- **Tài liệu hướng dẫn sử dụng và Slide thuyết trình:** Bộ tài liệu hướng dẫn cài đặt môi trường, vận hành hệ thống dành cho người dùng cuối (định dạng .md / .pdf) cùng bài trình chiếu bảo vệ đồ án (định dạng .pptx).

### **5.2. Chỉ tiêu chất lượng**

Để đảm bảo hệ thống hoạt động ổn định, chính xác và hạn chế tối đa hiện tượng ảo giác thông tin (hallucination), sản phẩm cần đạt được các tiêu chí đánh giá định lượng và định tính sau:

- **Chỉ số đánh giá chất lượng RAG (đo lường bằng Ragas Framework trên tập kiểm thử):**

      - **Faithfulness (độ bám sát nguồn)** đạt từ **0,85** trên mẫu đủ điều kiện chấm. Báo cùng độ bao phủ trả lời, tỷ lệ từ chối nhầm và số mẫu chấm theo mục 3.7.1.

      - **Answer Relevancy (Độ liên quan của câu trả lời):** Đạt từ **0.80 trở lên** , đảm bảo câu trả lời đi đúng trọng tâm câu hỏi của người dùng, diễn đạt tự nhiên và mạch lạc.

  - **Context Precision (Độ chính xác ngữ cảnh):** Đạt từ **0.75 trở lên** , đảm bảo các đoạn văn bản liên quan nhất được xếp hạng ở vị trí ưu tiên hàng đầu sau truy xuất kết hợp.

      - **Context Recall (Độ bao phủ ngữ cảnh):** Đạt từ **0.75 trở lên** , đảm bảo hệ thống truy xuất đầy đủ các mảnh thông tin cần thiết để trả lời trọn vẹn câu hỏi.

- **Chỉ tiêu hiệu năng, độ tin cậy và chi phí vận hành (System Metrics):**

      - **Độ trễ trung vị (Latency p50):** Đạt _≤_ 4.5 **giây** cho 50% các lượt hỏi – đáp thông thường (truy vấn tra cứu trực tiếp), đảm bảo tốc độ phản hồi mượt mà khi sử dụng qua API.

      - **Độ trễ phân vị thứ 95 (Latency p95):** Đạt _≤_ 10.0 **giây** cho 95% tổng số truy vấn, bao gồm cả các câu hỏi phức tạp cần phân rã truy vấn con ở bước _Planner_ hoặc kích hoạt truy xuất lại từ bước _Validator_ .

      - **Tỷ lệ lỗi hệ thống (Error Rate):** Duy trì ở mức **$< 1.0\%$** trên tổng số yêu cầu gửi tới hệ thống (tính trên các lỗi timeout API, giới hạn tốc độ gọi mô hình hoặc lỗi định dạng dữ liệu trung gian).

      - **Chi phí trung bình trên mỗi câu hỏi (Cost per Query):** Kiểm soát và tối ưu tổng chi phí token (cộng dồn cả 3 vai trò _Planner, Generator, Validator_ ) ở mức thấp nhất có thể thông qua việc phân tầng mô hình phù hợp cho từng tác vụ.

  - **Chỉ tiêu về tính minh bạch và an toàn câu trả lời:**
    - **Độ chính xác trích dẫn cấp độ khẳng định: 100%** các số liệu, điều khoản quan trọng trong câu trả lời hiển thị ra giao diện phải được gắn thẻ trích dẫn tương ứng đúng với tên văn bản và số trang gốc.

    - **Tỷ lệ chặn ảo giác/câu hỏi ngoài phạm vi:** Hệ thống nhận diện và từ chối an toàn đạt tối thiểu **90%** đối với các câu hỏi bẫy hoặc nội dung không tồn tại trong cơ sở tri thức.

### **5.3. Lợi ích mang lại (sinh viên, phòng ban, nhà trường, học thuật)**

#### **Đối với Sinh viên:**

- Tiết kiệm đáng kể thời gian tra cứu các quy định về học vụ, tín chỉ, học phí, học bổng, lịch thi và thủ tục hành chính thay vì phải đọc thủ công hàng chục văn bản PDF hoặc Word rời rạc.

- Được cung cấp nguồn trích dẫn minh bạch, giúp sinh viên dễ dàng kiểm chứng và đối chiếu lại văn bản gốc khi cần thực hiện các thủ tục quan trọng.

#### **Đối với Giảng viên và Cán bộ các phòng ban:**

- Giảm tải áp lực giải đáp các câu hỏi lặp đi lặp lại từ sinh viên liên quan đến quy chế đào tạo và quy trình hành chính.

- Dễ dàng cập nhật, bổ sung tri thức mới cho hệ thống chỉ bằng thao tác tải lên tài liệu mới mà không cần can thiệp vào mã nguồn hay huấn luyện lại mô hình.

#### **Đối với Nhà trường:**

- Nâng cao chất lượng dịch vụ hỗ trợ người học theo hướng chuyển đổi số hiện đại, có khả năng phục vụ tra cứu liên tục 24/7.

- Đảm bảo tính nhất quán, đồng bộ và chính xác trong việc truyền tải thông tin chính thống của nhà trường đến toàn thể người học.

#### **Về mặt Học thuật và Nghiên cứu:**

- Xây dựng quy trình hỏi đáp trên tài liệu nội bộ bằng RAG có kiểm chứng và đo chất lượng mô hình qua endpoint riêng.

- Cung cấp bộ dữ liệu thực nghiệm và quy trình đánh giá định lượng bằng Ragas, tạo tiền đề cho các hướng nghiên cứu mở rộng sau này như tích hợp Hybrid Search, Re-ranking hoặc xử lý dữ liệu đa phương thức.

# **6. Tóm tắt lịch trình (Schedule Summary)**

## **6.1. Lịch trình thực hiện**

| **Giai đoạn**    | **Công việc chính**                                            | **Thời gian dự**<br>**kiến** | **Sản phẩm**     |
| ---------------- | -------------------------------------------------------------- | ---------------------------- | ---------------- |
| Thu thập dữ liệu | Chốt phạm vi; thu<br>thập quy chế, thông<br>báo; kiểm tra hiệu | Tuần 1 (19–<br>25/11/2026)   | Danh mục dữ liệu |

|                                    | lực và chất lượng<br>tệp.                                                                       |                               |                           |
| ---------------------------------- | ----------------------------------------------------------------------------------------------- | ----------------------------- | ------------------------- |
| Ingestion | Đọc tệp, làm sạch và chia đoạn. Lưu tệp gốc trong `uploads/`, đường dẫn và dữ liệu tài liệu trong PostgreSQL, vector trong ChromaDB. Xây chỉ mục BM25. | Tuần 2 (26/11–<br>02/12/2026) | Pipeline nạp tài liệu |
| Retrieval                          | Dense, BM25, RRF<br>và cross-encoder;<br>đánh giá trên tập phát<br>triển.                       | Tuần 3 (03–<br>09/12/2026)    | Module truy xuất          |
| Planner + Generator<br>+ Validator | Điều phối câu hỏi,<br>sinh câu trả lời có<br>trích dẫn, kiểm<br>chứng và thiết lập<br>fallback. | Tuần 3–4 (03–<br>16/12/2026)  | Luồng RAG có<br>kiểm soát |
| Giao diện + phân<br>quyền | Giao diện hỏi đáp, xác thực tài khoản từ PostgreSQL, vai trò Admin/User, bảo vệ endpoint và kiểm thử tải tệp. | Tuần 4 (10–<br>16/12/2026) | Ứng dụng tích hợp |
| Đánh giá Ragas                     | Đóng băng test set;<br>đánh giá chất lượng,<br>độtrễ và bảo mật.                                | Tuần 3–4 (07–<br>09/12/2026)  | Bảng kết quả kiểm<br>thử  |
| Báo cáo và bàn giao                | Sửa lỗi ưu tiên; hoàn<br>thiện báo cáo, hướng<br>dẫn, slide và WBS.                             | Tuần 4 (15–<br>16/12/2026)    | Bộ sản phẩm bàn<br>giao   |

## **6.2. Phân công nhân sự**

| **Thành viên**  | **Vai trò**                           | **Công việc chính**<br>                                                                                                         |
| --------------- | ------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------- |
| Đào Trường Sơn  | Nhóm trưởng; kiến trúc và<br>tích hợp | Lập kế hoạch, quản lý công<br>việc, thiết kế luồng hoạt động<br>hệ thống, rà soát, xác thực nội<br>dungvà theo dõi tiến độ.<br> |
| Nguyễn Huy Hoàn | Phụ trách RAG và đánh<br>giá          | Triển khai Hybrid<br>Retrieval/Re-ranking; phối hợp<br>cấu hình<br>Planner/Generator/Validator;<br>xâydựngbộđánhgiá Ragas.<br>  |
| Ngô Trung Chiến | Phụ trách dữ liệu và giao<br>diện     | Thu thập, kiểm tra tài liệu; phát<br>triển giao diện hỏi đáp và hiển<br>thị trích dẫn; phối hợp kiểm thử<br>chức năng.          |

| Phạm Tiến Hưng | Phụ trách ingestion và bảo<br>mật | Xử lý<br>loader/chunking/metadata,<br>phiên bản tài liệu, phân quyền<br>Admin/User và kiểm thử |
| -------------- | --------------------------------- | ---------------------------------------------------------------------------------------------- |
|                |                                   | upload/PII masking.                                                                            |

## **6.3. Rủi ro và phương án xử lý**

| **Rủi ro**                             | **Mức độ** | **Phương án xử lý**                                                                                                       |
| -------------------------------------- | ---------- | ------------------------------------------------------------------------------------------------------------------------- |
| API mô hình hết quota hoặc lỗi | Cao | Thử lại trong ngân sách. Dùng endpoint dự phòng do người dùng chỉ định nếu có. Theo dõi quota từng vai trò. |
| Ragas chấm tiếng Việt thiếu<br>ổn định | Trung bình | Chạy thử 10 câu; dùng giám<br>khảo khác Validator, nhiệt độ<br>0;đối chiếu thủ côngmẫu.<br>                               |
| PDF lỗi font hoặc trích xuất<br>sai    | Trung bình | Kiểm tra mẫu sớm; chỉ nhận<br>PDF có lớp văn bản; loại<br>hoặc chuẩn hóa tệplỗi.                                          |
| Độ trễ vượt KPI                        | Trung bình | Bỏ Planner ở câu hỏi đơn<br>giản; giới hạn truy vấn<br>con/vòng lặp; tối ưu top-k và<br>đop50/p95.                        |
| Validator bỏ lọt hoặc chặn<br>nhầm     | Cao        | Chọn ngưỡng trên tập phát<br>triển; đo precision/recall trên<br>câu gán nhãn; lỗi Validator<br>thì khôngtựđộngchoqua.<br> |
| Lộ API key hoặc dữ liệu<br>nhạy cảm    | Cao        | Dùng biến môi trường cho<br>key; mask PII trước khi gọi<br>API; giới hạn quyền và rà<br>soát log.                         |
