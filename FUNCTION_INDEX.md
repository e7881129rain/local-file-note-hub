# 本機檔案檢索與歸檔工具：函數目錄

> 給 AI 的規則：**改任何檔案前，先讀本目錄，再全文讀取要改的檔案，最後才動手。**
> 目錄依 2026-12-09 的程式碼寫成。函數增減後必須更新。

## 1. 檔案與相依方向

```
note_cli.py          基礎模組，不依賴其他自家檔案
check_links.py       ← note_cli（FENCE、iter_markdown、read_text）
archiver.py          獨立，只用標準庫
app.py               ← archiver、check_links、note_cli（Streamlit 首頁，含 2 個分頁）
pages/1_檔案歸檔.py  ← archiver（獨立歸檔頁，與 app.py 的歸檔分頁功能重疊）
make_index.py        列出所有函數，用來核對本目錄
start.bat            啟動 app.py，埠號 8765
rules.json           歸檔規則
舊檔案/              舊版備份，不屬於現行程式，不要修改
```

相依只能由下往上。`note_cli.py` 不可 import 其他自家檔案。

## 2. note_cli.py（掃描與搜尋，只讀）

| 名稱 | 簽名 | 用途 |
|---|---|---|
| SKIP_DIRS | 常數 | 略過 .git、.venv、venv、node_modules、__pycache__ |
| DEFAULT_EXTENSIONS | 常數 | 預設 .md .markdown .csv .py |
| SUPPORTED_EXTENSIONS | 常數 | 支援清單；app.py 有 import 但**目前未使用** |
| HEADING / FENCE | 常數 | 標題、程式碼區塊正規式（check_links 也用 FENCE） |
| normalize_extensions | (extensions) -> tuple | 轉小寫、補前導點；空值回傳 DEFAULT_EXTENSIONS |
| iter_files | (root, extensions=None) | 走訪符合副檔名的檔案；略過 SKIP_DIRS 與含 pyvenv.cfg 的虛擬環境 |
| iter_markdown | (root) | 只走訪 .md/.markdown（舊介面相容，內部呼叫 iter_files） |
| read_text | (path) -> str | utf-8-sig → cp950 → 替代字元 |
| iter_lines | (text, title_only, is_markdown=True) | 回傳 (行號, 內容)；title_only 只對 Markdown 有效並略過程式碼區塊 |
| search_file | (path, keywords, match_any, title_only) | 依副檔名判斷是否 Markdown，回傳符合的 (行號, 行) |
| shorten | (line, keywords, width=80) | 長行截斷到關鍵字附近 |
| list_files | (root, extensions=None) | 命令列：列出檔案與行數 |
| search | (root, keywords, limit, match_any, title_only, extensions=None) | 命令列：搜尋並印出 |
| main | | 參數：root、-s、-e、--any、--title、--limit |

## 3. check_links.py（斷鏈檢查，只讀）

| 名稱 | 簽名 | 用途 |
|---|---|---|
| iter_links | (text) | 回傳 (行號, 目標)，略過程式碼區塊與行內程式碼 |
| is_broken | (note, root, link) -> bool \| None | True 斷鏈；False 正常；None 不檢查（網址、#錨點） |
| main | | 命令列入口 |

（本檔這次沒有重新讀取全文，簽名依 make_index 輸出。）

## 4. archiver.py（歸檔核心）

| 名稱 | 簽名 | 用途 |
|---|---|---|
| load_config | (config_path) -> dict | 讀 rules.json（UTF-8） |
| get_file_date_prefix | (file_path, date_source="mtime") | 日期前綴 `YYYY-MM-DD_`，來源 mtime 或 ctime |
| sanitize_stem | (stem) | 非法字元與空白換成 `_`，空字串回傳 `untitled` |
| build_target_filename | (file_path, date_source) | 日期前綴 + 清理後檔名 + 小寫副檔名；已有日期前綴不重複加 |
| match_rule | (file_path, rules) | 有 extensions 又有 keywords 時兩者都要符合；上到下先符合先用 |
| resolve_non_conflicting_path | (dest_dir, filename) | 同名時加 `_1`、`_2`（**不比對內容**） |
| append_log | (log_path, row) | 追加 CSV：timestamp, status, rule, source, destination |
| archive_folder | (source_dir, config, dry_run=True, mode="copy", target_base_override=None, selected_files=None) -> list[dict] | 預覽或執行；回傳記錄供 CLI 與 Streamlit 共用 |
| parse_args / main | | 參數：source_dir、-o、-m copy\|move、-c、--apply |

### archive_folder 細節
- `mode` 只能是 copy 或 move，否則 ValueError。**預設 copy。**
- 略過：隱藏檔（`.` 開頭）、副檔名在 `exclude_extensions`（預設 .lnk .url .tmp .crdownload）。
- `selected_files` 是檔名集合；不是 None 時只處理名單內的檔案。
- 記錄 dict 的鍵為中文：選取、狀態、規則、來源檔案、目標路徑。
- 不略過內容相同的已存在檔案；不保護設定檔與紀錄檔；不阻擋來源為程式資料夾。
- 命令列 `main()` 沒有傳 `selected_files`。

## 5. app.py（Streamlit 首頁）

常數：PICKER、MAX_ROWS=500、BASE_DIR、DEFAULT_CONFIG（BASE_DIR/rules.json）、FORMAT_OPTIONS、DEFAULT_FORMATS。

| 名稱 | 用途 |
|---|---|
| pick_folder(state_key) | 另開子程序跳出資料夾視窗，結果寫入 `st.session_state[state_key]` |
| read_files(root, extensions) | 逐一回傳 (路徑, 內容)，讀失敗顯示警告 |
| show_table(rows) | 最多顯示 500 筆 |
| list_files_ui(root, extensions) | 「列出檔案」按鈕的功能 |
| search_files_ui(root, keywords, match_any, title_only, extensions) | 「搜尋」按鈕的功能 |
| check_notes(root) | 「檢查斷鏈（MD）」；只掃 Markdown |

頁面主體（沒有函數包起來）：
- **分頁 1「檔案檢索與斷鏈」**：資料夾、格式多選、自訂副檔名、關鍵字、三個按鈕。
- **分頁 2「檔案分類歸檔」**：來源、儲存根目錄、複製／搬移單選（預設複製）、
  「掃描並預覽（Dry-Run）」→ 勾選表格 → 「執行勾選項目」；搬移模式要多勾一個確認框。
  session_state 鍵：folder、archive_src、archive_dst、preview_rows、preview_src、preview_dst。

## 6. pages/1_檔案歸檔.py

| 名稱 | 用途 |
|---|---|
| pick_source() | 選來源資料夾，寫入 session_state.source |
| make_plan(source, config_path) | **只計算清單**；略過 .lnk .url、desktop.ini、thumbs.db、`~$` 暫存檔、設定檔與紀錄檔 |
| apply_plan(plan, rows) | **複製**（copy2）；內容相同則略過；status=copied |

目的地由 `rules.json` 的 `target_base` 決定（與 app.py 分頁不同，那邊由介面指定）。
畫面上仍有「搬移」字樣，實際行為是複製。**依賴 `import filecmp`，缺少會在第二次複製時當掉。**

## 7. 不可隨意破壞的行為

1. 搜尋、斷鏈檢查、預覽都是唯讀，不可加入寫入。
2. 歸檔預設是複製；搬移必須由使用者明確選擇並再確認。
3. 正式執行前必須先預覽、再確認，兩步缺一不可。
4. `iter_files` 是所有搜尋的基礎；`iter_markdown`、`read_text`、`FENCE` 被 check_links 與 app.py 匯入，**改名或改簽名前先全專案搜尋使用處**。
5. `archive_folder` 回傳 list[dict] 且鍵為中文，app.py 的表格依賴這些鍵名。
6. 只用標準庫；唯一第三方套件是 streamlit。
7. 目標機器資源有限：逐行、逐檔處理，不整份載入。
8. 回覆與註解使用繁體中文。

## 8. AI 修改流程

1. 讀本目錄 → 2. 全文讀要改的檔案 → 3. `grep -rn "名稱" --include=*.py .` 查使用處
→ 4. 只改需要的函數 → 5. 用測試資料夾驗證（寫入功能絕不直接用真實資料）
→ 6. 更新本目錄 → 7. 回報改了什麼、測了什麼、沒測什麼。

## 9. 已知問題與限制

- [ ] `pages/1_檔案歸檔.py` 缺 `import filecmp`
- [ ] 兩套歸檔介面功能重疊，防護不一致（見第 5、6 節）
- [ ] `archive_folder` 重複執行會累積 `_1` 副本
- [ ] `舊檔案/` 未列入 SKIP_DIRS，會被搜尋掃到（推論：預設含 .py 後更明顯）
- [ ] `SUPPORTED_EXTENSIONS` 在 app.py 匯入但未使用
- 斷鏈檢查不看外部網址、#錨點、[[wiki]]、HTML a 標籤；檔名含空格而未加 `<>` 的連結會漏掉
- app.py 歸檔分頁的「全部勾選／取消」按鈕搭配 data_editor 的行為**未實測**

## 10. 變更紀錄

- 2026-12-08：建立 note_cli、check_links、app、start.bat、pages/1_檔案歸檔.py
- 2026-12-09：頁面版歸檔改為複製
- 2026-12-09（程式碼現況）：note_cli 支援多種副檔名；archive_folder 新增 mode、target_base_override、selected_files；app.py 改為雙分頁