# 專案：本機知識庫與歸檔工具

## 修改前必讀（每次）

1. 先讀 `FUNCTION_INDEX.md`，再全文讀取要改的檔案，不憑記憶修改。
2. 改函數前先搜尋使用處：`grep -rn "函數名" --include=*.py .`
3. 只改需要改的函數，不順手重構。
4. 新增、改名、刪除函數後，更新 `FUNCTION_INDEX.md`。
5. 涉及寫入檔案的功能，只在測試資料夾驗證。

## 專案限制

- 只用 Python 標準庫，唯一例外是 streamlit。
- 搜尋、斷鏈、預覽維持唯讀；歸檔介面是「複製」，不是搬移。
- 使用者電腦資源有限（2015 MacBook Air 8GB；Windows 也會用），逐行或逐檔處理，不整份載入。
- 回覆與註解使用繁體中文。

## Agent skills

### Issue tracker

Issues are stored as local Markdown files under `.scratch/<feature>/`. See `docs/agents/issue-tracker.md`.

### Domain docs

Single-context repository layout (`GLOSSARY.md` and `docs/adr/` at root). See `docs/agents/domain.md`.



## Agent skills

### Issue tracker

Issues are stored as local Markdown files under `.scratch/<feature>/`. See `docs/agents/issue-tracker.md`.

### Domain docs

Single-context repository layout (`GLOSSARY.md` and `docs/adr/` at root). See `docs/agents/domain.md`.
