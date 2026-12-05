"""S13: xuất kết quả chất lượng thành metric Prometheus (Track 5 / Module 6: Prometheus + Grafana).

Job batch không sống đủ lâu để Prometheus scrape, nên mẫu chuẩn là đẩy lên Pushgateway
rồi Prometheus scrape Pushgateway với honor_labels: true. Bài này viết định dạng text exposition
bằng tay để hiểu nó; khi làm thật có thể dùng prometheus-client (CollectorRegistry + push_to_gateway).
"""

from lib.clock import parse_utc


ACTION_LEVEL = {"PASS": 0, "WARN": 1, "QUARANTINE": 2, "HOLD": 3}


def render_metrics(rules: list, batch_action: str, finished_at: str) -> str:
    """Nhận kết quả luật [{"rule_id", "dimension", "pass_rate" (0–100 hoặc None), "eligible_count"}],
    hành động của batch (PASS/WARN/QUARANTINE/HOLD) và mốc kết thúc UTC "...Z".
    Trả văn bản text exposition 0.0.4, mỗi họ metric có dòng # HELP và # TYPE gauge:
    - n20_quality_rule_pass_ratio{dimension,rule_id}: pass_rate / 100, làm tròn 4 chữ số.
      Luật có pass_rate None (không có hàng đủ điều kiện) thì bỏ qua, không phát NaN.
    - n20_quality_rule_eligible_rows{dimension,rule_id}: eligible_count (mọi luật).
    - n20_quality_batch_action_level: theo ACTION_LEVEL.
    - n20_quality_last_success_timestamp_seconds: epoch giây của finished_at, chỉ khi batch PASS hoặc WARN.
    Nhãn sắp theo tên; giá trị nhãn thoát \\ thành \\\\, " thành \\" và xuống dòng thành \\n.
    Mẫu trong cùng họ sắp theo rule_id. Văn bản kết thúc bằng một ký tự xuống dòng.
    """
    if batch_action not in ACTION_LEVEL:
        raise ValueError(f"Hành động batch lạ: {batch_action}")

    def escape(value):
        return str(value).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")

    def labels(rule):
        pairs = sorted({"dimension": rule["dimension"], "rule_id": rule["rule_id"]}.items())
        return "{" + ",".join(f'{key}="{escape(value)}"' for key, value in pairs) + "}"

    ordered = sorted(rules, key=lambda rule: rule["rule_id"])
    lines = []

    def family(name, text, samples):
        lines.extend([f"# HELP {name} {text}", f"# TYPE {name} gauge"])
        lines.extend(f"{name}{suffix} {value}" for suffix, value in samples)

    family("n20_quality_rule_pass_ratio", "Ty le don vi dat cua tung luat (0-1).",
           [(labels(r), round(r["pass_rate"] / 100, 4)) for r in ordered if r.get("pass_rate") is not None])
    family("n20_quality_rule_eligible_rows", "So don vi du dieu kien cua tung luat.",
           [(labels(r), int(r["eligible_count"])) for r in ordered])
    family("n20_quality_batch_action_level", "Muc hanh dong cua batch: PASS=0 WARN=1 QUARANTINE=2 HOLD=3.",
           [("", ACTION_LEVEL[batch_action])])
    if batch_action in ("PASS", "WARN"):
        epoch = parse_utc(finished_at).timestamp()
        family("n20_quality_last_success_timestamp_seconds", "Epoch giay cua lan batch thanh cong gan nhat.",
               [("", int(epoch) if epoch.is_integer() else epoch)])
    return "\n".join(lines) + "\n"


def push_metrics(text: str, gateway_url: str, job: str = "n20_quality") -> int:
    """Tùy chọn, cần Pushgateway (compose profile obs). Gửi PUT {gateway_url}/metrics/job/{job}
    với Content-Type "text/plain; version=0.0.4". Trả mã HTTP. Chỉ chạy với địa chỉ 127.0.0.1.
    """
    from urllib.parse import quote, urlsplit
    from urllib.request import Request, urlopen

    if urlsplit(gateway_url).hostname != "127.0.0.1":
        raise ValueError("Chỉ đẩy metric tới Pushgateway trên 127.0.0.1")
    request = Request(f"{gateway_url.rstrip('/')}/metrics/job/{quote(job, safe='')}",
                      data=text.encode("utf-8"), method="PUT",
                      headers={"Content-Type": "text/plain; version=0.0.4"})
    with urlopen(request, timeout=10) as response:
        return response.status
