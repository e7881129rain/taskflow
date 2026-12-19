"""TaskFlow v2 Unit 5：list --format json 薄層輸出與整合測試。

驗證重點：
- list --format json 輸出合法 UTF-8 JSON，欄位完整（含 due_date=None/"" 保留）與繁體中文往返無亂碼。
- 空結果回傳 exit code 0、stdout 為 []、stderr 為空。
- 排序（due_date 空值置後、task.id 升冪 tie-breaker）與多條件篩選、嚴格透傳保留。
- 非法 --format 回傳 2、TaskFlowError 回傳 1，皆寫入 stderr、無 Traceback 且 stdout 為空。
- --stats 維持既有文字輸出，不受 --format 影響。
- 多次唯讀執行後，暫存檔與專案 data/tasks.json SHA-256 皆不變更。
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

import taskflow.cli as cli_mod
from taskflow.cli import main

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
    {
        "title": "空字串到期日任務",
        "description": "測試保留空字串",
        "status": "todo",
        "priority": "low",
        "owner_id": "u-03",
        "assignee_id": "",
        "due_date": "",
        "id": "t-005",
        "created_at": "2026-12-15T08:20:00+00:00",
        "updated_at": "2026-12-15T08:20:00+00:00",
    },
]

EXPECTED_KEYS = {
    "id",
    "title",
    "description",
    "status",
    "priority",
    "owner_id",
    "assignee_id",
    "due_date",
    "created_at",
    "updated_at",
}


def _write_json(path: str, data: list[dict]) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def _sha256_file(path: str):
    if not os.path.exists(path):
        return None
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


class TestUnit5JsonOutput(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self._path = os.path.join(self._tmpdir.name, "tasks.json")
        _write_json(self._path, SEED_TASKS)

        self._orig_data_path = cli_mod.DEFAULT_DATA_PATH
        cli_mod.DEFAULT_DATA_PATH = self._path

        self._project_data_hash_before = _sha256_file(_PROJECT_DATA_PATH)
        self._temp_data_hash_before = _sha256_file(self._path)

    def tearDown(self) -> None:
        cli_mod.DEFAULT_DATA_PATH = self._orig_data_path
        self._tmpdir.cleanup()

    def _invoke(self, *args: str) -> tuple[int, str, str]:
        out_buf = io.StringIO()
        err_buf = io.StringIO()
        with redirect_stdout(out_buf), redirect_stderr(err_buf):
            try:
                code = main(list(args))
            except SystemExit as exc:
                code = exc.code if isinstance(exc.code, int) else 1
        return code, out_buf.getvalue(), err_buf.getvalue()

    def _assert_data_unchanged(self) -> None:
        self.assertEqual(_sha256_file(self._path), self._temp_data_hash_before)
        self.assertEqual(_sha256_file(_PROJECT_DATA_PATH), self._project_data_hash_before)

    def test_basic_json_output_and_utf8_roundtrip(self) -> None:
        code, out, err = self._invoke("list", "--format", "json")
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertIn("撰寫週報", out)

        parsed = json.loads(out)
        self.assertIsInstance(parsed, list)
        self.assertEqual(len(parsed), len(SEED_TASKS))
        for item in parsed:
            self.assertEqual(set(item.keys()), EXPECTED_KEYS)

        by_id = {item["id"]: item for item in parsed}
        self.assertIsNone(by_id["t-003"]["due_date"])
        self.assertEqual(by_id["t-005"]["due_date"], "")
        self.assertEqual(by_id["t-001"]["description"], "整理本週進度與下週計畫")
        self._assert_data_unchanged()

    def test_empty_result_returns_empty_json_array(self) -> None:
        code, out, err = self._invoke("list", "--keyword", "完全不存在的關鍵字", "--format", "json")
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertEqual(out.strip(), "[]")
        self.assertEqual(json.loads(out), [])
        self._assert_data_unchanged()

    def test_sorting_due_asc_nulls_last_and_id_tie_breaker(self) -> None:
        code, out, err = self._invoke(
            "list", "--sort-by", "due", "--sort-order", "asc", "--format", "json"
        )
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        parsed = json.loads(out)
        ids = [item["id"] for item in parsed]
        self.assertEqual(ids[:3], ["t-002", "t-004", "t-001"])
        self.assertEqual(set(ids[3:]), {"t-003", "t-005"})
        self._assert_data_unchanged()

    def test_multi_filter_and_strict_passthrough_no_normalization(self) -> None:
        code, out, err = self._invoke(
            "list",
            "--status", "todo",
            "--priority", "high",
            "--keyword", "週報",
            "--format", "json",
        )
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        parsed = json.loads(out)
        self.assertEqual([item["id"] for item in parsed], ["t-001"])

        for bad_args in [
            ("list", "--sort-by", " due ", "--format", "json"),
            ("list", "--sort-order", "ASC", "--format", "json"),
        ]:
            code, out, err = self._invoke(*bad_args)
            self.assertEqual(code, 1)
            self.assertEqual(out, "")
            self.assertNotIn("Traceback", err)
            self.assertTrue(len(err.strip()) > 0)

        self._assert_data_unchanged()

    def test_invalid_format_and_taskflow_error_channel_isolation(self) -> None:
        code, out, err = self._invoke("list", "--format", "xml")
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertNotIn("Traceback", err)
        self.assertTrue(len(err.strip()) > 0)

        code, out, err = self._invoke("list", "--as-of", "2026/12/18", "--format", "json")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertNotIn("Traceback", err)
        self.assertIn("錯誤：", err)

        self._assert_data_unchanged()

    def test_stats_keeps_text_output(self) -> None:
        code, out, err = self._invoke("list", "--stats", "--format", "json")
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertIn("總數=", out)
        self.assertIn("完成率=", out)
        self._assert_data_unchanged()


if __name__ == "__main__":
    unittest.main()
