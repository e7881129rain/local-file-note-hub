# 本機檔案歸檔與 Markdown 知識庫工具 — 整體架構說明

## 1. 專案定位與設計原則
* **核心目標**：打造純本機運作、零付費 API 依賴、低記憶體與低 CPU 佔用的日常工作流工具。
* **技術選型**：
  * **核心邏輯層**：全部採用 Python 標準庫（`pathlib`、`re`、`shutil`、`json`、`argparse`、`csv`、`os`、`urllib.parse`），可獨立透過命令列（CLI）執行。
  * **圖形介面層**：使用 `streamlit` 搭配子程序呼叫內建 `tkinter` 檔案選擇對話框，提供輕量化的本機瀏覽器 App 體驗（透過 Edge `--app` 模式啟動）。

---

## 2. 目錄與檔案結構總覽

```text
專案根目錄/
├── start.bat          # Windows 一鍵啟動腳本（清理舊程序 + 啟動 Streamlit + 開啟視窗）
├── app.py             # Streamlit Web UI 主程式（目前整合筆記列表、搜尋、斷鏈檢查）
├── archiver.py        # 檔案自動分類、日期前綴命名與安全歸檔 CLI 工具
├── rules.json         # archiver.py 的分類規則、目標根目錄與紀錄檔設定
├── note_cli.py        # Markdown 檔案遍歷、多編碼讀取與關鍵字搜尋模組／CLI
└── check_links.py     # Markdown 本機相對／根目錄連結斷鏈檢查模組／CLI
```

---

## 3. 各模組職責與資料流架構

```text
[外部來源資料夾 / 下載區]
        │
        ▼  (讀取 rules.json)
  ┌───────────┐
  │archiver.py│ ──(預設 Dry-Run 預覽 / --apply 實際搬移)──▶ [目標分類資料夾 Archive/*]
  └───────────┘                                                │
        │                                                      ▼
        └────(寫入紀錄)────▶ [archive_log.csv]         [Markdown 知識庫根目錄]
                                                               │
                                   ┌───────────────────────────┴───────────────────────────┐
                                   ▼                                                       ▼
                            ┌─────────────┐                                         ┌──────────────┐
                            │ note_cli.py │                                         │check_links.py│
                            └─────────────┘                                         └──────────────┘
                            • 遍歷 .md/.markdown                                    • 解析行內與參考連結
                            • UTF-8 / Big5 容錯讀取                                  • 略過程式區塊與網址
                            • 全文 / 僅標題關鍵字搜尋                                • 驗證本機路徑是否存在
                                   │                                                       │
                                   └───────────────────────────┬───────────────────────────┘
                                                               ▼
                                                        ┌─────────────┐
                                                        │   app.py    │ ◀── [start.bat 啟動]
                                                        └─────────────┘
                                                        • 資料夾選擇器 (tkinter 子程序)
                                                        • 列出筆記 / 搜尋 / 斷鏈檢查介面
                                                        • 表格預覽 (上限 500 筆)
```

---

## 4. 核心模組詳細規格

### A. 檔案自動歸檔器（`archiver.py` + `rules.json`）
* **輸入**：來源資料夾路徑（`source_dir`）與設定檔（`rules.json`）。
* **處理管線**：
  1. 掃描來源資料夾頂層檔案（略過子資料夾與 `.` 開頭的隱藏檔）。
  2. 依序比對 `rules.json` 中的 `extensions`（副檔名）與 `keywords`（檔名關鍵字）；皆未命中則歸入 `fallback_dir`（預設 `Misc`）。
  3. 清理檔名非法字元與多餘空白，並依 `mtime` 或 `ctime` 補上 `YYYY-MM-DD_` 前綴（已有日期前綴則略過）。
  4. 檢查目標位置是否已有同名檔案，若有則自動附加 `_1`、`_2` 序號防覆蓋。
* **安全機制**：未加 `--apply` 時一律為 `[DRY-RUN]` 預覽模式；正式搬移時同步寫入 `archive_log.csv`。

### B. 知識庫檢索模組（`note_cli.py`）
* **目錄遍歷（`iter_markdown`）**：遞迴搜尋 `.md` 與 `.markdown`，自動略過 `.git`、`.venv`、`venv`、`node_modules`、`__pycache__` 及含 `pyvenv.cfg` 的虛擬環境資料夾。
* **編碼容錯（`read_text`）**：依序嘗試 `utf-8-sig`、`cp950`（Big5），最後以 `utf-8` 替代字元讀取，避免舊筆記編碼錯誤中斷。
* **搜尋引擎（`search_file`）**：支援多關鍵字交集（預設）或聯集（`--any`）、僅搜尋 `#` 標題（`--title`，自動略過 ```` ``` ```` 或 `~~~` 程式碼區塊）與關鍵字前後文擷取（`shorten`）。

### C. 本機斷鏈檢查器（`check_links.py`）
* **連結解析（`iter_links`）**：利用正則表達式擷取 `[文字](目標)`、`![圖片](目標)` 與 `[代號]: 目標`，自動排除程式碼區塊、行內反引號程式碼。
* **路徑驗證（`is_broken`）**：
  * 略過 `#` 頁內錨點、`//` 協定相對網址及 `http:`、`mailto:` 等外部 URL。
  * 支援 URL 解碼（`unquote`）、移除連結尾端 `#錨點`、區分 `/`（相對於知識庫根目錄）與一般相對路徑（相對於該筆記所在資料夾）。

### D. 桌面網頁介面與啟動器（`app.py` + `start.bat`）
* **啟動流程（`start.bat`）**：
  1. 透過 PowerShell 找出並關閉先前佔用 `--server.port 8765` 的 Python 程序。
  2. 背景輪詢 `http://localhost:8765/_stcore/health`，就緒後以 Microsoft Edge `--app` 無邊框視窗模式開啟。
  3. 以無頭模式（`--server.headless true`）啟動 Streamlit 服務。
* **介面功能（`app.py`）**：
  * 透過獨立子程序呼叫 `tkinter.filedialog.askdirectory()`，避免主執行緒衝突。
  * 提供「列出筆記」、「搜尋」、「檢查斷鏈」三大操作，結果統一以 DataFrame 呈現（上限 500 筆以維持瀏覽器流暢）。

---

## 5. 目前整合狀態與後續擴充方向
* **已完成整合**：`start.bat` $\rightarrow$ `app.py` $\rightarrow$ `note_cli.py` / `check_links.py` 的知識庫瀏覽與檢查閉環已完整串接。
* **待整合／優化項目**：
  1. **UI 整合歸檔功能**：目前 `archiver.py` 仍為獨立 CLI，未來可在 `app.py` 新增分頁（`st.tabs`），提供「預覽歸檔（Dry-Run）」與「確認執行歸檔」介面。
  2. **設定檔路徑對齊**：確認 `rules.json` 的 `target_base` 與 `log_file` 指向你實際的 Windows 歸檔目錄，並可視需求加入排除規則（如略過 `.lnk` 捷徑或特定系統檔）。