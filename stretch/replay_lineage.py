import argparse
import os
import sys
from pathlib import Path
from urllib.parse import quote, urlsplit
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import json

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lib.io import canonical, read_jsonl, write_json
from lib.paths import RESULTS
from lib.runevent import NAMESPACE, validate


def replay(events, url, out):
    """Nhận đường dẫn JSONL, địa chỉ API và tệp JSON kết quả.
    Trả danh sách mã HTTP đã nhận (theo thứ tự event) và ghi kèm danh sách job vào tệp out.
    Xác thực schema mỗi event trước khi gửi. Phân biệt lỗi HTTP với mã 200 hoặc 201.
    Ca full gửi 8 event. Run A nhận 8 mã HTTP 201.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch7 s75–s82.
    """
    rows = read_jsonl(events)
    for event in rows:
        validate(event)  # sự kiện sai schema thì dừng trước khi gửi bất kỳ thứ gì
    codes = []
    for event in rows:
        request = Request(url, data=canonical(event).encode("utf-8"), method="POST",
                          headers={"Content-Type": "application/json"})
        try:
            with urlopen(request, timeout=30) as response:
                codes.append(response.status)
        except HTTPError as error:
            raise RuntimeError(f"Marquez trả HTTP {error.code} cho run {event['run']['runId']}") from None
        if codes[-1] not in (200, 201):
            raise RuntimeError(f"Marquez trả mã không mong đợi {codes[-1]}")
    parts = urlsplit(url)
    api = f"{parts.scheme}://{parts.netloc}/api/v1/namespaces/{quote(NAMESPACE, safe='')}/jobs"
    with urlopen(api, timeout=30) as response:
        jobs = json.load(response).get("jobs", [])
    sent = {}
    for event in rows:
        sent.setdefault(event["job"]["name"], set()).add(event["run"]["runId"])
    summary = [{"name": job["name"],
                "latest_run_id": (job.get("latestRun") or {}).get("id"),
                "latest_run_state": (job.get("latestRun") or {}).get("state"),
                "run_ids_in_jsonl": sorted(sent.get(job["name"], ())),
                "inputs": sorted(d["name"] for d in job.get("inputs", [])),
                "outputs": sorted(d["name"] for d in job.get("outputs", []))}
               for job in sorted(jobs, key=lambda j: j["name"])]
    write_json(out, {"url": url, "http_codes": codes, "jobs": summary})
    return codes


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Phát lại RunEvent vào Marquez")
    parser.add_argument("--events", type=Path, default=RESULTS / "lineage/full/events.jsonl")
    port = int(os.environ.get("LAB_PORT_BASE", 29200)) + 1
    parser.add_argument("--url", default=f"http://127.0.0.1:{port}/api/v1/lineage")
    parser.add_argument("--out", type=Path, default=RESULTS / "stretch/marquez_jobs.json")
    args = parser.parse_args()
    replay(args.events, args.url, args.out)
