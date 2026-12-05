from lib.types import BatchAction, RuleResult, RuleSpec

ACTION_ORDER = {"PASS": 0, "WARN": 1, "QUARANTINE": 2, "HOLD": 3}


def summarize_rule(rule: RuleSpec, eligible_count: int, bad_ids: list[str]) -> RuleResult:
    """Nhận đặc tả rule, số đơn vị đủ điều kiện và danh sách ID lỗi có thể lặp.
    Trả RuleResult có ID chuẩn hóa, tỷ lệ đạt, outcome, severity và action.
    Mẫu số 0 cho NO_DATA và tỷ lệ None. Báo lỗi nếu số ID lỗi phân biệt vượt mẫu số.
    """
    bad = sorted(set(bad_ids))
    if len(bad) > eligible_count:
        raise ValueError(f"{rule.rule_id}: {len(bad)} ID lỗi vượt mẫu số {eligible_count}")
    if eligible_count == 0:
        action = "WARN" if rule.severity == "WARN" else "HOLD"
        return RuleResult(rule.rule_id, 0, bad, None, "NO_DATA", rule.severity, action)
    good = eligible_count - len(bad)
    # So ngưỡng bằng nhân chéo số nguyên để không lệch ở đúng biên (19/20 = 95%).
    passed = good * 100 >= rule.threshold * eligible_count
    return RuleResult(rule.rule_id, eligible_count, bad, good / eligible_count,
                      "PASS" if passed else "FAIL", rule.severity,
                      "PASS" if passed else rule.action)


def decide_action(results: list[RuleResult]) -> BatchAction:
    """Trả BatchAction nghiêm trọng nhất (PASS < WARN < QUARANTINE < HOLD); rỗng trả PASS."""
    return max((r.action for r in results), key=ACTION_ORDER.__getitem__, default="PASS")
