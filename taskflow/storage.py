"""JSON 檔案儲存層（Repository 的底層實作）"""

from __future__ import annotations

import json
import os
from typing import Any

from taskflow.exceptions import StorageError


class JsonStorage:
    """單一 JSON 檔案的讀寫儲存"""

    def __init__(self, filepath: str) -> None:
        self.filepath = filepath
        self._ensure_parent_dir()

    def _ensure_parent_dir(self) -> None:
        parent = os.path.dirname(self.filepath)
        if parent and not os.path.exists(parent):
            os.makedirs(parent, exist_ok=True)

    def read(self) -> list[dict[str, Any]]:
        """讀取 JSON 陣列；檔案不存在時回傳空陣列"""
        if not os.path.exists(self.filepath):
            return []
        try:
            with open(self.filepath, "r", encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, list):
                raise StorageError("儲存檔案格式錯誤：預期為 JSON 陣列")
            return data
        except json.JSONDecodeError as exc:
            raise StorageError(f"儲存檔案 JSON 解析失敗：{exc}") from exc
        except OSError as exc:
            raise StorageError(f"儲存檔案讀取失敗：{exc}") from exc

    def write(self, records: list[dict[str, Any]]) -> None:
        """將完整紀錄寫入 JSON 檔案（原子式寫入）"""
        tmp_path = self.filepath + ".tmp"
        try:
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(records, f, ensure_ascii=False, indent=2)
            os.replace(tmp_path, self.filepath)
        except OSError as exc:
            # 清理暫存檔
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass
            raise StorageError(f"儲存檔案寫入失敗：{exc}") from exc