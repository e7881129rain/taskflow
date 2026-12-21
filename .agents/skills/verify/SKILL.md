---
name: verify
description: 驗證 TaskFlow：編譯、測試、格式檢查，並確認 data/tasks.json 未被改動。在宣告任務完成前使用。
---

# verify

## 前置檢查
- 確認目前在專案根目錄（有 `taskflow/` 與 `tests/`），否則停止並回報。
- 本指令唯讀：不修改任何檔案。
- 記錄 `data/tasks.json` 的雜湊（檔案不存在會印 `MISSING`）：
  `python3 -c "import hashlib,os;p='data/tasks.json';print(hashlib.sha256(open(p,'rb').read()).hexdigest() if os.path.exists(p) else 'MISSING')"`

## 步驟（依序執行，貼出每步實際輸出；不要用管線）
1. `python3 -m py_compile taskflow/*.py tests/*.py`
2. `python3 -m unittest discover -s tests -v`
3. `git diff --check`
4. `git status --short`
5. 再執行一次前置的雜湊指令，與前置記錄比對。

## 失敗處理
- 任一步失敗：停止，貼出完整錯誤，不自行修改程式。
- 同一問題修 3 輪未過：停手並回報卡點（見 CLAUDE.md）。
- 雜湊不一致：視為嚴重問題，立即回報，不得提交。
- 測試總數與 CLAUDE.md「驗證」區的基準不同：說明原因，並提醒同一個 commit 更新 README 與 CLAUDE.md。

## 成功回報（固定格式）
- 編譯：通過／失敗
- 測試：`Ran N tests`、`OK`（基準數見 CLAUDE.md）
- 格式檢查：通過／失敗
- `data/tasks.json`：未變動／已變動
- 未提交的變更清單（來自 `git status --short`）

## 禁止
- 不得執行 `git commit`、`git push`、建 tag，也不得刪檔。
