"""資料存取層：Repository 介面與 JSON 實作"""

from __future__ import annotations

from abc import ABC, abstractmethod
from contextlib import contextmanager
from typing import Any, Iterator

from taskflow.exceptions import InvalidInputError, StorageError
from taskflow.models import Task
from taskflow.storage import JsonStorage
from taskflow.validators import validate_due_date


class TaskRepository(ABC):
    """任務資料存取介面"""

    @contextmanager
    def transaction(self) -> Iterator[None]:
        """提供讀取—修改—寫回的交易範圍；具體 Repository 可覆寫。"""
        yield

    @abstractmethod
    def list_all(self) -> list[Task]:
        ...

    @abstractmethod
    def get_by_id(self, task_id: str) -> Task | None:
        ...

    @abstractmethod
    def add(self, task: Task) -> Task:
        ...

    @abstractmethod
    def update(self, task: Task) -> Task:
        ...

    @abstractmethod
    def delete(self, task_id: str) -> bool:
        ...

    @abstractmethod
    def save_all(self, tasks: list[Task]) -> None:
        ...


class JsonTaskRepository(TaskRepository):
    """以 JSON 檔案實作的任務 Repository"""

    def __init__(self, filepath: str) -> None:
        self._storage = JsonStorage(filepath)

    @contextmanager
    def transaction(self) -> Iterator[None]:
        with self._storage.locked():
            yield

    def _load(self) -> list[Task]:
        raw = self._storage.read()
        for index, item in enumerate(raw):
            try:
                validate_due_date(item.get("due_date"))
            except InvalidInputError as exc:
                raise StorageError(
                    f"儲存檔案格式錯誤：第 {index + 1} 筆任務的到期日無效"
                ) from exc
        return [Task.from_dict(item) for item in raw]

    def _persist(self, tasks: list[Task]) -> None:
        self._storage.write([t.to_dict() for t in tasks])

    def list_all(self) -> list[Task]:
        return self._load()

    def get_by_id(self, task_id: str) -> Task | None:
        for task in self._load():
            if task.id == task_id:
                return task
        return None

    def add(self, task: Task) -> Task:
        with self.transaction():
            tasks = self._load()
            # 防止重複 ID（極低機率，但防禦性程式設計）
            if any(t.id == task.id for t in tasks):
                task.id = task.id + "_dup"  # 極簡處理，實務上 uuid 幾乎不會重複
            tasks.append(task)
            self._persist(tasks)
            return task

    def update(self, task: Task) -> Task:
        with self.transaction():
            tasks = self._load()
            for idx, existing in enumerate(tasks):
                if existing.id == task.id:
                    tasks[idx] = task
                    self._persist(tasks)
                    return task
            raise KeyError(f"Task not found: {task.id}")

    def delete(self, task_id: str) -> bool:
        with self.transaction():
            tasks = self._load()
            for idx, existing in enumerate(tasks):
                if existing.id == task_id:
                    tasks.pop(idx)
                    self._persist(tasks)
                    return True
            return False

    def save_all(self, tasks: list[Task]) -> None:
        with self.transaction():
            self._persist(tasks)