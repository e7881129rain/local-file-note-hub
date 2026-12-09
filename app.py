from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import streamlit as st

from archiver import archive_folder, load_config
from check_links import is_broken, iter_links
from note_cli import SUPPORTED_EXTENSIONS, iter_files, iter_markdown, read_text, search_file

PICKER = """
import sys, tkinter
from tkinter import filedialog
window = tkinter.Tk()
window.withdraw()
window.attributes("-topmost", True)
path = filedialog.askdirectory()
sys.stdout.buffer.write(path.encode("utf-8"))
"""
MAX_ROWS = 500
BASE_DIR = Path(__file__).parent
DEFAULT_CONFIG = BASE_DIR / "rules.json"
FORMAT_OPTIONS = [".md", ".csv", ".py", ".txt", ".json", ".sql", ".log"]
DEFAULT_FORMATS = [".md", ".csv", ".py"]


def pick_folder(state_key: str) -> None:
    done = subprocess.run([sys.executable, "-c", PICKER], capture_output=True)
    if done.returncode != 0:
        st.session_state.picker_error = True
        return
    st.session_state.picker_error = False
    path = done.stdout.decode("utf-8").strip()
    if path:
        st.session_state[state_key] = path


def read_files(root: Path, extensions: list[str]):
    """逐一回傳 (檔案路徑, 內容)，讀不到的檔案顯示警告。"""
    for file_path in iter_files(root, extensions):
        try:
            yield file_path, read_text(file_path)
        except OSError as error:
            st.warning(f"無法讀取 {file_path}：{error}")


def show_table(rows: list[dict]) -> None:
    if len(rows) > MAX_ROWS:
        st.info(f"共 {len(rows)} 筆，只顯示前 {MAX_ROWS} 筆")
    if rows:
        st.dataframe(rows[:MAX_ROWS], hide_index=True)


def list_files_ui(root: Path, extensions: list[str]) -> None:
    rows = [
        {
            "檔案": str(path.relative_to(root)),
            "格式": path.suffix.lower(),
            "行數": len(text.splitlines()),
        }
        for path, text in read_files(root, extensions)
    ]
    st.success(f"共 {len(rows)} 個檔案（{', '.join(extensions)}），{sum(r['行數'] for r in rows)} 行")
    show_table(rows)


def search_files_ui(root: Path, keywords: list[str], match_any: bool,
                    title_only: bool, extensions: list[str]) -> None:
    rows = []
    for path in iter_files(root, extensions):
        try:
            for number, line in search_file(path, keywords, match_any, title_only):
                rows.append({
                    "檔案": str(path.relative_to(root)),
                    "格式": path.suffix.lower(),
                    "行號": number,
                    "內容": line,
                })
        except OSError as error:
            st.warning(f"無法讀取 {path}：{error}")
    files = len({row["檔案"] for row in rows})
    st.success(f"{files} 個檔案，{len(rows)} 行符合")
    show_table(rows)


def check_notes(root: Path) -> None:
    rows = []
    files = checked = 0
    for note in iter_markdown(root):
        try:
            text = read_text(note)
        except OSError as error:
            st.warning(f"無法讀取 {note}：{error}")
            continue
        files += 1
        for number, link in iter_links(text):
            result = is_broken(note, root, link)
            if result is None:
                continue
            checked += 1
            if result:
                rows.append({
                    "檔案": str(note.relative_to(root)),
                    "行號": number,
                    "找不到的目標": link,
                })
    st.success(f"掃描 {files} 個 Markdown 檔，檢查 {checked} 個本機連結，斷鏈 {len(rows)} 個")
    show_table(rows)


st.set_page_config(page_title="本機檔案檢索與歸檔工具", layout="wide")
st.title("本機檔案檢索與歸檔工具")

if st.session_state.get("picker_error"):
    st.warning("無法開啟選擇視窗，請直接貼上路徑")

tab_kb, tab_archive = st.tabs(["📚 檔案檢索與斷鏈", "🗂️ 檔案分類歸檔"])

with tab_kb:
    st.session_state.setdefault("folder", str(BASE_DIR))
    st.button("📁 選擇資料夾", on_click=pick_folder, args=("folder",))
    folder = st.text_input("搜尋路徑", key="folder").strip().strip('"')

    selected_formats = st.multiselect(
        "選擇搜尋檔案格式",
        options=FORMAT_OPTIONS,
        default=DEFAULT_FORMATS,
        help="可勾選多個格式；亦可下方補充其他副檔名（例如 .ini, .toml）",
    )
    extra_ext_raw = st.text_input(
        "自訂補充副檔名（選填，以逗號或空格分隔，例如：.ini, .yaml）",
        value="",
    )

    extra_exts = []
    for token in extra_ext_raw.replace(",", " ").split():
        ext = token.strip().lower()
        if ext:
            if not ext.startswith("."):
                ext = f".{ext}"
            if ext not in extra_exts:
                extra_exts.append(ext)

    active_extensions = list(dict.fromkeys(selected_formats + extra_exts))

    query = st.text_input("關鍵字（多個請用空格分開）")
    left, right = st.columns(2)
    match_any = left.checkbox("任一關鍵字符合即可")
    title_only = right.checkbox("只搜尋標題（僅適用於 .md / .markdown）")

    col1, col2, col3 = st.columns(3)
    do_list = col1.button("列出檔案")
    do_search = col2.button("搜尋", type="primary")
    do_check = col3.button("檢查斷鏈（MD）")

    if do_list or do_search or do_check:
        root = Path(folder).expanduser()
        if not folder or not root.is_dir():
            st.error("找不到資料夾，請重新選擇")
        elif do_search and not query.split():
            st.error("請輸入關鍵字")
        elif (do_list or do_search) and not active_extensions:
            st.error("請至少選擇或輸入一種檔案格式")
        else:
            with st.spinner("處理中..."):
                if do_list:
                    list_files_ui(root, active_extensions)
                elif do_search:
                    search_files_ui(root, query.split(), match_any, title_only, active_extensions)
                else:
                    check_notes(root)

with tab_archive:
    st.session_state.setdefault("archive_src", str(Path.home() / "Downloads"))
    st.session_state.setdefault("archive_dst", str(Path.home() / "Documents" / "Archive"))
    st.session_state.setdefault("preview_rows", [])

    src_col, dst_col = st.columns(2)
    with src_col:
        st.button("📂 選擇來源資料夾", on_click=pick_folder, args=("archive_src",))
        archive_src = st.text_input("來源資料夾（要整理的目錄）", key="archive_src").strip().strip('"')
    with dst_col:
        st.button("💾 選擇儲存資料夾", on_click=pick_folder, args=("archive_dst",))
        archive_dst = st.text_input("儲存根目錄（分類子資料夾會建在此處）", key="archive_dst").strip().strip('"')

    mode_label = st.radio(
        "檔案處理方式",
        options=["複製檔案（保留原檔，較安全）", "搬移檔案（移除來源檔）"],
        horizontal=True,
    )
    mode = "copy" if mode_label.startswith("複製") else "move"

    if st.button("🔍 1. 掃描並預覽（Dry-Run）"):
        src_path = Path(archive_src).expanduser()
        dst_path = Path(archive_dst).expanduser()
        if not archive_src or not src_path.is_dir():
            st.error("找不到來源資料夾，請重新選擇")
        elif not archive_dst:
            st.error("請指定儲存資料夾")
        elif not DEFAULT_CONFIG.is_file():
            st.error(f"找不到規則設定檔：{DEFAULT_CONFIG}")
        else:
            try:
                config = load_config(DEFAULT_CONFIG)
                st.session_state.preview_rows = archive_folder(
                    source_dir=src_path,
                    config=config,
                    dry_run=True,
                    mode=mode,
                    target_base_override=dst_path,
                )
                st.session_state.preview_src = str(src_path)
                st.session_state.preview_dst = str(dst_path)
            except Exception as error:
                st.error(f"預覽失敗：{error}")

    preview_rows = st.session_state.get("preview_rows", [])
    if preview_rows:
        st.info("請在下方表格勾選要處理的檔案（預設全選），確認後再按執行。")
        sel_col1, sel_col2, _ = st.columns([1, 1, 4])
        if sel_col1.button("☑️ 全部勾選"):
            for r in preview_rows:
                r["選取"] = True
            st.rerun()
        if sel_col2.button("⬜ 全部取消"):
            for r in preview_rows:
                r["選取"] = False
            st.rerun()

        edited_rows = st.data_editor(
            preview_rows,
            hide_index=True,
            disabled=["狀態", "規則", "來源檔案", "目標路徑"],
            key="archive_editor",
        )

        selected_names = {r["來源檔案"] for r in edited_rows if r.get("選取")}
        st.caption(f"目前已勾選 {len(selected_names)} / {len(edited_rows)} 個檔案")

        confirm_move = True
        if mode == "move":
            confirm_move = st.checkbox("⚠️ 我已確認要「搬移」勾選的檔案（來源資料夾內的原檔將會被移除）")

        if st.button(f"✅ 2. 執行勾選項目（{len(selected_names)} 個）", type="primary", disabled=(len(selected_names) == 0 or not confirm_move)):
            src_path = Path(st.session_state.get("preview_src", archive_src)).expanduser()
            dst_path = Path(st.session_state.get("preview_dst", archive_dst)).expanduser()
            try:
                config = load_config(DEFAULT_CONFIG)
                done_rows = archive_folder(
                    source_dir=src_path,
                    config=config,
                    dry_run=False,
                    mode=mode,
                    target_base_override=dst_path,
                    selected_files=selected_names,
                )
                action_word = "複製" if mode == "copy" else "搬移"
                skipped = sum(1 for r in done_rows if r["狀態"] == "已存在略過")
                st.success(f"{action_word}完成：{len(done_rows) - skipped} 個，已存在略過 {skipped} 個")
                show_table(done_rows)
                st.session_state.preview_rows = []
            except Exception as error:
                st.error(f"執行失敗：{error}")
