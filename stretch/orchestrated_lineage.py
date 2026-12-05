"""S11: lineage cấp orchestrator. Mô phỏng sự kiện mà provider OpenLineage của Airflow 3 phát ra.

Một DAG run có job tên dag_id, jobType DAG. Mỗi task có job tên "{dag_id}.{task_id}", jobType TASK,
và facet parent trỏ về DAG run (root cũng là DAG run). Nhờ đó Marquez/DataHub nối task với DAG.
Hằng số và hàm kiểm nằm ở stretch/ol_facets.py; runId dùng lib.clock.run_id(batch, job).
"""
from collections import defaultdict
from datetime import timedelta

from lib.clock import parse_utc, run_id, utc
from lib.runevent import RUN_SCHEMA
from stretch.ol_facets import JOB_TYPE_SCHEMA, NAMESPACE, PARENT_SCHEMA, PRODUCER


def _job_type(kind):
    return {"_producer": PRODUCER, "_schemaURL": f"{JOB_TYPE_SCHEMA}#/$defs/JobTypeJobFacet",
            "processingType": "BATCH", "integration": "AIRFLOW", "jobType": kind}


def _datasets(names):
    return [{"namespace": NAMESPACE, "name": name, "facets": {}} for name in names]



def dag_run_events(dag_id: str, logical_date: str, tasks: list, failed_task: str | None = None) -> list:
    """Nhận dag_id, logical_date UTC dạng "...Z", danh sách task theo thứ tự chạy
    [{"task_id", "inputs": [tên dataset], "outputs": [tên dataset]}] và task lỗi (nếu có).
    Trả danh sách RunEvent 2-0-2 theo thứ tự thời gian:
    DAG START, rồi mỗi task START và COMPLETE (task lỗi phát FAIL, các task sau không chạy),
    cuối cùng DAG COMPLETE hoặc FAIL.

    Quy ước:
    - batch = "{dag_id}/{logical_date}"; runId = run_id(batch, tên job).
    - eventTime = logical_date + i giây, i là chỉ số sự kiện trong danh sách (0, 1, 2, ...).
    - job.facets.jobType: processingType "BATCH", integration "AIRFLOW", jobType "DAG" hoặc "TASK".
    - Sự kiện task có run.facets.parent: run.runId và job của DAG, root cũng trỏ về DAG run.
    - Dataset dùng namespace NAMESPACE, facets rỗng. Sự kiện DAG không có inputs/outputs.
    Mọi facet có _producer = PRODUCER và _schemaURL đúng phiên bản. validate_full phải qua.

    Khi bị kẹt, xem docs/STRETCH.md mục S11 và tài liệu Airflow OpenLineage "Job hierarchy".
    """
    start = parse_utc(logical_date)
    batch = f"{dag_id}/{logical_date}"
    dag_run = run_id(batch, dag_id)
    parent = {"_producer": PRODUCER, "_schemaURL": f"{PARENT_SCHEMA}#/$defs/ParentRunFacet",
              "run": {"runId": dag_run}, "job": {"namespace": NAMESPACE, "name": dag_id},
              "root": {"run": {"runId": dag_run}, "job": {"namespace": NAMESPACE, "name": dag_id}}}
    events = []

    def emit(event_type, job, run, kind, inputs=(), outputs=(), run_facets=None):
        events.append({
            "eventType": event_type, "eventTime": utc(start + timedelta(seconds=len(events))),
            "producer": PRODUCER, "schemaURL": RUN_SCHEMA + "#/$defs/RunEvent",
            "run": {"runId": run, "facets": dict(run_facets or {})},
            "job": {"namespace": NAMESPACE, "name": job, "facets": {"jobType": _job_type(kind)}},
            "inputs": _datasets(inputs), "outputs": _datasets(outputs),
        })

    emit("START", dag_id, dag_run, "DAG")
    failed = False
    for task in tasks:
        job = f"{dag_id}.{task['task_id']}"
        task_run = run_id(batch, job)
        facets = {"parent": parent}
        emit("START", job, task_run, "TASK", task["inputs"], (), facets)
        if task["task_id"] == failed_task:
            # Task lỗi: FAIL không công bố output, các task sau không chạy.
            emit("FAIL", job, task_run, "TASK", task["inputs"], (), facets)
            failed = True
            break
        emit("COMPLETE", job, task_run, "TASK", task["inputs"], task["outputs"], facets)
    emit("FAIL" if failed else "COMPLETE", dag_id, dag_run, "DAG")
    return events


def derive_task_graph(events: list) -> list:
    """Nhận danh sách sự kiện do dag_run_events tạo.
    Chỉ xét sự kiện COMPLETE của task (có facet parent). Một cạnh nối task A → task B khi một output
    của A là input của B và cả hai cùng DAG run. Trả [{"upstream", "downstream", "dataset"}]
    với upstream/downstream là tên job, sắp theo (upstream, downstream, dataset).
    """
    by_dag = defaultdict(list)
    for event in events:
        parent = event["run"]["facets"].get("parent")
        if event["eventType"] == "COMPLETE" and parent:
            by_dag[parent["run"]["runId"]].append(event)
    edges = set()
    for items in by_dag.values():
        for upstream in items:
            produced = {d["name"] for d in upstream["outputs"]}
            for downstream in items:
                if downstream is upstream:
                    continue
                for name in produced & {d["name"] for d in downstream["inputs"]}:
                    edges.add((upstream["job"]["name"], downstream["job"]["name"], name))
    return [{"upstream": u, "downstream": d, "dataset": n} for u, d, n in sorted(edges)]
