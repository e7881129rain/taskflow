"""測試命令列介面 (CLI)"""

import os
import tempfile
import unittest
from unittest.mock import patch

from taskflow.cli import main


class TestCLI(unittest.TestCase):
    def setUp(self):
        self._fd, self._path = tempfile.mkstemp(suffix=".json")
        os.close(self._fd)
        # 寫入空陣列
        with open(self._path, "w", encoding="utf-8") as f:
            f.write("[]")
        # 將 cli.DEFAULT_DATA_PATH 指向臨時檔案
        import taskflow.cli as cli_mod
        self._orig_path = cli_mod.DEFAULT_DATA_PATH
        cli_mod.DEFAULT_DATA_PATH = self._path

    def tearDown(self):
        import taskflow.cli as cli_mod
        cli_mod.DEFAULT_DATA_PATH = self._orig_path
        try:
            os.remove(self._path)
        except OSError:
            pass

    def _run(self, *args):
        return main(list(args))

    def test_add_task(self):
        code = self._run("add", "測試任務", "-p", "high")
        self.assertEqual(code, 0)

    def test_add_empty_title_fails(self):
        code = self._run("add", "")
        self.assertEqual(code, 1)

    def test_list_empty(self):
        code = self._run("list")
        self.assertEqual(code, 0)

    def test_list_stats(self):
        code = self._run("list", "--stats")
        self.assertEqual(code, 0)

    def test_toggle_nonexistent_fails(self):
        code = self._run("toggle", "nonexistent-id")
        self.assertEqual(code, 1)

    def test_hard_delete_without_confirm_fails(self):
        code = self._run("hard-delete", "nonexistent-id")
        self.assertEqual(code, 1)

    def test_hard_delete_nonexistent_with_confirm_fails(self):
        # 有 --confirm 但任務不存在：輸出至 stderr 並回傳 1
        code = self._run("hard-delete", "nonexistent-id", "--confirm")
        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()