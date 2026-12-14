"""TaskFlow 資料模型"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone


def _now_iso() -> str:
    """回傳目前 UTC 時間的 ISO 8601 字串"""
    return datetime.now(timezone.utc).isoformat()


def _generate_id() -> str:
    """產生唯一任務 ID"""
    return uuid.uuid4().hex


@dataclass
class Task:
    """任務實體"""

    title: str
    description: str = ""
    status: str = "todo"
    priority: str = "medium"
    owner_id: str = ""
    assignee_id: str = ""
    due_date: str | None = None
    id: str = field(default_factory=_generate_id)
    created_at: str = field(default_factory=_now_iso)
    updated_at: str = field(default_factory=_now_iso)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Task":
        # 僅允許已知欄位，防止惡意或遺失欄位覆寫系統欄位
        known = {
            "id", "title", "description", "status", "priority",
            "owner_id", "assignee_id", "due_date",
            "created_at", "updated_at",
        }
        filtered = {k: v for k, v in data.items() if k in known}
        return cls(**filtered)

    def touch(self) -> None:
        """更新最後修改時間"""
        self.updated_at = _now_iso()


@dataclass
class User:
    """使用者實體（v1 單用戶，預留多用戶擴充介面）"""

    id: str
    email: str
    name: str
    role: str = "member"