# AGENTS.md — TaskFlow 協作規範

本檔給所有 AI 程式設計代理（Cline、Copilot、Codex 等）。專案規則的來源是 `CLAUDE.md`（含 `docs/error-log.md`，優先序見 `CLAUDE.md` 第 3 行）。代理未必會自動載入 `CLAUDE.md`，所以第 2 節同文收錄必守規則；兩處衝突時以 `CLAUDE.md` 為準。

## 1. 專案
Python 3 標準庫 CLI，JSON 儲存。結構與 CLI 契約見 `CLAUDE.md`。資料欄位與狀態機以 `taskflow/models.py`、`taskflow/service.py` 為準。

## 2. 必守規則（`CLAUDE.md` 的同文副本，修改時同一個 commit 一起改）
- MUST 修改前先列出檔案、變更點、驗收方式，等我確認再動手
- MUST 每次只做當前任務，小步迭代
- MUST 更新時過濾 `id`、`created_at`（建立後唯讀）
- MUST 同一問題修 3 輪未過就停手，回報卡點，不繼續重試
- [安全] MUST 派 subagent 前先取得我同意（幾個、做什麼）
- [安全] MUST NOT 未經我核准：刪檔、`git push`、建 tag、改 CI、執行外部腳本
- [安全] MUST NOT 修改或提交 `data/tasks.json`
- MUST NOT 修改 `models.py`、`service.py`、`repository.py`、`exceptions.py`，除非我明確要求
- MUST NOT 順手重構無關程式碼
- MUST NOT 讓 `Traceback` 出現在終端
- MUST 完成前執行並貼出實際輸出；未跑不得宣告完成

```bash
python3 -m py_compile taskflow/*.py tests/*.py
python3 -m unittest discover -s tests -v
git diff --check
git status --short
```

## 3. 審查四維標準
1. 結構與語法：區塊完整、無未定義變數，`py_compile` 通過。
2. 資料保護與不變量：`id`、`created_at` 唯讀；狀態機不被非法跳轉破壞；測試不得改動 `data/tasks.json`。
3. 異常與邊界：空字串、超長標題、不存在的 ID、損毀的 JSON 檔；錯誤走 `stderr`，`stdout` 不被污染。
4. 結束碼與輸出契約：exit 0/1/2 與 `--format json` 輸出符合 README，無 `Traceback`。

## 4. 角色分工
- 主實作代理（如 Cline）：依規格規劃與修改，單一職責、小步迭代。
- 第二意見審查代理（如 Copilot／Codex）：審查模式下僅輸出問題清單、風險等級（P0/P1/P2）與建議改法；除非使用者明確指示，不直接改寫專案檔案。

## 5. 命名與錯誤訊息
- 函式變數 `snake_case`，類別 `PascalCase`，常數 `UPPER_SNAKE_CASE`。
- 錯誤訊息對使用者友善且明確，不暴露堆疊追蹤。
