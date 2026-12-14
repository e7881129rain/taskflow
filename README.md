# TaskFlow v1

輕量級任務管理工具，以 Python 標準庫實作，資料儲存為單一 JSON 檔案。

## 安裝與執行

無需安裝額外依賴（僅使用 Python 標準庫）。

```bash
python3 -m taskflow.cli add "買牛奶" -p high --due 2025-12-31
python3 -m taskflow.cli list
python3 -m taskflow.cli toggle <TASK_ID>
python3 -m taskflow.cli list --stats
```

## 指令說明

| 指令 | 說明 |
|------|------|
| `add <標題>` | 新增任務（`-p` 優先級，`--due` 到期日） |
| `list` | 列出任務（`-s` 狀態篩選，`-p` 優先級篩選，`--stats` 統計） |
| `toggle <ID>` | 切換任務狀態（todo → in_progress → done → archived） |
| `status <ID> <狀態>` | 直接設定狀態（嚴格遵守狀態機） |
| `update <ID>` | 編輯任務欄位（`id`、`created_at` 唯讀） |
| `delete <ID>` | 軟刪除（標記為 archived） |
| `hard-delete <ID> --confirm` | 完全刪除（需 `--confirm` 確認） |

## 執行測試

```bash
python3 -m unittest discover tests/
```

## 資料儲存

預設資料檔案：`data/tasks.json`（JSON 格式，可直接備份或編輯）