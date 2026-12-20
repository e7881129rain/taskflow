# AGENTS.md — TaskFlow 協作規範

本檔給所有 AI 程式設計代理（Cline、Copilot、Codex 等）。專案規則的唯一來源是 `CLAUDE.md`，本檔只補充審查標準與角色分工，不重複規則。

## 1. 專案
Python 3 標準庫 CLI，JSON 儲存。結構、規則、CLI 契約、驗證指令見 `CLAUDE.md`。資料欄位與狀態機以 `taskflow/models.py`、`taskflow/service.py` 為準。

## 2. 審查四維標準
1. 結構與語法：區塊完整、無未定義變數，`py_compile` 通過。
2. 資料保護與不變量：`id`、`created_at` 唯讀；狀態機不被非法跳轉破壞；測試不得改動 `data/tasks.json`。
3. 異常與邊界：空字串、超長標題、不存在的 ID、損毀的 JSON 檔；錯誤走 `stderr`，`stdout` 不被污染。
4. 結束碼與輸出契約：exit 0/1/2 與 `--format json` 輸出符合 README，無 `Traceback`。

## 3. 角色分工
- 主實作代理（如 Cline）：依規格規劃與修改，單一職責、小步迭代。
- 第二意見審查代理（如 Copilot／Codex）：審查模式下僅輸出問題清單、風險等級（P0/P1/P2）與建議改法；除非使用者明確指示，不直接改寫專案檔案。

## 4. 命名與錯誤訊息
- 函式變數 `snake_case`，類別 `PascalCase`，常數 `UPPER_SNAKE_CASE`。
- 錯誤訊息對使用者友善且明確，不暴露堆疊追蹤。
