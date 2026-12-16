"""業務邏輯層：任務管理的核心服務"""

from __future__ import annotations

from datetime import date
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
    validate_due_state,
    validate_priority,
    validate_sort_by,
    validate_sort_order,
    validate_state_transition,
    validate_title,
    validate_user_id,
)


class _Reverse:
    """包裝器，使 sorted() 在字串比較時呈現降冪。

    僅用於 sort_order="desc" 時的主排序鍵；tie-breaker（task.id）仍維持升冪，
    因為它排在 _Reverse 之後，直接比較字串。
    """

    __slots__ = ("value",)

    def __init__(self, value: str) -> None:
        self.value = value

    def __lt__(self, other: "_Reverse") -> bool:
        return self.value > other.value

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, _Reverse):
            return NotImplemented
        return self.value == other.value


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
        keyword: str | None = None,
        due_status: str | None = None,
        as_of: str | None = None,
        sort_by: str | None = None,
        sort_order: str | None = None,
    ) -> list[Task]:
        """列出任務，支援多條件 AND 交集篩選與到期日分類。

        參數：
            status: 狀態篩選（todo/in_progress/done/archived），未指定不設限。
            priority: 優先順序篩選（low/medium/high），未指定不設限。
            keyword: 關鍵字，不區分大小寫比對 title 與 description，未指定不設限。
            due_status: 到期日狀態篩選（none/overdue/today/upcoming），未指定不設限。
            as_of: 固定基準日（YYYY-MM-DD），未傳入時使用系統當日。
            include_archived: 是否包含封存任務。未指定 status 時預設排除 archived。
            sort_by: 排序欄位（due/priority/created/updated），未指定不排序。
            sort_order: 排序方向（asc/desc），未指定預設 asc。
        """
        # 驗證可選篩選參數；非法輸入拋出 InvalidInputError
        if status is not None:
            from taskflow.validators import validate_status

            validate_status(status)
        if priority is not None:
            validate_priority(priority)
        if keyword is not None and not isinstance(keyword, str):
            raise InvalidInputError("關鍵字必須是文字")
        if due_status is not None:
            validate_due_state(due_status)

        # 驗證排序參數；非法輸入拋出 InvalidInputError
        if sort_by is not None:
            validate_sort_by(sort_by)
        if sort_order is not None:
            validate_sort_order(sort_order)

        # 解析基準日；未傳入時使用系統當日，查詢唯讀不改寫資料
        baseline = self._resolve_as_of(as_of)

        tasks = self._repo.list_all()

        # 封存隔離：未指定 status 時預設排除 archived；
        # 明確指定 status（含 archived）時依條件納入。
        if not include_archived and status is None:
            tasks = [t for t in tasks if t.status != "archived"]

        # 多條件 AND 交集篩選
        if status is not None:
            tasks = [t for t in tasks if t.status == status]
        if priority is not None:
            tasks = [t for t in tasks if t.priority == priority]
        if keyword is not None:
            kw = keyword.strip().lower()
            if kw:
                tasks = [
                    t
                    for t in tasks
                    if kw in t.title.lower() or kw in (t.description or "").lower()
                ]
        if due_status is not None:
            tasks = [
                t
                for t in tasks
                if self._classify_due_status(t, baseline) == due_status
            ]

        # 排序：僅在 sort_by 指定時執行，不修改原始列表或 Task 欄位
        if sort_by is not None:
            order = sort_order if sort_order is not None else "asc"
            tasks = self._sort_tasks(tasks, sort_by, order)

        return tasks

    def _resolve_as_of(self, as_of: str | None) -> date:
        """解析基準日；未傳入時回傳系統當日，查詢唯讀不改寫資料。"""
        if as_of is None:
            return date.today()
        validate_due_date(as_of)
        return date.fromisoformat(as_of)

    def _classify_due_status(self, task: Task, as_of: date) -> str:
        """將任務依到期日與基準日分類為 none/overdue/today/upcoming。

        - none: due_date 為 None
        - overdue: due_date < as_of
        - today: due_date == as_of
        - upcoming: due_date > as_of（不設天數視窗上限）
        """
        if task.due_date is None or task.due_date == "":
            return "none"
        due = date.fromisoformat(task.due_date)
        if due < as_of:
            return "overdue"
        if due == as_of:
            return "today"
        return "upcoming"

    def _sort_tasks(self, tasks: list[Task], sort_by: str, sort_order: str) -> list[Task]:
        """穩定排序任務列表，不修改原始列表或 Task 欄位。

        排序規則：
            - 空值（due_date/priority 為 None 或空字串）一律置後（asc 與 desc 皆同）。
            - 主排序鍵相同時，以 task.id 升冪作為 tie-breaker。
            - 使用 sorted() 回傳新列表，原列表不變。
        """
        PRIORITY_RANK = {"low": 0, "medium": 1, "high": 2}
        reverse = sort_order == "desc"

        def _key(task: Task):
            if sort_by == "due":
                value = task.due_date
                if value is None or value == "":
                    primary = (1, "")
                else:
                    primary = (0, _Reverse(value) if reverse else value)
            elif sort_by == "priority":
                value = task.priority
                if value is None or value == "":
                    primary = (1, 0)
                else:
                    rank = PRIORITY_RANK.get(value, 0)
                    primary = (0, -rank if reverse else rank)
            elif sort_by == "created":
                value = task.created_at
                if value is None or value == "":
                    primary = (1, "")
                else:
                    primary = (0, _Reverse(value) if reverse else value)
            elif sort_by == "updated":
                value = task.updated_at
                if value is None or value == "":
                    primary = (1, "")
                else:
                    primary = (0, _Reverse(value) if reverse else value)
            else:
                primary = (0, "")

            # tie-breaker：task.id 升冪（不隨 sort_order 改變）
            return primary + (task.id,)

        return sorted(tasks, key=_key)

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