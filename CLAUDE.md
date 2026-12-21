# CLAUDE.md — TaskFlow

Python 3 標準庫 CLI，零外部依賴，JSON 儲存。衝突優先級：[安全] 規則 > 我當前的要求 > docs/error-log.md > 本檔 > README。

同文副本：`AGENTS.md` 收錄 [安全] 規則與驗證指令，修改時同一個 commit 一起改。

## 結構
- `taskflow/`：`cli.py`（薄層）、`service.py`、`repository.py`、`storage.py`、`models.py`、`validators.py`、`exceptions.py`
- `tests/`：unittest，整合測試一律用暫存目錄

## 規則
- MUST 修改前先列出檔案、變更點、驗收方式，等我確認再動手
- MUST 每次只做當前任務，小步迭代
- MUST 只用標準庫；函式變數 `snake_case`、類別 `PascalCase`、常數 `UPPER_SNAKE_CASE`
- MUST 依狀態機流轉：todo → in_progress → done → archived
- MUST 更新時過濾 `id`、`created_at`（建立後唯讀）
- MUST 改行為時同步補測試
- MUST 同一問題修 3 輪未過就停手，回報卡點，不繼續重試
- MUST 我每次糾正，都寫進 docs/error-log.md（門檻＋真實案例）
- [安全] MUST 派 subagent 前先取得我同意（幾個、做什麼）
- [安全] MUST NOT 未經我核准：刪檔、`git push`、建 tag、改 CI、執行外部腳本
- [安全] MUST NOT 修改或提交 `data/tasks.json`
- MUST NOT 修改 `models.py`、`service.py`、`repository.py`、`exceptions.py`，除非我明確要求
- MUST NOT 順手重構無關程式碼
- MUST NOT 讓 `Traceback` 出現在終端

## CLI 契約（細節見 README）
- exit 0 成功；exit 1 為 `TaskFlowError`／初始化／非預期例外，且 `stdout` 必須為空；exit 2 為 argparse 錯誤（`parse_args()` 留在 `try` 外）
- `list` 為純唯讀命令

## 驗證
```bash
python3 -m py_compile taskflow/*.py tests/*.py
python3 -m unittest discover -s tests -v
git diff --check
git status --short
```
- MUST 完成前執行並貼出實際輸出；未跑不得宣告完成
- SHOULD 測試基準為 177；變動時同一個 commit 更新 README 與本檔

## 回報
修改檔案 → 驗證輸出 → 未處理風險
