# TaskFlow v2

輕量級任務管理工具，以 Python 標準庫實作（零外部依賴），資料儲存為單一 JSON 檔案（`data/tasks.json`）。`v2` 維持薄層 CLI、唯讀查詢語意與嚴格的錯誤通道隔離。

## 安裝與執行

無需安裝額外依賴（僅使用 Python 標準庫）。

```bash
python3 -m taskflow.cli add "買牛奶" -p high --due 2025-12-31
python3 -m taskflow.cli list
python3 -m taskflow.cli list --format json
python3 -m taskflow.cli toggle <TASK_ID>
python3 -m taskflow.cli list --stats
```

## CLI 速查（`list`）

`list` 為純唯讀查詢命令，不會修改 `data/tasks.json`；參數原樣透傳至 `TaskService.list_tasks()`（不做 `.strip()` / `.lower()` / 別名改寫），`--stats` 維持既有文字輸出。

```bash
python3 -m taskflow.cli list [--status STATUS] [--priority PRIORITY] [--keyword KEYWORD] \
  [--due-status STATUS] [--as-of YYYY-MM-DD] [--archived|--include-archived] \
  [--sort-by FIELD] [--sort-order asc|desc] [--format text|json]
```

| 類別 | 旗標 | 規則與行為 |
| :--- | :--- | :--- |
| **篩選** | `--status`、`--priority`、`--keyword` | 多條件交集；未指定為 `None` |
| **到期分類** | `--due-status`、`--as-of` | `due_date` 為 `None` 或 `""` 歸類為 `none`；`--as-of` 未填由服務層預設今日 |
| **封存相容** | `--archived`、`--include-archived` | 共用 `dest="include_archived"`，保留舊別名 |
| **排序** | `--sort-by`、`--sort-order` | 穩定排序；空值／空字串 `asc`、`desc` 皆置後，同鍵以 `task.id` 升冪 tie-breaker |
| **輸出格式** | `--format` | `text`（預設）或 `json`（複用 `Task.to_dict()`，`ensure_ascii=False`、`indent=2`）；查無資料時 `json` 輸出 `[]` 且 `stderr` 為空 |
| **結束碼** | `0` / `1` / `2` | `0`：查詢成功或空結果（`text` 提示文字、`json` 為 `[]`）；`1`：`TaskFlowError`、初始化例外或非預期例外（寫入 `stderr`、無 `Traceback`、`stdout` 為空）；`2`：非法 `--format` 等 `argparse` 攔截錯誤（寫入 `stderr`、無 `Traceback`、`stdout` 為空） |

```bash
# 常用速查
python3 -m taskflow.cli list --status todo --priority high --sort-by due --sort-order asc
python3 -m taskflow.cli list --due-status overdue --as-of 2026-12-20 --format json
python3 -m taskflow.cli list --keyword 不存在的關鍵字 --format json   # 空結果：exit 0, stdout: []
python3 -m taskflow.cli list --format xml                          # 非法格式：exit 2, stdout 為空
```

## 指令說明

| 指令 | 說明 |
|------|------|
| `add <標題>` | 新增任務（`-p` 優先級，`--due` 到期日） |
| `list` | 列出任務（支援篩選、排序、`--stats` 統計與 `--format text\|json`） |
| `toggle <ID>` | 切換任務狀態（todo → in_progress → done → archived） |
| `status <ID> <狀態>` | 直接設定狀態（嚴格遵守狀態機） |
| `update <ID>` | 編輯任務欄位（`id`、`created_at` 唯讀） |
| `delete <ID>` | 軟刪除（標記為 archived） |
| `hard-delete <ID> --confirm` | 完全刪除（需 `--confirm` 確認） |

## 執行測試與驗證

```bash
python3 -m py_compile taskflow/*.py tests/*.py
python3 -m unittest discover -s tests -v
git diff --check
git status --short
```

預期基準：Unit 2–6 收斂後共 **175 項測試全數通過（OK）**，且 `data/tasks.json` 全程未受修改。

## 資料儲存

預設資料檔案：`data/tasks.json`（JSON 格式，可直接備份或編輯；整合測試皆於暫存目錄執行並以 SHA-256 驗證未變動）。