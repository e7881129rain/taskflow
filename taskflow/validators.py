"""輸入驗證與防呆規則"""

from __future__ import annotations

import re
from datetime import date

from taskflow.exceptions import InvalidInputError, InvalidStateTransitionError

TITLE_MAX_LENGTH = 100
DESCRIPTION_MAX_LENGTH = 1000
VALID_STATUSES = {"todo", "in_progress", "done", "archived"}
VALID_PRIORITIES = {"low", "medium", "high"}
VALID_DUE_STATUSES = {"overdue", "today", "upcoming", "none"}
VALID_SORT_FIELDS = {"due", "priority", "created", "updated"}
VALID_SORT_DIRECTIONS = {"asc", "desc"}

# 允許的狀態流轉：來源 -> 允許的目標集合
ALLOWED_TRANSITIONS = {
    "todo": {"in_progress", "done", "archived"},
    "in_progress": {"todo", "done", "archived"},
    "done": {"in_progress", "archived"},
    "archived": set(),  # 單向封存，不可回復
}


def validate_title(title: str) -> str:
    """驗證任務標題：不可空白，長度 1~100 字元"""
    if title is None:
        raise InvalidInputError("任務標題不可為空")
    stripped = title.strip()
    if not stripped:
        raise InvalidInputError("任務標題不可為空")
    if len(stripped) > TITLE_MAX_LENGTH:
        raise InvalidInputError(f"任務標題過長，最多 {TITLE_MAX_LENGTH} 字元")
    return stripped


def validate_description(description: str | None) -> str | None:
    """驗證任務描述：可空，最大 1000 字元"""
    if description is None:
        return None
    stripped = description.strip()
    if not stripped:
        return None
    if len(stripped) > DESCRIPTION_MAX_LENGTH:
        raise InvalidInputError(f"任務描述過長，最多 {DESCRIPTION_MAX_LENGTH} 字元")
    return stripped


def validate_status(value: str) -> str:
    """驗證狀態欄位"""
    if not isinstance(value, str) or value not in VALID_STATUSES:
        raise InvalidInputError(f"無效狀態：{value}，合法值為 {sorted(VALID_STATUSES)}")
    return value


def validate_priority(value: str) -> str:
    """驗證優先級欄位"""
    if not isinstance(value, str) or value not in VALID_PRIORITIES:
        raise InvalidInputError(f"無效優先級：{value}，合法值為 {sorted(VALID_PRIORITIES)}")
    return value


def validate_due_date(value: str | None) -> str | None:
    """驗證到期日：ISO 8601 格式 YYYY-MM-DD，可空"""
    if value is None:
        return None
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise InvalidInputError(f"無效到期日格式：{value}，請使用 YYYY-MM-DD")
    try:
        date.fromisoformat(value)
    except (ValueError, TypeError):
        raise InvalidInputError(f"無效到期日格式：{value}，請使用 YYYY-MM-DD")
    return value


def validate_state_transition(from_status: str, to_status: str) -> None:
    """驗證狀態流轉是否合法；archived 為單向封存，不可回復"""
    if from_status not in ALLOWED_TRANSITIONS:
        raise InvalidStateTransitionError(f"未知的來源狀態：{from_status}")
    if to_status not in ALLOWED_TRANSITIONS[from_status]:
        raise InvalidStateTransitionError(
            f"非法狀態流轉：{from_status} → {to_status}。"
            f"從 {from_status} 只能轉換為 {sorted(ALLOWED_TRANSITIONS[from_status]) or '（無，單向封存）'}"
        )


def validate_user_id(value: str | None) -> str | None:
    """驗證使用者 ID 欄位：可空，非空字串"""
    if value is None:
        return None
    stripped = str(value).strip()
    if not stripped:
        return None
    return stripped


def validate_due_state(value: str) -> str:
    """驗證到期日狀態：僅接受 overdue、today、upcoming、none（小寫）。

    非字串、空白、大小寫不同或未知字串皆拋出 InvalidInputError。
    不會自動修飾輸入，帶空白或不可見字元的字串皆會被拒絕。
    """
    if not isinstance(value, str):
        raise InvalidInputError(f"無效到期日狀態：{value}，合法值為 {sorted(VALID_DUE_STATUSES)}")
    if not value:
        raise InvalidInputError(f"無效到期日狀態：{value}，合法值為 {sorted(VALID_DUE_STATUSES)}")
    if value not in VALID_DUE_STATUSES:
        raise InvalidInputError(f"無效到期日狀態：{value}，合法值為 {sorted(VALID_DUE_STATUSES)}")
    return value


def validate_sort_by(value: str) -> str:
    """驗證排序欄位：僅接受 due、priority、created、updated。

    非字串、空白、大小寫不同或未知字串皆拋出 InvalidInputError。
    不會自動修飾輸入，帶空白或不可見字元的字串皆會被拒絕。
    """
    if not isinstance(value, str):
        raise InvalidInputError(f"無效排序欄位：{value}，合法值為 {sorted(VALID_SORT_FIELDS)}")
    if not value:
        raise InvalidInputError(f"無效排序欄位：{value}，合法值為 {sorted(VALID_SORT_FIELDS)}")
    if value not in VALID_SORT_FIELDS:
        raise InvalidInputError(f"無效排序欄位：{value}，合法值為 {sorted(VALID_SORT_FIELDS)}")
    return value


def validate_sort_order(value: str) -> str:
    """驗證排序方向：僅接受 asc、desc。

    非字串、空白、大小寫不同或未知字串皆拋出 InvalidInputError。
    不會自動修飾輸入，帶空白或不可見字元的字串皆會被拒絕。
    """
    if not isinstance(value, str):
        raise InvalidInputError(f"無效排序方向：{value}，合法值為 {sorted(VALID_SORT_DIRECTIONS)}")
    if not value:
        raise InvalidInputError(f"無效排序方向：{value}，合法值為 {sorted(VALID_SORT_DIRECTIONS)}")
    if value not in VALID_SORT_DIRECTIONS:
        raise InvalidInputError(f"無效排序方向：{value}，合法值為 {sorted(VALID_SORT_DIRECTIONS)}")
    return value