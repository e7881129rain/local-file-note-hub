# 本機檔案檢索與歸檔工具

一套純本機運作、零付費 API、低耗能的 Python 與 Streamlit 工作流，涵蓋「依規則分類與命名歸檔」、「多格式文字檔檢索」與「Markdown 斷鏈檢查」。

## 功能特色

* **純本機與零付費 API**：資料與檔案皆在本機處理，不呼叫付費外部 API，也避開高耗能的影音或影像模型處理。
* **檔案分類歸檔（`archiver.py` + `rules.json`）**：
  * 支援依副檔名與檔名關鍵字分類，並可設定 `exclude_extensions` 排除捷徑或未完成暫存檔（如 `.lnk`、`.url`、`.tmp`、`.crdownload`、`.ini`）。
  * 自動清理檔名特殊字元、補上 `YYYY-MM-DD_` 日期前綴，並在目標檔名衝突時自動加上序號避免覆蓋。
  * 支援 `copy`（預設，使用 `shutil.copy2` 保留時間戳）與 `move` 模式，以及自訂儲存根目錄與 `archive_log.csv` 紀錄。
* **多格式文字檢索與 Markdown 斷鏈檢查（`note_cli.py` + `check_links.py`）**：
  * 支援 `.md`、`.markdown`、`.csv`、`.py` 等文字檔列出與關鍵字搜尋（可搭配 `--any` 任一符合、`--title` 僅限 Markdown 標題、`--limit` 限制每檔顯示行數，並嘗試以 `utf-8-sig`、`cp950` 讀取）。
  * 檢查 Markdown 內嵌連結與參考連結的本機相對路徑或根目錄路徑是否存在，略過程式碼區塊、行內程式碼、網址與頁內錨點。
* **Streamlit 網頁介面與啟動腳本（`app.py` + `.bat`）**：
  * 提供「檔案檢索與斷鏈」與「檔案分類歸檔」雙分頁介面，支援資料夾選取視窗、Dry-Run 預覽、逐檔勾選與搬移二次確認。
  * 可透過批次檔重啟既有 `8765` port 服務並開啟本機介面。

## 專案檔案總覽

* `app.py`：Streamlit 網頁主介面。
* `archiver.py`：檔案分類、檔名正規化與複製／搬移核心模組，亦支援 CLI 執行。
* `rules.json`：檔案歸檔分類規則、排除副檔名與預設路徑設定檔。
* `note_cli.py`：多格式文字檔走訪、多編碼讀取與關鍵字搜尋模組／CLI。
* `check_links.py`：Markdown 本機連結斷鏈檢查模組／CLI。
* `start.bat`：Windows 批次啟動腳本（port `8765`）。

## 快速開始

### 1. 啟動 Streamlit 介面
* **Windows 批次檔**：直接執行 `start.bat`，腳本會先關閉舊的 `8765` port 程序，啟動 Streamlit 伺服器後以 Edge 開啟 `http://localhost:8765`。
* **命令列啟動**：
  ```bash
  python -m streamlit run app.py --server.port 8765 --server.address localhost
  ```

### 2. 命令列（CLI）操作範例
* **檔案歸檔 Dry-Run 預覽（預設 `copy` 模式）**：
  ```bash
  python archiver.py "C:\Users\Student_USER\Desktop" -o "D:\Archive" --mode copy
  ```
* **多格式檔案搜尋（例如 `.csv` 與 `.py`）**：
  ```bash
  python note_cli.py "C:\path\to\folder" -e .csv .py -s 關鍵字
  ```
* **Markdown 斷鏈檢查**：
  ```bash
  python check_links.py "C:\path\to\notes"
  ```

## 詳細使用說明
完整操作步驟、參數說明與安全防呆建議請參閱 [使用手冊.md](使用手冊.md)。
