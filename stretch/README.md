# Phần mở rộng

Các điểm vào dưới đây đã được cài (xem mục Kết quả đã làm). Cách kiểm và tính điểm ở [STRETCH](../docs/STRETCH.md).

| Mã | Lệnh hoặc điểm vào | Bằng chứng |
|---|---|---|
| S1 | `uv sync --locked --extra gx`, sau đó `python -m pytest tests/stretch/test_s1_gx.py` | GX Checkpoint so với Q03–Q05 |
| S2 | `python stretch/dcc_parity.py` | `results/stretch/dcc_parity.json` và ba tệp JUnit |
| S3 | `opa test policy/`, sau đó `python -m pytest tests/stretch/test_s3_opa_parity.py` | Quyết định Rego khớp PDP Python |
| S4 | `python run.py up`, `python stretch/replay_lineage.py`, `python run.py down` | `results/stretch/marquez_jobs.json` |
| S5 | `python stretch/draft_contract.py` | Báo cáo bốn lỗi và log chi phí chế độ mock |
| S6 | `volume.volume_check`, `freshness_check`, `baseline_band`, `distribution_check`, `slo_check` | Năm tín hiệu quan sát Ch5: volume, freshness, dải nền, phân phối và SLO |
| S7 | `training_gate.check_training` | ID feature đến sau giờ dự báo và đơn trùng split |
| S8 | `python stretch/erasure.py` | Kế hoạch xoá theo tài sản dẫn xuất |
| S9 | `unit_drift.classify_unit_change`, `unit_drift.unit_drift_check` | Đổi đơn vị major và tỷ lệ trung vị |
| S10 | `escalation.validate_raci`, `escalation.escalation_decision` | Một A, người quyết định và hạn phản hồi |
| S11 | `orchestrated_lineage.dag_run_events`, `derive_task_graph` | Sự kiện DAG/task có ParentRunFacet và đồ thị task |
| S12 | `training_lineage.training_run_record`, `training_event`, `log_to_mlflow` | Tag `lineage.*`, dataset input và facet `mlflow` |
| S13 | `quality_metrics.render_metrics`, `push_metrics` | Text exposition Prometheus, tùy chọn Pushgateway |
| S14 | `retention.contract_retention_days`, `retention_plan`, `dsar_deadlines` | Kế hoạch retention và hạn DSAR |

`ol_facets.py` là helper có sẵn để kiểm facet parent và jobType theo schema đã vendor.

## Kết quả đã làm

Tất cả S1–S14 đã cài. Phép kiểm trong `tests/stretch/` đạt, không còn ca `skipped` khi chạy trong container lab (`docker compose --profile lab run --rm lab python -m pytest tests/stretch -m "stretch or docker"`; S4 cần `python run.py up` trước).

| Mã | Kết quả | Bằng chứng |
|---|---|---|
| S1 | GX Checkpoint (pandas, suite 8 expectation) khớp Q03–Q05: hàng đúng đạt, khóa ghép trùng và lỗi Q03/Q04 bị chặn | `tests/stretch/test_s1_gx.py` |
| S2 | DCC 1.2.12: `breaking` trả 1 và `ci` trả 0 ở cả ba ca; core BLOCK, BLOCK, PASS | `results/stretch/dcc_parity.json`, `results/stretch/dcc_*.xml` |
| S3 | `opa test policy/` PASS 6/6, parity PDP Python và Rego 20/20 | `policy/orders_authz.rego` |
| S4 | Marquez 0.51.1 nhận 8 sự kiện ca full (8 × HTTP 201), run ID khớp `events.jsonl`, đồ thị khớp `graph.mmd` | `results/stretch/marquez_jobs.json` |
| S5 | Bản nháp mock (50 lần nhận, chỉ trường không định danh) có đủ 4 sai lệch | `results/stretch/draft.odcs.yaml`, `results/stretch/draft_review.json`, `results/llm_usage.jsonl` (mock, 0 USD) |
| S6 | Volume 0,26 WARN; freshness 19 phút WARN; dải nền 861,13–1.101,53, z = −18 WARN; paid 4 % WARN; SLO 0,995 PASS, còn 0,5 ngân sách | `tests/stretch/test_s6_s8.py` |
| S7 | Feature đến sau mốc dự báo và đơn ở 2 split cho HOLD | `tests/stretch/test_s6_s8.py` |
| S8 | customers và agent_cache delete, legal_archive retain_legal_hold, export_backup escalate (thiếu owner) | `results/stretch/erasure_plan.json` |
| S9 | `ship_distance` km → m là major; trung vị lệch ×1000 cho BLOCK | `tests/stretch/test_s9_s10.py` |
| S10 | RACI một A (`orders_owner`); SEV1 phản hồi trước 07:40Z, thông báo `cancel_training_set` | `tests/stretch/test_s9_s10.py` |
| S11 | 10 sự kiện DAG/task hợp lệ (ParentRunFacet 1-2-0, JobTypeJobFacet 2-0-4); 8 sự kiện khi `publish_gold` lỗi; 3 cạnh task | `tests/stretch/test_s11_s14.py` |
| S12 | Cổng HOLD chặn huấn luyện; tag `lineage.*`, digest 16 ký tự, facet `mlflow`; round-trip MLflow sqlite đạt | `tests/stretch/test_s11_s14.py` |
| S13 | Text exposition 0.0.4, thoát nhãn đúng, không NaN, HOLD không cập nhật mốc thành công; parser prometheus-client đọc lại được | `tests/stretch/test_s11_s14.py` |
| S14 | Retention từ `slaProperties`, kế hoạch keep/purge/legal hold/policy_violation, hạn DSAR 02 ngày làm việc và 10/15/20 ngày | `tests/stretch/test_s11_s14.py` |
