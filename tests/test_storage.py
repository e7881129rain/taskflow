"""測試 JSON 儲存層"""

import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from taskflow.exceptions import StorageError
from taskflow.models import Task
from taskflow.repository import JsonTaskRepository
from taskflow.storage import JsonStorage


class TestJsonStorage(unittest.TestCase):
    def setUp(self):
        self._fd, self._path = tempfile.mkstemp(suffix=".json")
        os.close(self._fd)

    def tearDown(self):
        for path in (self._path, self._path + ".lock"):
            try:
                os.remove(path)
            except OSError:
                pass

    def test_read_nonexistent_file_returns_empty(self):
        os.remove(self._path)
        storage = JsonStorage(self._path)
        self.assertEqual(storage.read(), [])

    def test_write_and_read_roundtrip(self):
        storage = JsonStorage(self._path)
        records = [{"id": "1", "title": "A"}, {"id": "2", "title": "B"}]
        storage.write(records)
        self.assertEqual(storage.read(), records)

    def test_invalid_json_raises(self):
        with open(self._path, "w", encoding="utf-8") as f:
            f.write("not json")
        storage = JsonStorage(self._path)
        with self.assertRaises(StorageError):
            storage.read()

    def test_non_list_json_raises(self):
        with open(self._path, "w", encoding="utf-8") as f:
            f.write('{"key": "value"}')
        storage = JsonStorage(self._path)
        with self.assertRaises(StorageError):
            storage.read()

    def test_non_object_record_raises(self):
        with open(self._path, "w", encoding="utf-8") as f:
            f.write('[null]')
        storage = JsonStorage(self._path)
        with self.assertRaisesRegex(StorageError, "第 1 筆紀錄"):
            storage.read()

    def test_concurrent_adds_preserve_all_tasks(self):
        with open(self._path, "w", encoding="utf-8") as f:
            f.write("[]")
        repositories = [JsonTaskRepository(self._path) for _ in range(4)]

        def add_tasks(args):
            repository, worker = args
            for index in range(10):
                repository.add(Task(title=f"worker-{worker}-task-{index}"))

        with ThreadPoolExecutor(max_workers=len(repositories)) as executor:
            list(executor.map(add_tasks, zip(repositories, range(len(repositories)))))

        self.assertEqual(len(repositories[0].list_all()), 40)

    def test_read_oserror_raises_storage_error(self):
        # 檔案存在但讀取時發生 OSError（例如權限不足），應轉拋 StorageError
        storage = JsonStorage(self._path)
        with patch("builtins.open", side_effect=OSError("權限不足")):
            with self.assertRaises(StorageError):
                storage.read()


if __name__ == "__main__":
    unittest.main()