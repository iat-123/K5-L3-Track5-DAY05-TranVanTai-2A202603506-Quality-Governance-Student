import argparse
import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lib.contracts import load_contract
from lib.io import canonical, read_jsonl, write_json, write_text
from lib.llm import draft
from lib.paths import CONTRACTS, DATA, RESULTS
from stretch.draft_review import review


def run(out):
    """Nhận thư mục results cần ghi bản nháp, đối chiếu và usage.
    Trả danh sách vấn đề từ bản nháp so với hợp đồng chuẩn.
    Xử lý YAML sai hoặc YAML bọc trong code fence. Mặc định mock.
    Mẫu tối đa 50 lần nhận cho bản nháp mock có 4 sai lệch.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và B-M1 s97.
    """
    out = Path(out)
    # Chỉ gửi trường nghiệp vụ không định danh; bỏ customer_id và delivery_note (có thể chứa PII).
    fields = ("order_id", "status", "amount_vnd", "currency", "event_at")
    sample = [{key: row["after"].get(key) for key in fields}
              for row in read_jsonl(DATA / "integration/order_events.jsonl")[:50]
              if isinstance(row, dict) and isinstance(row.get("after"), dict)]
    messages = [
        {"role": "system", "content": (
            "Bạn soạn hợp đồng dữ liệu theo Open Data Contract Standard 3.2.0. Chỉ trả về YAML gồm "
            "apiVersion, kind: DataContract, id, version và schema[0].properties; mỗi property có name, "
            "logicalType, required, primaryKey/primaryKeyPosition nếu là khóa, enum dạng [{value: ...}] "
            "và classification (public, internal, restricted).")},
        {"role": "user", "content": "Soạn hợp đồng cho bảng orders từ mẫu sau:\n" + canonical(sample)},
    ]
    reply = draft(messages, out)
    text = reply.strip()
    # Model thật hay bọc YAML trong code fence ```yaml ... ```.
    fence = re.match(r"\A```[A-Za-z]*\s*\n(.*?)\n```\s*\Z", text, re.DOTALL)
    if fence:
        text = fence.group(1)
    write_text(out / "stretch/draft.odcs.yaml", text.rstrip("\n") + "\n")
    try:
        document = yaml.safe_load(text)
        issues = review(document, load_contract(CONTRACTS / "orders.odcs.yaml"),
                        load_contract(CONTRACTS / "customers.odcs.yaml"))
    except (yaml.YAMLError, KeyError, IndexError, TypeError, AttributeError):
        # Bản nháp hỏng là một phát hiện, không phải lý do để chương trình dừng.
        issues = ["INVALID_DRAFT"]
    write_json(out / "stretch/draft_review.json", {"issues": issues, "sample_size": len(sample),
                                                   "fields": list(fields)})
    return issues


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="So bản nháp ODCS với hợp đồng chuẩn")
    parser.add_argument("--out", type=Path, default=RESULTS)
    print("\n".join(run(parser.parse_args().out)))
