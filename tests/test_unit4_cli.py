"""TaskFlow v2 Unit 4：CLI 參數串接、exit code 映射與整合測試。

驗證重點：
- list 多條件篩選與排序組合（due asc、due_date 空值置後、task.id 升冪 tie-breaker）。
- 非法 --sort-by / --sort-order / --as-of 回傳非零 exit code，錯誤寫入 stderr 且不含 Traceback。
- CLI 不靜默正規化參數（前後空白、大小寫差異皆視為非法輸入）。
- 空結果回傳 exit code 0 並輸出明確提示，不報錯。
- 多次唯讀執行後，暫存檔與專案 data/tasks.json 內容皆不變更。
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

from taskflow.cli import main

import taskflow.cli as cli_mod

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_PROJECT_DATA_PATH = os.path.join(_PROJECT_ROOT, "data", "tasks.json")

SEED_TASKS = [
    {
        "title": "撰寫週報",
        "description": "整理本週進度與下週計畫",
        "status": "todo",
        "priority": "high",
        "owner_id": "u-01",
        "assignee_id": "u-01",
        "due_date": "2026-12-31",
        "id": "t-001",
        "created_at": "2026-12-15T08:00:00+00:00",
        "updated_at": "2026-12-15T08:00:00+00:00",
    },
    {
        "title": "團隊會議",
        "description": "",
        "status": "in_progress",
        "priority": "medium",
        "owner_id": "u-01",
        "assignee_id": "u-02",
        "due_date": "2026-12-18",
        "id": "t-002",
        "created_at": "2026-12-15T08:05:00+00:00",
        "updated_at": "2026-12-15T08:05:00+00:00",
    },
    {
        "title": "撰寫週報",
        "description": "草稿",
        "status": "done",
        "priority": "low",
        "owner_id": "u-02",
        "assignee_id": "",
        "due_date": None,
        "id": "t-003",
        "created_at": "2026-12-15T08:10:00+00:00",
        "updated_at": "2026-12-15T08:10:00+00:00",
    },
    {
        "title": "回覆客戶信件",
        "description": "",
        "status": "todo",
        "priority": "high",
        "owner_id": "u-02",
        "assignee_id": "u-01",
        "due_date": "2026-12-18",
        "id": "t-004",
        "created_at": "2026-12-15T08:15:00+00:00",
        "updated_at": "2026-12-15T08:15:00+00:00",
    },
]


def _write_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def _read_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _sha256_file(path):
    if not os.path.exists(path):
        return None
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


class TestUnit4CLI(unittest.TestCase):
    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        self._path = os.path.join(self._tmpdir.name, "tasks.json")
        _write_json(self._path, SEED_TASKS)

        self._orig_data_path = cli_mod.DEFAULT_DATA_PATH
        cli_mod.DEFAULT_DATA_PATH = self._path

        self._project_data_hash_before = _sha256_file(_PROJECT_DATA_PATH)
        self._temp_data_hash_before = _sha256_file(self._path)

    def tearDown(self):
        cli_mod.DEFAULT_DATA_PATH = self._orig_data_path
        self._tmpdir.cleanup()

    def _invoke(self, *args):
        out_buf = io.StringIO()
        err_buf = io.StringIO()
        with redirect_stdout(out_buf), redirect_stderr(err_buf):
            try:
                code = main(list(args))
            except SystemExit as exc:
                code = int(exc.code or 0)
        return code, out_buf.getvalue(), err_buf.getvalue()

    def _task_ids(self, output: str) -> list[str]:
        ids = []
        for line in output.splitlines():
            line = line.strip()
            if line.startswith("[") and "]" in line:
                ids.append(line[1 : line.index("]")])
        return ids

    # ---- 多條件篩選 + 排序組合 ----

    def test_list_filter_and_sort_combination(self):
        code, out, err = self._invoke(
            "list", "--status", "todo", "--priority", "high",
            "--sort-by", "due", "--sort-order", "asc",
        )
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        ids = self._task_ids(out)
        self.assertEqual(set(ids), {"t-001", "t-004"})
        self.assertLess(ids.index("t-004"), ids.index("t-001"))

    def test_list_sort_by_priority_id_tiebreaker_asc(self):
        code, out, err = self._invoke(
            "list", "--priority", "high", "--sort-by", "priority", "--sort-order", "asc",
        )
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        ids = self._task_ids(out)
        self.assertEqual(ids, ["t-001", "t-004"])

    def test_list_due_none_sorts_last(self):
        code, out, err = self._invoke("list", "--sort-by", "due", "--sort-order", "asc")
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        ids = self._task_ids(out)
        self.assertEqual(len(ids), 4)
        self.assertEqual(ids[-1], "t-003")

    def test_list_due_status_overdue_with_as_of(self):
        code, out, err = self._invoke("list", "--due-status", "overdue", "--as-of", "2026-12-20")
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        ids = self._task_ids(out)
        self.assertEqual(set(ids), {"t-002", "t-004"})

    def test_list_due_status_none(self):
        code, out, err = self._invoke("list", "--due-status", "none")
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        ids = self._task_ids(out)
        self.assertEqual(set(ids), {"t-003"})

    def test_list_keyword(self):
        code, out, err = self._invoke("list", "--keyword", "週報")
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        ids = self._task_ids(out)
        self.assertEqual(set(ids), {"t-001", "t-003"})

    # ---- 非法參數：非零 exit code、stderr 無 Traceback ----

    def test_list_invalid_sort_by(self):
        code, out, err = self._invoke("list", "--sort-by", "invalid")
        self.assertNotEqual(code, 0)
        self.assertNotIn("Traceback", err)

    def test_list_invalid_sort_order(self):
        code, out, err = self._invoke("list", "--sort-order", "INVALID")
        self.assertNotEqual(code, 0)
        self.assertNotIn("Traceback", err)

    def test_list_invalid_as_of(self):
        code, out, err = self._invoke("list", "--as-of", "not-a-date")
        self.assertNotEqual(code, 0)
        self.assertNotIn("Traceback", err)

    def test_list_invalid_as_of_nonexistent_date(self):
        code, out, err = self._invoke("list", "--as-of", "2026-13-99")
        self.assertNotEqual(code, 0)
        self.assertNotIn("Traceback", err)

    # ---- 不靜默正規化：前後空白與大小寫差異皆視為非法 ----

    def test_list_status_whitespace_not_normalized(self):
        code, out, err = self._invoke("list", "--status", " TODO ")
        self.assertNotEqual(code, 0)
        self.assertNotIn("Traceback", err)

    def test_list_status_uppercase_not_normalized(self):
        code, out, err = self._invoke("list", "--status", "TODO")
        self.assertNotEqual(code, 0)
        self.assertNotIn("Traceback", err)

    # ---- 空結果 ----

    def test_list_empty_result(self):
        code, out, err = self._invoke("list", "--status", "archived")
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertIn("無符合條件的任務", out)

    # ---- 唯讀：執行後檔案內容不變 ----

    def test_list_readonly_files_unchanged(self):
        self._invoke("list", "--status", "todo", "--priority", "high", "--sort-by", "due", "--sort-order", "asc")
        self._invoke("list", "--due-status", "overdue", "--as-of", "2026-12-20")
        self._invoke("list", "--keyword", "週報")
        self._invoke("list", "--stats")

        self.assertEqual(_sha256_file(_PROJECT_DATA_PATH), self._project_data_hash_before)
        self.assertEqual(_sha256_file(self._path), self._temp_data_hash_before)


if __name__ == "__main__":
    unittest.main()


