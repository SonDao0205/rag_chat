"""Module tài liệu: danh mục, nhóm, hàng chờ nạp và API quản trị (P2-D, P2-E).

Thư mục con:
- catalog/: nhóm, tài liệu, phiên bản, chunk và quy tắc chọn phiên bản đủ
  điều kiện (P2-D). catalog.public là giao diện đọc cho P3-C và W3.
- ingestion/: nhận tệp, hàng chờ bền vững, luồng nạp nền, thống kê (P2-E).
- routes.py và module.py: router HTTP và AppModule để ghép vào MODULES.

parsing/ và indexing/ thuộc W1, files/ thuộc W3; module này chỉ gọi chúng
qua Protocol trong ingestion/ports.py.
"""
