"""JSON 檔案儲存層（Repository 的底層實作）"""

from __future__ import annotations

import json
import fcntl
import os
import tempfile
import threading
from contextlib import contextmanager
from typing import Any, Iterator

from taskflow.exceptions import StorageError

_THREAD_LOCKS: dict[str, Any] = {}
_THREAD_LOCKS_GUARD = threading.Lock()


def _thread_lock_for(filepath: str) -> threading.RLock:
    lock_path = os.path.abspath(filepath + ".lock")
    with _THREAD_LOCKS_GUARD:
        if lock_path not in _THREAD_LOCKS:
            _THREAD_LOCKS[lock_path] = threading.RLock()
        return _THREAD_LOCKS[lock_path]


class JsonStorage:
    """單一 JSON 檔案的讀寫儲存"""

    def __init__(self, filepath: str) -> None:
        self.filepath = filepath
        self._thread_lock = _thread_lock_for(filepath)
        self._lock_state = threading.local()
        self._ensure_parent_dir()

    def _ensure_parent_dir(self) -> None:
        parent = os.path.dirname(self.filepath)
        if parent and not os.path.exists(parent):
            os.makedirs(parent, exist_ok=True)

    @contextmanager
    def locked(self) -> Iterator[None]:
        """跨執行緒及跨程序鎖定同一份儲存資料。"""
        with self._thread_lock:
            depth = getattr(self._lock_state, "depth", 0)
            if depth:
                self._lock_state.depth = depth + 1
                try:
                    yield
                finally:
                    self._lock_state.depth = depth
                return

            try:
                lock_file = open(self.filepath + ".lock", "a", encoding="utf-8")
            except OSError as exc:
                raise StorageError(f"儲存檔案鎖定失敗：{exc}") from exc

            try:
                try:
                    fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
                except OSError as exc:
                    raise StorageError(f"儲存檔案鎖定失敗：{exc}") from exc
                self._lock_state.depth = 1
                try:
                    yield
                finally:
                    self._lock_state.depth = 0
            finally:
                lock_file.close()

    def read(self) -> list[dict[str, Any]]:
        """讀取 JSON 陣列；檔案不存在時回傳空陣列"""
        if not os.path.exists(self.filepath):
            return []
        try:
            with open(self.filepath, "r", encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, list):
                raise StorageError("儲存檔案格式錯誤：預期為 JSON 陣列")
            for index, item in enumerate(data):
                if not isinstance(item, dict):
                    raise StorageError(
                        f"儲存檔案格式錯誤：第 {index + 1} 筆紀錄預期為 JSON 物件"
                    )
            return data
        except json.JSONDecodeError as exc:
            raise StorageError(f"儲存檔案 JSON 解析失敗：{exc}") from exc
        except OSError as exc:
            raise StorageError(f"儲存檔案讀取失敗：{exc}") from exc

    def write(self, records: list[dict[str, Any]]) -> None:
        """將完整紀錄寫入 JSON 檔案（原子式寫入）"""
        tmp_path: str | None = None
        try:
            with tempfile.NamedTemporaryFile(
                "w",
                encoding="utf-8",
                dir=os.path.dirname(os.path.abspath(self.filepath)),
                prefix=f".{os.path.basename(self.filepath)}.",
                suffix=".tmp",
                delete=False,
            ) as f:
                tmp_path = f.name
                json.dump(records, f, ensure_ascii=False, indent=2)
            os.replace(tmp_path, self.filepath)
            tmp_path = None
        except OSError as exc:
            raise StorageError(f"儲存檔案寫入失敗：{exc}") from exc
        finally:
            if tmp_path is not None and os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass