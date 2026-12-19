"""TaskFlow v2 Unit 6：CLI 初始化例外映射與測試。

驗證重點：
- Repository / Service 建構時若拋出例外，必須走既有 try/except 區塊：
  - TaskFlowError 寫入 stderr（無 Traceback）、回傳 exit code 1。
  - 非預期例外（OSError / RuntimeError）寫入 stderr（無 Traceback）、回傳 exit code 1。
  - stdout 須保持完全空白，不污染 --format json 下游解析。
- argparse 參數錯誤（含非法 --format）維持在 try 外，回傳 exit code 2。
- 執行前後 data/tasks.json 與暫存夾具 SHA-256 皆不得變更。
"""

from __future__ import annotations

import hashlib
import io
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

from taskflow.exceptions import StorageError, TaskFlowError

import taskflow.cli as cli_mod
from taskflow.cli import main

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_PROJECT_DATA_PATH = os.path.join(_PROJECT_ROOT, "data", "tasks.json")

SEED_TASKS = [
    {
        "title": "初始化例外測試任務",
        "description": "",
        "status": "todo",
        "priority": "medium",
        "owner_id": "u-01",
        "assignee_id": "",
        "due_date": None,
        "id": "t-init-001",
        "created_at": "2026-12-15T09:00:00+00:00",
        "updated_at": "2026-12-15T09:00:00+00:00",
    },
]


def _write_json(path, data):
    import json

    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def _sha256_file(path):
    if not os.path.exists(path):
        return None
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


class TestUnit6InitErrors(unittest.TestCase):
    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        self._path = os.path.join(self._tmpdir.name, "tasks.json")
        _write_json(self._path, SEED_TASKS)

        self._orig_data_path = cli_mod.DEFAULT_DATA_PATH
        cli_mod.DEFAULT_DATA_PATH = self._path
        self.addCleanup(self._restore_data_path)

        self._project_data_hash_before = _sha256_file(_PROJECT_DATA_PATH)
        self._temp_data_hash_before = _sha256_file(self._path)

    def _restore_data_path(self):
        cli_mod.DEFAULT_DATA_PATH = self._orig_data_path

    def _invoke(self, *args):
        out_buf = io.StringIO()
        err_buf = io.StringIO()
        with redirect_stdout(out_buf), redirect_stderr(err_buf):
            try:
                code = main(list(args))
            except SystemExit as exc:
                code = exc.code if isinstance(exc.code, int) else 1
        return code, out_buf.getvalue(), err_buf.getvalue()

    def _assert_data_unchanged(self):
        self.assertEqual(_sha256_file(_PROJECT_DATA_PATH), self._project_data_hash_before)
        self.assertEqual(_sha256_file(self._path), self._temp_data_hash_before)

    # ---- Repository / Service 初始化失敗：TaskFlowError ----

    def test_repo_init_storage_error(self):
        with patch.object(
            cli_mod.JsonTaskRepository, "__init__", side_effect=StorageError("儲存讀取失敗")
        ):
            code, out, err = self._invoke("list")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertIn("錯誤：", err)
        self.assertNotIn("Traceback", err)
        self._assert_data_unchanged()

    def test_service_init_runtime_error(self):
        # 建構 Repository 成功，但建構 Service 時拋出一般例外
        with patch.object(
            cli_mod.TaskService, "__init__", side_effect=RuntimeError("服務初始化失敗")
        ):
            code, out, err = self._invoke("list")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertIn("發生未預期錯誤：", err)
        self.assertNotIn("Traceback", err)
        self._assert_data_unchanged()

    # ---- 一般 OSError 亦走兜底通道 ----

    def test_repo_init_os_error(self):
        with patch.object(
            cli_mod.JsonTaskRepository, "__init__", side_effect=OSError("無法開啟資料檔")
        ):
            code, out, err = self._invoke("list")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertIn("發生未預期錯誤：", err)
        self.assertNotIn("Traceback", err)
        self._assert_data_unchanged()

    # ---- --format json 下 stdout 須為空 ----

    def test_init_error_json_format_empty_stdout(self):
        with patch.object(
            cli_mod.JsonTaskRepository, "__init__", side_effect=StorageError("儲存讀取失敗")
        ):
            code, out, err = self._invoke("list", "--format", "json")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertNotIn("Traceback", err)
        self._assert_data_unchanged()

    # ---- argparse 參數錯誤維持 exit 2（try 外） ----

    def test_argparse_invalid_format_exit_2(self):
        code, out, err = self._invoke("list", "--format", "xml")
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertNotIn("Traceback", err)
        self.assertTrue(len(err.strip()) > 0)
        self._assert_data_unchanged()

    def test_service_init_storage_error_text_and_json(self):
        for fmt in ("text", "json"):
            with patch.object(
                cli_mod.TaskService, "__init__", side_effect=StorageError("服務儲存失敗")
            ):
                code, out, err = self._invoke("list", "--format", fmt)
            self.assertEqual(code, 1)
            self.assertEqual(out, "")
            self.assertIn("錯誤：", err)
            self.assertNotIn("Traceback", err)
        self._assert_data_unchanged()

    def test_init_unexpected_error_json_format(self):
        for target, exc in (
            (cli_mod.TaskService, RuntimeError("服務初始化失敗")),
            (cli_mod.JsonTaskRepository, OSError("無法開啟資料檔")),
        ):
            with patch.object(target, "__init__", side_effect=exc):
                code, out, err = self._invoke("list", "--format", "json")
            self.assertEqual(code, 1)
            self.assertEqual(out, "")
            self.assertIn("發生未預期錯誤：", err)
            self.assertNotIn("Traceback", err)
        self._assert_data_unchanged()

    # ---- 正常 list 回歸：移入 try 後不影響正常路徑 ----

    def test_normal_list_still_works(self):
        code, out, err = self._invoke("list")
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertIn("初始化例外測試任務", out)
        self._assert_data_unchanged()


if __name__ == "__main__":
    unittest.main()
