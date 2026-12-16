"""測試 Unit 2：固定基準日到期日分類與多條件篩選"""

import os
import tempfile
import unittest
from datetime import date, timedelta

from taskflow.exceptions import InvalidInputError
from taskflow.repository import JsonTaskRepository
from taskflow.service import TaskService


class _TempRepo:
    """建立臨時 JSON 檔案的 Repository，測試後自動清除"""

    def __init__(self):
        self._fd, self._path = tempfile.mkstemp(suffix=".json")
        os.close(self._fd)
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


class TestUnit2DueStatus(unittest.TestCase):
    """固定基準日到期日分類與多條件篩選測試"""

    def setUp(self):
        self._tmp = _TempRepo()
        self.service = TaskService(self._tmp.repo)
        self.as_of = "2026-12-15"

        self.t_none = self.service.create_task("無到期日", due_date=None)
        self.t_overdue = self.service.create_task("已過期", due_date="2026-12-14")
        self.t_today = self.service.create_task("今天到期", due_date="2026-12-15")
        self.t_upcoming = self.service.create_task("未來到期", due_date="2026-12-16")

    def tearDown(self):
        self._tmp.cleanup()

    def _set_stored_field_empty(self, task_id: str, field: str) -> None:
        """直接將儲存檔案中指定任務的欄位設為空字串（模擬空值狀態）。"""
        import json

        with open(self._tmp._path, "r+", encoding="utf-8") as f:
            records = json.load(f)
            for rec in records:
                if rec.get("id") == task_id:
                    rec[field] = ""
            f.seek(0)
            json.dump(records, f)
            f.truncate()

    # ---- 四種到期日狀態分類 ----

    def test_classify_none_when_no_due_date(self):
        tasks = self.service.list_tasks(due_status="none", as_of=self.as_of)
        ids = {t.id for t in tasks}
        self.assertIn(self.t_none.id, ids)
        self.assertNotIn(self.t_overdue.id, ids)
        self.assertNotIn(self.t_today.id, ids)
        self.assertNotIn(self.t_upcoming.id, ids)

    def test_classify_due_date_empty_string_as_none(self):
        t_empty = self.service.create_task("due_date 空字串")
        self._set_stored_field_empty(t_empty.id, "due_date")

        tasks = self.service.list_tasks(due_status="none", as_of=self.as_of)
        ids = {t.id for t in tasks}
        self.assertIn(t_empty.id, ids)

    def test_classify_overdue(self):
        tasks = self.service.list_tasks(due_status="overdue", as_of=self.as_of)
        ids = {t.id for t in tasks}
        self.assertIn(self.t_overdue.id, ids)
        self.assertNotIn(self.t_none.id, ids)
        self.assertNotIn(self.t_today.id, ids)
        self.assertNotIn(self.t_upcoming.id, ids)

    def test_classify_today(self):
        tasks = self.service.list_tasks(due_status="today", as_of=self.as_of)
        ids = {t.id for t in tasks}
        self.assertIn(self.t_today.id, ids)
        self.assertNotIn(self.t_none.id, ids)
        self.assertNotIn(self.t_overdue.id, ids)
        self.assertNotIn(self.t_upcoming.id, ids)

    def test_classify_upcoming(self):
        tasks = self.service.list_tasks(due_status="upcoming", as_of=self.as_of)
        ids = {t.id for t in tasks}
        self.assertIn(self.t_upcoming.id, ids)
        self.assertNotIn(self.t_none.id, ids)
        self.assertNotIn(self.t_overdue.id, ids)
        self.assertNotIn(self.t_today.id, ids)

    # ---- 固定基準日：as_of 未傳入時使用系統當日 ----

    def test_as_of_defaults_to_system_today(self):
        today_iso = date.today().isoformat()
        t_due_today = self.service.create_task(
            "今天到期（預設基準日）", due_date=today_iso
        )
        t_overdue = self.service.create_task(
            "已過期（預設基準日）", due_date="2020-01-01"
        )

        # 不傳入 as_of，應以系統當日作為基準日；不污染全域狀態
        tasks = self.service.list_tasks(due_status="today")
        ids = {task.id for task in tasks}
        self.assertIn(t_due_today.id, ids)
        self.assertNotIn(t_overdue.id, ids)

    def test_as_of_invalid_format_raises(self):
        with self.assertRaises(InvalidInputError):
            self.service.list_tasks(due_status="overdue", as_of="not-a-date")

    def test_as_of_wrong_format_raises(self):
        with self.assertRaises(InvalidInputError):
            self.service.list_tasks(due_status="overdue", as_of="15-12-2026")

    def test_as_of_impossible_calendar_date_raises(self):
        with self.assertRaises(InvalidInputError):
            self.service.list_tasks(due_status="today", as_of="2026-02-30")

    def test_as_of_boundary_today_is_not_overdue(self):
        overdue_tasks = self.service.list_tasks(due_status="overdue", as_of=self.as_of)
        today_tasks = self.service.list_tasks(due_status="today", as_of=self.as_of)
        self.assertNotIn(self.t_today.id, {t.id for t in overdue_tasks})
        self.assertIn(self.t_today.id, {t.id for t in today_tasks})

    def test_as_of_one_day_before_is_overdue(self):
        tasks = self.service.list_tasks(due_status="overdue", as_of=self.as_of)
        ids = {t.id for t in tasks}
        self.assertIn(self.t_overdue.id, ids)

    # ---- 多條件 AND 交集篩選 ----

    def test_filter_by_status_and_priority_and_due_status(self):
        matching = self.service.create_task(
            "重要今天任務", priority="high", due_date=self.as_of
        )
        self.service.create_task("錯優先級", priority="low", due_date=self.as_of)
        wrong_status = self.service.create_task(
            "錯狀態", priority="high", due_date=self.as_of
        )
        self.service.set_status(wrong_status.id, "done")
        self.service.create_task("錯到期日", priority="high", due_date="2026-12-16")

        tasks = self.service.list_tasks(
            status="todo",
            priority="high",
            due_status="today",
            as_of=self.as_of,
        )
        ids = {task.id for task in tasks}
        self.assertEqual(ids, {matching.id})

    def test_filter_and_all_conditions_must_match(self):
        matching = self.service.create_task("待辦今天任務", due_date=self.as_of)
        wrong_status = self.service.create_task("已完成今天任務", due_date=self.as_of)
        self.service.set_status(wrong_status.id, "done")
        self.service.create_task("待辦明天任務", due_date="2026-12-16")

        tasks = self.service.list_tasks(
            status="todo",
            due_status="today",
            as_of=self.as_of,
        )
        self.assertEqual(
            {task.id for task in tasks}, {matching.id, self.t_today.id}
        )

    def test_filter_by_keyword_title(self):
        self.service.create_task("買牛奶", due_date=self.as_of)
        self.service.create_task("整理文件", due_date=self.as_of)

        tasks = self.service.list_tasks(keyword="牛奶", as_of=self.as_of)
        self.assertEqual(len(tasks), 1)
        self.assertEqual(tasks[0].title, "買牛奶")

    def test_filter_by_keyword_case_insensitive(self):
        self.service.create_task("Buy Milk", due_date=self.as_of)
        tasks = self.service.list_tasks(keyword="milk", as_of=self.as_of)
        self.assertEqual(len(tasks), 1)

    def test_filter_by_keyword_description(self):
        self.service.create_task("任務 A", description="需要檢查報表", due_date=self.as_of)
        tasks = self.service.list_tasks(keyword="報表", as_of=self.as_of)
        self.assertEqual(len(tasks), 1)

    def test_filter_keyword_and_due_status_and(self):
        self.service.create_task("關鍵字任務", description="desc", due_date=self.as_of)
        self.service.create_task("其他任務", due_date=self.as_of)
        self.service.create_task("關鍵字過期任務", due_date="2026-12-14")

        tasks = self.service.list_tasks(keyword="關鍵字", due_status="today", as_of=self.as_of)
        self.assertEqual(len(tasks), 1)
        self.assertEqual(tasks[0].title, "關鍵字任務")

    # ---- archived 預設排除 ----

    def test_archived_excluded_by_default(self):
        t = self.service.create_task("封存任務", due_date=self.as_of)
        self.service.soft_delete(t.id)

        tasks = self.service.list_tasks(due_status="today", as_of=self.as_of)
        ids = {task.id for task in tasks}
        self.assertNotIn(t.id, ids)

    def test_archived_included_when_status_specified(self):
        t = self.service.create_task("封存任務", due_date=self.as_of)
        self.service.soft_delete(t.id)

        tasks = self.service.list_tasks(
            status="archived", due_status="today", as_of=self.as_of
        )
        ids = {task.id for task in tasks}
        self.assertIn(t.id, ids)

    def test_include_archived_includes_archived_without_status(self):
        archived = self.service.create_task("封存任務")
        self.service.soft_delete(archived.id)

        tasks = self.service.list_tasks(include_archived=True)

        self.assertIn(archived.id, {task.id for task in tasks})

    def test_include_archived_positional_argument_remains_compatible(self):
        archived = self.service.create_task("位置參數相容測試")
        self.service.soft_delete(archived.id)

        tasks = self.service.list_tasks(None, None, True)

        self.assertIn(archived.id, {task.id for task in tasks})

    # ---- 空結果 ----

    def test_empty_result_no_match(self):
        future_as_of = (date.fromisoformat(self.as_of) + timedelta(days=10)).isoformat()
        tasks = self.service.list_tasks(due_status="upcoming", as_of=future_as_of)
        self.assertEqual(len(tasks), 0)

    def test_empty_result_no_match_combined(self):
        tasks = self.service.list_tasks(status="done", due_status="none", as_of=self.as_of)
        self.assertEqual(len(tasks), 0)

    # ---- 非法輸入 ----

    def test_invalid_due_status_raises(self):
        with self.assertRaises(InvalidInputError):
            self.service.list_tasks(due_status="invalid")

    def test_invalid_status_raises(self):
        with self.assertRaises(InvalidInputError):
            self.service.list_tasks(status="invalid")

    def test_non_string_status_and_priority_raise_invalid_input(self):
        for filters in ({"status": []}, {"priority": []}):
            with self.subTest(filters=filters):
                with self.assertRaises(InvalidInputError):
                    self.service.list_tasks(**filters)

    def test_invalid_priority_raises(self):
        with self.assertRaises(InvalidInputError):
            self.service.list_tasks(priority="urgent")

    def test_non_string_keyword_raises_invalid_input(self):
        with self.assertRaises(InvalidInputError):
            self.service.list_tasks(keyword=123)  # type: ignore[arg-type]


if __name__ == "__main__":
    unittest.main()

