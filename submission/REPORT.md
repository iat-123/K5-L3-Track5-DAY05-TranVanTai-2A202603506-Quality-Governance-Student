# Báo cáo công bố orders

Trả lời năm câu R7 bằng kết quả của chính lần chạy đã nộp. Mỗi câu 3–6 câu văn, toàn báo cáo tối đa 2 trang. Nêu số đo hoặc ID, đường dẫn và cơ chế tạo kết quả.

Giữ các tiêu đề và viết câu trả lời ngay dưới dòng nguồn số liệu.

## R1 · Chất lượng và đối soát

Trên dữ liệu tích hợp, từng chiều có bao nhiêu đơn vị lỗi và action nào được áp dụng? Rule nào dùng `WARN` thay cho `HOLD`, và điều gì xảy ra nếu đổi mức? Vì sao Gold so theo nhóm? Dẫn chênh lệch O-1042.

Nguồn số liệu: `results/quality.json` (khóa `integration`), `results/integration.json`, `results/gate.json` (`hold.order_diffs`).

Trên lô tích hợp (`results/integration.json`), Q01 accuracy có 32/4054 khóa `order_id/source_seq` lỗi → `HOLD`; Q02 consistency 8/2000 đơn lệch snapshot → `HOLD`; Q03 completeness 9/4252 lần nhận → `QUARANTINE`; Q04 validity 27/4252 → `QUARANTINE`; Q05 uniqueness 162/4090 khóa trùng → `WARN`; Q06 timeliness 60/4252 lần nhận trễ, tỷ lệ đạt 98,6% ≥ 95% nên `PASS` (vẫn phát `late_receipt_notice = WARN`). `decide_action` lấy mức nặng nhất nên `intake_action = HOLD`; lô chỉ được công bố ở lượt recovery sau khi cách ly 107 dòng (`quarantine_by_rule`), cho `silver_decision = PUBLISH`, 1630 hàng, 358.429.000 VND. Q05 và Q06 dùng `WARN` vì trùng khóa do replay at-least-once đã được `deduplicate` khử (150 replay), còn nhận trễ không làm sai số tiền; nếu nâng lên `HOLD`, mọi lô có replay bình thường đều bị chặn và Gold không bao giờ cập nhật. Gold so theo nhóm `(cutoff, ngày, vùng, tiền tệ)` vì tổng toàn lô có thể che sai lệch bù trừ giữa các nhóm: ở ca hold, nhóm NORTH ngày 2026-12-03 có 3 hàng/700.000 VND ở ứng viên so với 2 hàng/460.000 VND ở Silver, và `order_diffs` chỉ ra O-1042 là 480.000 thay vì 240.000 VND, nên `reconcile` trả `HOLD/GROUP_MISMATCH` và con trỏ giữ `gold-prev`.

## R2 · Nguồn đối chứng

Chỉ ra một đơn cụ thể bị Q01 bắt nhưng qua Q04. Vì sao validity chưa đủ để bảo đảm accuracy và hệ thật cần nguồn đối chứng gì?

Nguồn số liệu: `results/quarantine.jsonl` (dòng `rule_id` = `Q01`), `data/integration/order_events.jsonl` (đọc dòng theo `raw_ref`), `data/integration/payments_ledger.csv`.

Dòng `results/quarantine.jsonl` có `rule_id = Q01`, `ingest_id = orders:0:816`, `raw_ref = order_events.jsonl#L817` là đơn O-00141, `source_seq = 2`, `status = paid`, `amount_vnd = 261500`. Giá trị này qua Q04 vì là số nguyên VND không âm và trạng thái nằm trong miền hợp lệ, nhưng `payments_ledger.csv` ghi `O-00141,2,261000`, lệch 500 VND nên Q01 đánh lỗi `ACCURACY_MISMATCH`. Validity chỉ kiểm giá trị có "hình dạng" đúng (kiểu, miền, dấu), còn accuracy cần so với một nguồn độc lập ghi nhận sự thật; con số sai nhưng đúng định dạng luôn lọt qua validity. Hệ thật cần đối chứng với sổ cái thanh toán của cổng thanh toán/kế toán, nối theo đúng khóa `(order_id, source_seq)`, và coi thiếu dòng đối chứng cũng là vi phạm (mệnh đề `LEFT JOIN … l.order_id IS NULL` trong `starter/sql/quality.sql`).

## R3 · Hợp đồng và RACI

Giải thích ba kết quả bằng reason trong JUnit. Đề xuất version, thời gian giữ song song hai cột và người duyệt khi đổi `status` sang `order_status`. Ghi một dòng RACI từ ownership, có đúng một A. Nếu làm S2, đối chiếu với datacontract-cli.

Nguồn số liệu: `results/ci/results.xml`, `results/ci/summary.json`, `contracts/ownership.yaml`.

`classify_changes` ghi việc đổi tên thành hai thay đổi `status REMOVE BREAKING` và `order_status ADD BREAKING`, nên `required_bump` là major. Ca `minor_rename` (1.4.0 → 1.5.0) bị `BLOCK/BREAKING_REQUIRES_MAJOR`; ca `major_unapproved` (2.0.0, registry rỗng) bị `BLOCK/MISSING_CONSUMER_APPROVAL`; cả hai có `fixture_check = SKIPPED` và là hai `failure` trong `results/ci/results.xml`. Ca `major_approved` đạt `PASS/MIGRATION_VERIFIED`, fixture `PASS`, vì ba consumer bắt buộc đều có phê duyệt khớp `to_version` và SHA-256 của chính tệp candidate, migration khớp alias `status → order_status`. Đề xuất phát hành 2.0.0, giữ song song `status` và `order_status` ít nhất một chu kỳ phát hành (ví dụ 30 ngày) để `revenue_dashboard`, `cancel_training_set`, `orders_agent` chuyển xong, rồi mới bỏ `status`; người duyệt là ba consumer trên cùng owner. Dòng RACI: thay đổi hợp đồng orders — A: `orders_owner`; R: `orders_steward`, `platform_custodian`; C: `privacy_officer` và ba consumer; I: không có. Workflow chạy CLI và đọc registry `approvals.json`, `ownership.yaml` từ checkout base, chỉ lấy candidate, migration, rows từ head, nên PR không tự phê duyệt cho chính mình được.

## R4 · Lineage và độ phủ

Nêu run ID thật của `normalize_orders` và đường tới `serving.orders_agent/order_status`. Coverage 2/3 cho phép kết luận gì về view và cần sự kiện nào để xác nhận?

Nguồn số liệu: `results/lineage/deck/events.jsonl`, `results/lineage/deck/impact.json`, `results/lineage/full/impact.json`.

Run `normalize_orders` của ca deck có `runId = 7924f02e-8cad-5692-bb04-7b3993fccb16` với đúng hai sự kiện `START` rồi `COMPLETE` trong `results/lineage/deck/events.jsonl`, và cùng ID này nằm trong cột `_ol_run_id` của `results/lineage/deck/silver.jsonl`. Đường đi trong `impact.json` là `source.orders/status → bronze.order_events/after.status → silver.orders/status → serving.orders_agent/order_status`. Coverage 2/3 nghĩa là chỉ quan sát được hai cạnh Bronze→Silver và Silver→view; cạnh `source.orders/status → bronze.order_events/after.status` chỉ có trong danh sách kỳ vọng. Vì vậy từ cột nguồn, view chỉ là `POSSIBLE_IMPACT`, còn từ Bronze là `CONFIRMED_IMPACT`, vì `trace_impact` chỉ duyệt cạnh quan sát để xác nhận và thêm cạnh kỳ vọng để suy ra khả năng. Để xác nhận cần RunEvent `COMPLETE` của job ingest có facet `columnLineage` cho cạnh source→Bronze; ca full bổ sung sự kiện đó và cho `coverage = 3/3`, `CONFIRMED_IMPACT`. Ở ca hold, `publish_gold` phát `FAIL` không kèm output nên không đóng góp cạnh nào.

## R5 · Quyền đọc và lưu giữ

Đối chiếu một allow và một deny theo request ID. Nêu một ca detector báo nhầm hoặc bỏ sót, hoặc ghi rõ kết quả quan sát nếu không có lỗi. Nhãn hợp đồng bảo vệ gì khi detector bỏ sót? Dựa trên Luật 91/2025/QH15 và Nghị định 356/2025/NĐ-CP, trường nào cần bảo vệ, view đáp ứng đến đâu và đề xuất giữ quarantine bao lâu? Dẫn điều khoản theo [LEGAL_NOTES](../docs/LEGAL_NOTES.md).

Nguồn số liệu: `results/audit.jsonl`, `results/access.json`, `results/pii.json` (`errors`), `docs/LEGAL_NOTES.md`.

`req-01` (agent_north, read, orders_agent, NORTH) nhận `ALLOW/ALLOW_REGION`, chạy đúng 1 truy vấn có tham số vùng lấy từ registry và trả 1 hàng O-1042 với `masked_email = n***@orders.invalid` và ghi chú `Gọi [PHONE] trước khi giao.`; `req-03` (agent_north xin vùng SOUTH) nhận `DENY/REGION_DENIED`, `row_count = 0` và `sql_calls = 0` trong `results/access.json`. Toàn ma trận có 2 allow và 6 deny, mỗi request đúng một dòng audit có `reason`. Trên 120 câu công khai, detector đạt 78 TP, 0 FP, 0 FN (`results/pii.json`, `errors` rỗng), nhưng một biến thể như số điện thoại có hai dấu phân cách liền nhau vẫn có thể lọt; khi đó nhãn `restricted` của `email`, `phone`, `national_id`, `full_name` trong `contracts/customers.odcs.yaml` vẫn bảo vệ vì view chỉ chiếu các cột được phép và agent không đọc bảng `customers` gốc. Theo Nghị định 356/2025/NĐ-CP Điều 3 khoản 1, 7, 11, họ tên, số điện thoại, số định danh là dữ liệu cá nhân cơ bản, còn email và `customer_id` liên kết được tới người cụ thể; view đáp ứng một phần nguyên tắc đúng mục đích, phạm vi của Luật 91/2025/QH15 Điều 3 khoản 2–4 bằng lọc vùng, che email và thay span trong ghi chú, nhưng email đã che và mã đơn vẫn có thể liên kết. Đề xuất giữ quarantine tối đa 30 ngày cho đối soát và phát lại rồi xóa an toàn (Luật 91 Điều 14 khoản 1, 3; Nghị định 356 Điều 9 khoản 2 điểm b–c), trừ hồ sơ vi phạm phải giữ tối thiểu 5 năm theo Điều 29 khoản 1.
