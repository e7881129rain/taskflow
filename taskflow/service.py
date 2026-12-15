｀｀"""業務邏輯層：任務管理的核心服務"""

from __future__ import annotations

from typing import Any

from taskflow.exceptions import (
    InvalidInputError,
    InvalidStateTransitionError,
    TaskNotFoundError,
)
from taskflow.models import Task
from taskflow.repository import TaskRepository
from taskflow.validators import (
    validate_description,
    validate_due_date,
    validate_priority,
    validate_state_transition,
    validate_title,
    validate_user_id,
)


class TaskService:
    """任務業務邏輯：新增、列表/篩選、切換狀態、編輯、刪除"""

    READ_ONLY_FIELDS = {"id", "created_at"}

    def __init__(self, repository: TaskRepository) -> None:
        self._repo = repository

    # ---- 新增 ----

    def create_task(
        self,
        title: str,
        description: str = "",
        priority: str = "medium",
        due_date: str | None = None,
        owner_id: str = "",
        assignee_id: str | None = None,
    ) -> Task:
        validated_title = validate_title(title)
        validated_description = validate_description(description)
        validated_priority = validate_priority(priority)
        validated_due_date = validate_due_date(due_date)
        validated_owner_id = validate_user_id(owner_id)
        validated_assignee_id = validate_user_id(assignee_id)

        task = Task(
            title=validated_title,
            description=validated_description or "",
            status="todo",
            priority=validated_priority,
            owner_id=validated_owner_id or "",
            assignee_id=validated_assignee_id or "",
            due_date=validated_due_date,
        )
        return self._repo.add(task)

    # ---- 顯示 / 篩選 ----

    def list_tasks(
        self,
        status: str | None = None,
        priority: str | None = None,
        include_archived: bool = False,
    ) -> list[Task]:
        tasks = self._repo.list_all()
        if not include_archived:
            tasks = [t for t in tasks if t.status != "archived"]
        if status:
            from taskflow.validators import validate_status

            validate_status(status)
            tasks = [t for t in tasks if t.status == status]
        if priority:
            validate_priority(priority)
            tasks = [t for t in tasks if t.priority == priority]
        return tasks

    def get_statistics(self) -> dict[str, Any]:
        """回傳統計資料；total 為 0 時完成率回傳 0.0，避免 NaN"""
        all_tasks = self._repo.list_all()
        tasks = [t for t in all_tasks if t.status != "archived"]
        total = len(tasks)
        done = sum(1 for t in tasks if t.status == "done")
        in_progress = sum(1 for t in tasks if t.status == "in_progress")
        todo = sum(1 for t in tasks if t.status == "todo")
        completion_rate = (done / total * 100) if total > 0 else 0.0
        return {
            "total": total,
            "todo": todo,
            "in_progress": in_progress,
            "done": done,
            "archived": sum(1 for t in all_tasks if t.status == "archived"),
            "completion_rate": round(completion_rate, 2),
        }

    # ---- 切換完成 / 狀態 ----

    def toggle_status(self, task_id: str) -> Task:
        """在 todo ↔ in_progress ↔ done 間切換；done 可封存為 archived"""
        with self._repo.transaction():
            task = self._find_task(task_id)
            current = task.status
            if current == "todo":
                next_status = "in_progress"
            elif current == "in_progress":
                next_status = "done"
            elif current == "done":
                next_status = "archived"
            elif current == "archived":
                # archived 單向封存，不可回復
                raise InvalidStateTransitionError(
                    "已封存的任務不可恢復，archived 為單向狀態"
                )
            else:
                raise InvalidStateTransitionError(f"未知狀態：{current}")

            validate_state_transition(current, next_status)
            task.status = next_status
            task.touch()
            return self._repo.update(task)

    def set_status(self, task_id: str, to_status: str) -> Task:
        """直接設定狀態，嚴格遵守狀態機"""
        with self._repo.transaction():
            task = self._find_task(task_id)
            current = task.status
            validate_state_transition(current, to_status)
            task.status = to_status
            task.touch()
            return self._repo.update(task)

    # ---- 編輯 ----

    def update_task(
        self,
        task_id: str,
        title: str | None = None,
        description: str | None = None,
        priority: str | None = None,
        due_date: str | None = None,
        assignee_id: str | None = None,
        clear_due_date: bool = False,
    ) -> Task:
        """編輯任務；id 與 created_at 唯讀，updated_at 由系統自動更新"""
        if clear_due_date and due_date is not None:
            raise InvalidInputError("不可同時指定新到期日與清除到期日")

        with self._repo.transaction():
            task = self._find_task(task_id)

            if title is not None:
                task.title = validate_title(title)
            if description is not None:
                task.description = validate_description(description) or ""
            if priority is not None:
                task.priority = validate_priority(priority)
            if clear_due_date:
                task.due_date = None
            elif due_date is not None:
                task.due_date = validate_due_date(due_date)
            if assignee_id is not None:
                task.assignee_id = validate_user_id(assignee_id) or ""

            # 系統欄位唯讀：id、created_at 不予變更；updated_at 自動更新
            task.touch()
            return self._repo.update(task)

    # ---- 刪除 ----

    def soft_delete(self, task_id: str) -> Task:
        """軟刪除：將任務標記為 archived（預設安全移除方式）"""
        with self._repo.transaction():
            task = self._find_task(task_id)
            if task.status == "archived":
                raise InvalidStateTransitionError(f"任務已封存，無法重複封存：{task_id}")
            validate_state_transition(task.status, "archived")
            task.status = "archived"
            task.touch()
            return self._repo.update(task)

    def hard_delete(self, task_id: str, confirm: bool = False) -> bool:
        """硬刪除：從儲存中完全移除；必須加入 confirm=True"""
        if not confirm:
            raise InvalidInputError("刪除需確認，請使用 --confirm 旗標")
        return self._repo.delete(task_id)

    # ---- 內部輔助 ----

    def _find_task(self, task_id: str) -> Task:
        task = self._repo.get_by_id(task_id)
        if task is None:
            raise TaskNotFoundError(f"找不到任務：{task_id}")
        return task