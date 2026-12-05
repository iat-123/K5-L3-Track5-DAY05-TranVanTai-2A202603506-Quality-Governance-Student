from lib.db import STATUSES


def check(rows):
    """Nhận các hàng mẫu trong phạm vi Q03–Q05.
    Trả success boolean của GX Checkpoint.
    Xét cả số tiền sai kiểu và khóa ghép.
    Hai hàng trùng một khóa tạo 1 nhóm lỗi.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch3 s20–s31.
    """
    import great_expectations as gx
    import pandas as pd

    def amount(value):
        # Giữ kiểu gốc như Q04: chỉ số nguyên thật (không bool, không chuỗi) mới là số tiền hợp lệ.
        return value if type(value) is int else None

    frame = pd.DataFrame([{
        "order_id": row.get("order_id"), "source_seq": row.get("source_seq"),
        "customer_id": row.get("customer_id"), "status": row.get("status"),
        "amount_vnd": amount(row.get("amount_vnd")),
        "amount_is_integer": type(row.get("amount_vnd")) is int,
    } for row in rows])

    context = gx.get_context(mode="ephemeral")
    source = context.data_sources.add_pandas("orders_scope")
    asset = source.add_dataframe_asset("receipts")
    batch = asset.add_batch_definition_whole_dataframe("whole")
    suite = context.suites.add(gx.ExpectationSuite(name="orders_q03_q05"))
    for expectation in (
        # Q03 completeness: customer_id không NULL và không chỉ gồm khoảng trắng.
        gx.expectations.ExpectColumnValuesToNotBeNull(column="customer_id"),
        gx.expectations.ExpectColumnValuesToNotMatchRegex(column="customer_id", regex=r"^\s*$"),
        # Q04 validity: kiểu gốc số nguyên, không âm, trạng thái trong miền.
        gx.expectations.ExpectColumnValuesToBeInSet(column="amount_is_integer", value_set=[True]),
        gx.expectations.ExpectColumnValuesToNotBeNull(column="amount_vnd"),
        gx.expectations.ExpectColumnValuesToBeBetween(column="amount_vnd", min_value=0),
        gx.expectations.ExpectColumnValuesToNotBeNull(column="status"),
        gx.expectations.ExpectColumnValuesToBeInSet(column="status", value_set=list(STATUSES)),
        # Q05 uniqueness: khóa ghép (order_id, source_seq) không lặp.
        gx.expectations.ExpectCompoundColumnsToBeUnique(column_list=["order_id", "source_seq"]),
    ):
        suite.add_expectation(expectation)
    validation = context.validation_definitions.add(
        gx.ValidationDefinition(name="orders_q03_q05", data=batch, suite=suite))
    checkpoint = context.checkpoints.add(
        gx.Checkpoint(name="orders_q03_q05", validation_definitions=[validation]))
    return bool(checkpoint.run(batch_parameters={"dataframe": frame}).success)
