"""測試業務邏輯層 TaskService"""

import os
import tempfile
import unittest
from unittest.mock import patch

from taskflow.exceptions import (
    InvalidInputError,
    InvalidStateTransitionError,
    TaskNotFoundError,
)
from taskflow.repository import JsonTaskRepository
from taskflow.service import TaskService


class _TempRepo:
    """建立臨時 JSON 檔案的 Repository，測試後自動清除"""

    def __init__(self):
        self._fd, self._path = tempfile.mkstemp(suffix=".json")
        os.close(self._fd)
        # 寫入空陣列確保檔案存在
        with open(self._path, "w", encoding="utf-8") as f:
            f.write("[]")

    @property
    def repo(self):
        return JsonTaskRepository(self._path)

    def cleanup(self):
        for path in (self._path, self._path + ".lock"):
            try:
                os.remove(path)
            except OSError:
                pass


class TestTaskService(unittest.TestCase):
    def setUp(self):
        self._tmp = _TempRepo()
        self.service = TaskService(self._tmp.repo)

    def tearDown(self):
        self._tmp.cleanup()

    def test_create_task(self):
        task = self.service.create_task("買牛奶", priority="high")
        self.assertEqual(task.title, "買牛奶")
        self.assertEqual(task.status, "todo")
        self.assertEqual(task.priority, "high")
        self.assertIsNotNone(task.id)

    def test_create_task_empty_title_raises(self):
        with self.assertRaises(InvalidInputError):
            self.service.create_task("")

    def test_create_task_whitespace_title_raises(self):
        with self.assertRaises(InvalidInputError):
            self.service.create_task("   ")

    def test_list_tasks_excludes_archived_by_default(self):
        self.service.create_task("A")
        self.service.create_task("B")
        t = self.service.create_task("C")
        self.service.soft_delete(t.id)
        tasks = self.service.list_tasks()
        self.assertEqual(len(tasks), 2)

    def test_list_tasks_include_archived(self):
        self.service.create_task("A")
        t = self.service.create_task("B")
        self.service.soft_delete(t.id)
        tasks = self.service.list_tasks(include_archived=True)
        self.assertEqual(len(tasks), 2)

    def test_list_tasks_filter_by_status(self):
        self.service.create_task("A")
        t = self.service.create_task("B")
        self.service.toggle_status(t.id)  # todo -> in_progress
        todos = self.service.list_tasks(status="todo")
        self.assertEqual(len(todos), 1)
        in_progress = self.service.list_tasks(status="in_progress")
        self.assertEqual(len(in_progress), 1)

    def test_toggle_status_todo_to_in_progress(self):
        task = self.service.create_task("Toggle 測試")
        updated = self.service.toggle_status(task.id)
        self.assertEqual(updated.status, "in_progress")

    def test_toggle_status_in_progress_to_done(self):
        task = self.service.create_task("Toggle 測試")
        self.service.toggle_status(task.id)
        updated = self.service.toggle_status(task.id)
        self.assertEqual(updated.status, "done")

    def test_toggle_status_done_to_archived(self):
        task = self.service.create_task("Toggle 測試")
        self.service.toggle_status(task.id)
        self.service.toggle_status(task.id)
        updated = self.service.toggle_status(task.id)
        self.assertEqual(updated.status, "archived")

    def test_toggle_archived_raises(self):
        task = self.service.create_task("Toggle 測試")
        self.service.toggle_status(task.id)
        self.service.toggle_status(task.id)
        self.service.toggle_status(task.id)  # now archived
        with self.assertRaises(InvalidStateTransitionError):
            self.service.toggle_status(task.id)

    def test_set_status_invalid_transition_raises(self):
        task = self.service.create_task("Status 測試")
        with self.assertRaises(InvalidStateTransitionError):
            self.service.set_status(task.id, "todo")  # done -> todo 不合法

    def test_update_task_changes_fields(self):
        task = self.service.create_task("原標題", description="原描述")
        original_created = task.created_at
        original_id = task.id
        updated = self.service.update_task(
            task.id, title="新標題", description="新描述", priority="low"
        )
        self.assertEqual(updated.title, "新標題")
        self.assertEqual(updated.description, "新描述")
        self.assertEqual(updated.priority, "low")
        self.assertEqual(updated.id, original_id)
        self.assertEqual(updated.created_at, original_created)
        self.assertNotEqual(updated.updated_at, task.updated_at)

    def test_update_task_can_clear_due_date(self):
        task = self.service.create_task("設定到期日", due_date="2025-12-31")

        updated = self.service.update_task(task.id, clear_due_date=True)

        self.assertIsNone(updated.due_date)

    def test_update_task_rejects_due_date_and_clear_together(self):
        task = self.service.create_task("設定到期日", due_date="2025-12-31")

        with self.assertRaises(InvalidInputError):
            self.service.update_task(
                task.id, due_date="2026-01-01", clear_due_date=True
            )

    def test_update_nonexistent_task_raises(self):
        with self.assertRaises(TaskNotFoundError):
            self.service.update_task("nonexistent-id", title="X")

    def test_soft_delete_marks_archived(self):
        task = self.service.create_task("軟刪除測試")
        self.service.soft_delete(task.id)
        tasks = self.service.list_tasks(include_archived=True)
        archived = [t for t in tasks if t.id == task.id]
        self.assertEqual(len(archived), 1)
        self.assertEqual(archived[0].status, "archived")

    def test_hard_delete_without_confirm_raises(self):
        task = self.service.create_task("硬刪除測試")
        with self.assertRaises(InvalidInputError):
            self.service.hard_delete(task.id, confirm=False)

    def test_hard_delete_with_confirm_removes(self):
        task = self.service.create_task("硬刪除測試")
        ok = self.service.hard_delete(task.id, confirm=True)
        self.assertTrue(ok)
        self.assertIsNone(self.service._repo.get_by_id(task.id))

    def test_statistics_empty(self):
        stats = self.service.get_statistics()
        self.assertEqual(stats["total"], 0)
        self.assertEqual(stats["completion_rate"], 0.0)

    def test_statistics_with_tasks(self):
        self.service.create_task("A")
        self.service.create_task("B")
        t = self.service.create_task("C")
        self.service.toggle_status(t.id)  # in_progress
        self.service.toggle_status(t.id)  # done
        stats = self.service.get_statistics()
        self.assertEqual(stats["total"], 3)
        self.assertEqual(stats["todo"], 2)
        self.assertEqual(stats["done"], 1)
        self.assertEqual(stats["completion_rate"], 33.33)

    def test_completion_rate_zero_when_no_tasks(self):
        # 確保不會出現 NaN 或除以零
        stats = self.service.get_statistics()
        self.assertEqual(stats["completion_rate"], 0.0)
        self.assertGreaterEqual(stats["completion_rate"], 0)
        self.assertLessEqual(stats["completion_rate"], 100)

    def test_soft_delete_already_archived_raises_invalid_state_transition(self):
        # 已 archived 的任務再 soft_delete 應拋 InvalidStateTransitionError（非 TaskNotFoundError）
        task = self.service.create_task("重複封存測試")
        self.service.soft_delete(task.id)
        with self.assertRaises(InvalidStateTransitionError):
            self.service.soft_delete(task.id)

    def test_get_statistics_calls_list_all_once(self):
        # get_statistics 應只呼叫一次 list_all
        self.service.create_task("A")
        self.service.create_task("B")
        with patch.object(self.service._repo, "list_all", wraps=self.service._repo.list_all) as mock_list:
            self.service.get_statistics()
            mock_list.assert_called_once()