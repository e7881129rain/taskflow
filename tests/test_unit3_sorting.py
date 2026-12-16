"""測試 Unit 3：穩定排序、空值處理與 tie-breaker"""

import os
import tempfile
import unittest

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


class TestUnit3Sorting(unittest.TestCase):
    """穩定排序、空值置後與 tie-breaker 測試"""

    def setUp(self):
        self._tmp = _TempRepo()
        self.service = TaskService(self._tmp.repo)

    def tearDown(self):
        self._tmp.cleanup()

    def _set_stored_priority_none(self, task_id: str) -> None:
        """直接將儲存檔案中指定任務的 priority 設為 None（模擬空值狀態）。"""
        import json

        with open(self._tmp._path, "r+", encoding="utf-8") as f:
            records = json.load(f)
            for rec in records:
                if rec.get("id") == task_id:
                    rec["priority"] = None
            f.seek(0)
            json.dump(records, f)
            f.truncate()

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

    # ---- due_date 排序：asc ----

    def test_sort_due_date_asc_none_last(self):
        t_no_due = self.service.create_task("無到期日", due_date=None)
        t_early = self.service.create_task("早到期", due_date="2026-12-10")
        t_late = self.service.create_task("晚到期", due_date="2026-12-20")

        tasks = self.service.list_tasks(sort_by="due", sort_order="asc")
        ids = [t.id for t in tasks]
        self.assertEqual(ids.index(t_early.id), 0)
        self.assertEqual(ids.index(t_late.id), 1)
        self.assertEqual(ids.index(t_no_due.id), 2)

    def test_sort_due_date_asc_none_last_with_multiple_none(self):
        t_no_due_1 = self.service.create_task("無到期日 1", due_date=None)
        t_no_due_2 = self.service.create_task("無到期日 2", due_date=None)
        t_only = self.service.create_task("只有這個有到期日", due_date="2026-12-15")

        tasks = self.service.list_tasks(sort_by="due", sort_order="asc")
        ids = [t.id for t in tasks]
        self.assertEqual(ids.index(t_only.id), 0)
        self.assertGreater(ids.index(t_no_due_1.id), ids.index(t_only.id))
        self.assertGreater(ids.index(t_no_due_2.id), ids.index(t_only.id))

    # ---- due_date 排序：desc ----

    def test_sort_due_date_desc_none_last(self):
        t_no_due = self.service.create_task("無到期日", due_date=None)
        t_early = self.service.create_task("早到期", due_date="2026-12-10")
        t_late = self.service.create_task("晚到期", due_date="2026-12-20")

        tasks = self.service.list_tasks(sort_by="due", sort_order="desc")
        ids = [t.id for t in tasks]
        self.assertEqual(ids.index(t_late.id), 0)
        self.assertEqual(ids.index(t_early.id), 1)
        self.assertEqual(ids.index(t_no_due.id), 2)

    def test_sort_due_date_asc_empty_string_last(self):
        t_empty = self.service.create_task("due_date 空字串")
        t_early = self.service.create_task("早到期", due_date="2026-12-10")
        t_late = self.service.create_task("晚到期", due_date="2026-12-20")
        self._set_stored_field_empty(t_empty.id, "due_date")

        tasks = self.service.list_tasks(sort_by="due", sort_order="asc")
        ids = [t.id for t in tasks]
        self.assertEqual(ids.index(t_early.id), 0)
        self.assertEqual(ids.index(t_late.id), 1)
        self.assertEqual(ids.index(t_empty.id), 2)

    def test_sort_due_date_desc_empty_string_last(self):
        t_empty = self.service.create_task("due_date 空字串")
        t_early = self.service.create_task("早到期", due_date="2026-12-10")
        t_late = self.service.create_task("晚到期", due_date="2026-12-20")
        self._set_stored_field_empty(t_empty.id, "due_date")

        tasks = self.service.list_tasks(sort_by="due", sort_order="desc")
        ids = [t.id for t in tasks]
        self.assertEqual(ids.index(t_late.id), 0)
        self.assertEqual(ids.index(t_early.id), 1)
        self.assertEqual(ids.index(t_empty.id), 2)

    def test_sort_due_date_empty_string_tie_breaker(self):
        t1 = self.service.create_task("任務 A")
        t2 = self.service.create_task("任務 B")
        t3 = self.service.create_task("任務 C")
        for t in (t1, t2, t3):
            self._set_stored_field_empty(t.id, "due_date")

        tasks = self.service.list_tasks(sort_by="due", sort_order="asc")
        ids = [t.id for t in tasks]
        self.assertEqual(ids, sorted([t1.id, t2.id, t3.id]))

    # ---- priority 排序：asc ----

    def test_sort_priority_asc_none_last(self):
        t_none = self.service.create_task("無優先級")
        t_low = self.service.create_task("低", priority="low")
        t_medium = self.service.create_task("中", priority="medium")
        t_high = self.service.create_task("高", priority="high")

        # 直接將持久化資料中的 t_none 設為 priority=None
        self._set_stored_priority_none(t_none.id)

        tasks = self.service.list_tasks(sort_by="priority", sort_order="asc")
        ids = [t.id for t in tasks]
        self.assertEqual(ids.index(t_low.id), 0)
        self.assertEqual(ids.index(t_medium.id), 1)
        self.assertEqual(ids.index(t_high.id), 2)
        self.assertEqual(ids.index(t_none.id), 3)

    # ---- priority 排序：desc ----

    def test_sort_priority_desc_none_last(self):
        t_none = self.service.create_task("無優先級")
        t_low = self.service.create_task("低", priority="low")
        t_medium = self.service.create_task("中", priority="medium")
        t_high = self.service.create_task("高", priority="high")

        self._set_stored_priority_none(t_none.id)

        tasks = self.service.list_tasks(sort_by="priority", sort_order="desc")
        ids = [t.id for t in tasks]
        self.assertEqual(ids.index(t_high.id), 0)
        self.assertEqual(ids.index(t_medium.id), 1)
        self.assertEqual(ids.index(t_low.id), 2)
        self.assertEqual(ids.index(t_none.id), 3)

    # ---- tie-breaker：task.id 升冪 ----

    def test_tie_breaker_by_id_asc_due_date(self):
        t1 = self.service.create_task("任務 A", due_date="2026-12-15")
        t2 = self.service.create_task("任務 B", due_date="2026-12-15")
        t3 = self.service.create_task("任務 C", due_date="2026-12-15")

        tasks = self.service.list_tasks(sort_by="due", sort_order="asc")
        ids = [t.id for t in tasks]
        self.assertEqual(ids, sorted([t1.id, t2.id, t3.id]))

    def test_tie_breaker_by_id_asc_priority(self):
        t1 = self.service.create_task("任務 A", priority="high")
        t2 = self.service.create_task("任務 B", priority="high")
        t3 = self.service.create_task("任務 C", priority="high")

        tasks = self.service.list_tasks(sort_by="priority", sort_order="desc")
        ids = [t.id for t in tasks]
        self.assertEqual(ids, sorted([t1.id, t2.id, t3.id]))

    # ---- 搭配 Unit 2 篩選後排序 ----

    def test_sort_after_due_status_filter(self):
        self.service.create_task("過期任務", due_date="2026-12-10")
        t_today_1 = self.service.create_task("今天任務 A", due_date="2026-12-15")
        t_today_2 = self.service.create_task("今天任務 B", due_date="2026-12-15")
        self.service.create_task("未來任務", due_date="2026-12-20")

        tasks = self.service.list_tasks(
            due_status="today", as_of="2026-12-15", sort_by="due", sort_order="asc"
        )
        ids = [t.id for t in tasks]
        self.assertEqual(len(tasks), 2)
        self.assertIn(t_today_1.id, ids)
        self.assertIn(t_today_2.id, ids)

    def test_sort_after_status_and_priority_filter(self):
        t_high = self.service.create_task("高優先級待辦", priority="high")
        t_low = self.service.create_task("低優先級進行中", priority="low")
        self.service.toggle_status(t_low.id)

        tasks = self.service.list_tasks(
            status="todo", priority="high", sort_by="due", sort_order="asc"
        )
        ids = [t.id for t in tasks]
        self.assertEqual(len(tasks), 1)
        self.assertEqual(ids[0], t_high.id)

    # ---- 預設不排序（向下相容） ----

    def test_default_no_sort_preserves_insertion_order(self):
        t1 = self.service.create_task("第一筆")
        t2 = self.service.create_task("第二筆")
        t3 = self.service.create_task("第三筆")

        tasks = self.service.list_tasks()
        ids = [t.id for t in tasks]
        self.assertEqual(ids, [t1.id, t2.id, t3.id])

    # ---- 資料不可變性：不修改 Task 欄位或原列表 ----

    def test_sort_does_not_mutate_task_fields(self):
        t = self.service.create_task("不可變性測試", due_date="2026-12-15", priority="high")
        original_due = t.due_date
        original_priority = t.priority
        original_id = t.id

        self.service.list_tasks(sort_by="due", sort_order="asc")
        self.service.list_tasks(sort_by="priority", sort_order="desc")

        self.assertEqual(t.due_date, original_due)
        self.assertEqual(t.priority, original_priority)
        self.assertEqual(t.id, original_id)

    # ---- created / updated 排序（空值置後）----

    def test_sort_created_asc_empty_last(self):
        t_empty = self.service.create_task("created 空字串")
        t1 = self.service.create_task("created 有值 A")
        t2 = self.service.create_task("created 有值 B")
        self._set_stored_field_empty(t_empty.id, "created_at")

        tasks = self.service.list_tasks(sort_by="created", sort_order="asc")
        ids = [t.id for t in tasks]
        self.assertEqual(ids.index(t_empty.id), 2)
        self.assertIn(t1.id, ids[:2])
        self.assertIn(t2.id, ids[:2])

    def test_sort_created_desc_empty_last(self):
        t_empty = self.service.create_task("created 空字串")
        t1 = self.service.create_task("created 有值 A")
        t2 = self.service.create_task("created 有值 B")
        self._set_stored_field_empty(t_empty.id, "created_at")

        tasks = self.service.list_tasks(sort_by="created", sort_order="desc")
        ids = [t.id for t in tasks]
        self.assertEqual(ids.index(t_empty.id), 2)
        self.assertIn(t1.id, ids[:2])
        self.assertIn(t2.id, ids[:2])

    def test_sort_updated_asc_empty_last(self):
        t_empty = self.service.create_task("updated 空字串")
        t1 = self.service.create_task("updated 有值 A")
        t2 = self.service.create_task("updated 有值 B")
        self._set_stored_field_empty(t_empty.id, "updated_at")

        tasks = self.service.list_tasks(sort_by="updated", sort_order="asc")
        ids = [t.id for t in tasks]
        self.assertEqual(ids.index(t_empty.id), 2)
        self.assertIn(t1.id, ids[:2])
        self.assertIn(t2.id, ids[:2])

    def test_sort_updated_desc_empty_last(self):
        t_empty = self.service.create_task("updated 空字串")
        t1 = self.service.create_task("updated 有值 A")
        t2 = self.service.create_task("updated 有值 B")
        self._set_stored_field_empty(t_empty.id, "updated_at")

        tasks = self.service.list_tasks(sort_by="updated", sort_order="desc")
        ids = [t.id for t in tasks]
        self.assertEqual(ids.index(t_empty.id), 2)
        self.assertIn(t1.id, ids[:2])
        self.assertIn(t2.id, ids[:2])

    # ---- sort_by=None 但 sort_order 非法 ---

    def test_sort_order_invalid_when_sort_by_none_raises(self):
        self.service.create_task("任務 A")
        with self.assertRaises(InvalidInputError):
            self.service.list_tasks(sort_order="INVALID")

    def test_sort_order_non_string_when_sort_by_none_raises(self):
        self.service.create_task("任務 A")
        with self.assertRaises(InvalidInputError):
            self.service.list_tasks(sort_order=123)

    # ---- 資料不可變性：回傳新 list，不改寫原資料 ----

    def test_sort_returns_new_list_without_mutating(self):
        t1 = self.service.create_task("不可變性 A", due_date="2026-12-10")
        t2 = self.service.create_task("不可變性 B", due_date="2026-12-20")

        original_tasks = self.service.list_tasks()
        sorted_tasks = self.service.list_tasks(sort_by="due", sort_order="asc")

        # 回傳新 list 實例（非原 list 物件）
        self.assertIsNot(sorted_tasks, original_tasks)
        # 原始 list 順序未變（插入順序）
        self.assertEqual([t.id for t in original_tasks], [t1.id, t2.id])
        # Task 欄位未被改寫
        self.assertEqual(t1.due_date, "2026-12-10")
        self.assertEqual(t2.due_date, "2026-12-20")
        # 儲存檔未被修改
        import json

        with open(self._tmp._path, "r", encoding="utf-8") as f:
            records = json.load(f)
        due_dates = {rec["id"]: rec["due_date"] for rec in records}
        self.assertEqual(due_dates[t1.id], "2026-12-10")
        self.assertEqual(due_dates[t2.id], "2026-12-20")

    # ---- 非法輸入：sort_by ----

    def test_invalid_sort_by_raises(self):
        with self.assertRaises(InvalidInputError):
            self.service.list_tasks(sort_by="invalid")

    def test_non_string_sort_by_raises(self):
        with self.assertRaises(InvalidInputError):
            self.service.list_tasks(sort_by=123)

    def test_empty_sort_by_raises(self):
        with self.assertRaises(InvalidInputError):
            self.service.list_tasks(sort_by="")

    def test_mixed_case_sort_by_raises(self):
        with self.assertRaises(InvalidInputError):
            self.service.list_tasks(sort_by="DUE")

    # ---- 非法輸入：sort_order ----

    def test_invalid_sort_order_raises(self):
        with self.assertRaises(InvalidInputError):
            self.service.list_tasks(sort_by="due", sort_order="INVALID")

    def test_non_string_sort_order_raises(self):
        with self.assertRaises(InvalidInputError):
            self.service.list_tasks(sort_by="due", sort_order=123)

    def test_empty_sort_order_raises(self):
        with self.assertRaises(InvalidInputError):
            self.service.list_tasks(sort_by="due", sort_order="")


if __name__ == "__main__":
    unittest.main()