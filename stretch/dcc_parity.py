import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

import duckdb
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lib.harness import ci_matrix
from lib.io import read_jsonl, read_yaml, write_json
from lib.paths import CONTRACTS, FIXTURES, RESULTS, ROOT, SCHEMAS


def run(out):
    """Nhận thư mục đích cho JUnit và JSON parity.
    Trả danh sách kết quả DCC và core theo ca, đồng thời ghi out/dcc_parity.json dạng
    {"cases": [{"case", "core", "breaking_exit", "ci_exit", ...}], "explanation": "..."}.
    Báo lỗi rõ nếu thiếu CLI. Ghi kết quả CLI kể cả khi phát hiện breaking.
    Ghi 3 ca đối chiếu cho 1 minor và 2 major.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch4 s38–s44.
    """
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    cli = os.environ.get("LAB_DCC_CMD")
    if cli:
        command = cli.split()
    elif shutil.which("uv"):
        command = ["uv", "tool", "run", "--from", "datacontract-cli[duckdb]==1.2.12", "datacontract"]
    else:
        raise RuntimeError("Thiếu datacontract-cli: cài uv hoặc đặt LAB_DCC_CMD (xem docs/STRETCH.md mục S2)")

    fixture = FIXTURES / "cp3"
    base = CONTRACTS / "orders.odcs.yaml"
    rows = read_jsonl(fixture / "orders_v2.jsonl")
    cases = [("minor_rename", "minor_rename.odcs.yaml"), ("major_unapproved", "major.odcs.yaml"),
             ("major_approved", "major.odcs.yaml")]
    duck_types = {"string": "VARCHAR", "integer": "INTEGER", "number": "DOUBLE", "boolean": "BOOLEAN"}

    def call(*args):
        try:
            done = subprocess.run([*command, *map(str, args)], capture_output=True, text=True,
                                  encoding="utf-8", errors="replace", cwd=ROOT, timeout=600)
        except FileNotFoundError as error:
            raise RuntimeError(f"Không chạy được datacontract-cli: {error}") from None
        return done.returncode, (done.stdout + done.stderr).strip().splitlines()[-5:]

    results = []
    with TemporaryDirectory() as tmp:
        core = ci_matrix(Path(tmp) / "core")
        for case, name in cases:
            candidate = fixture / name
            breaking_exit, breaking_tail = call("breaking", base, candidate)
            # DCC đọc dữ liệu thật: nạp fixture vào tệp DuckDB định dạng v1.4.0, trỏ server lab tới tệp đó.
            document = read_yaml(candidate)
            columns = document["schema"][0]["properties"]
            database = Path(tmp) / f"{case}.duckdb"
            con = duckdb.connect(str(database), config={"storage_compatibility_version": "v1.4.0"})
            try:
                table = document["schema"][0]["name"]
                con.execute(f"CREATE TABLE {table} (" + ", ".join(
                    f'"{c["name"]}" {duck_types[c["logicalType"]]}' for c in columns) + ")")
                con.executemany(f"INSERT INTO {table} VALUES (" + ", ".join("?" for _ in columns) + ")",
                                [[row.get(c["name"]) for c in columns] for row in rows])
            finally:
                con.close()
            document["servers"] = [{"server": "lab", "type": "duckdb", "database": str(database)}]
            local = Path(tmp) / f"{case}.odcs.yaml"
            local.write_text(yaml.safe_dump(document, allow_unicode=True, sort_keys=False), encoding="utf-8")
            junit = out / f"dcc_{case}.xml"
            ci_exit, ci_tail = call("ci", local, "--server", "lab", "--output-format", "junit",
                                    "--output", junit)
            outcome = core[case]
            results.append({"case": case, "candidate": name, "core": outcome.decision,
                            "core_reason": outcome.reason, "breaking_exit": breaking_exit,
                            "ci_exit": ci_exit, "junit": junit.name,
                            "breaking_output": breaking_tail, "ci_output": ci_tail})
    explanation = (
        "datacontract-cli chỉ so cấu trúc hai hợp đồng (breaking) và kiểm dữ liệu với schema của candidate "
        "(ci). Cả ba ca đều đổi status thành order_status nên breaking báo phá tương thích ở mọi ca, còn ci "
        "đạt vì dữ liệu fixture khớp schema mới. DCC không biết version đã tăng major hay chưa, cũng không "
        "đọc registry phê duyệt gắn SHA-256 của candidate và migration alias. Vì vậy cổng core cho BLOCK, "
        "BLOCK, PASS: minor_rename thiếu bump major, major_unapproved thiếu phê duyệt consumer, chỉ "
        "major_approved đủ phê duyệt và fixture migration nên mới PASS."
    )
    write_json(out / "dcc_parity.json", {"cases": results, "explanation": explanation})
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Chạy so chéo datacontract-cli")
    parser.add_argument("--out", type=Path, default=RESULTS / "stretch")
    run(parser.parse_args().out)
