from __future__ import annotations

import subprocess
import sys
from datetime import datetime
from pathlib import Path
import shutil

import streamlit as st

from archiver import (append_log, build_target_filename, load_config,
                      match_rule, resolve_non_conflicting_path)

APP_DIR = Path(__file__).resolve().parent.parent
SKIP_NAMES = {"desktop.ini", "thumbs.db"}
SKIP_SUFFIXES = {".lnk", ".url"}  # 捷徑不搬
PICKER = """
import sys, tkinter
from tkinter import filedialog
window = tkinter.Tk()
window.withdraw()
window.attributes("-topmost", True)
sys.stdout.buffer.write(filedialog.askdirectory().encode("utf-8"))
"""


def pick_source() -> None:
    done = subprocess.run([sys.executable, "-c", PICKER], capture_output=True)
    path = done.stdout.decode("utf-8").strip()
    if done.returncode == 0 and path:
        st.session_state.source = path



def make_plan(source: Path, config_path: Path) -> dict:
    """只計算要搬什麼，不動任何檔案。"""
    config = load_config(config_path)
    target_base = Path(config["target_base"]).expanduser()
    log_file = config.get("log_file")
    log_path = Path(log_file).expanduser() if log_file else None
    protected = {config_path.resolve()}
    if log_path:
        protected.add(log_path.resolve())

    rows = []
    for item in sorted(source.iterdir()):
        name = item.name.lower()
        if (not item.is_file() or name.startswith((".", "~$"))
                or name in SKIP_NAMES or item.suffix.lower() in SKIP_SUFFIXES
                or item.resolve() in protected):
            continue
        rule = match_rule(item, config.get("rules", []))
        folder = target_base / (rule["dest_dir"] if rule
                                else config.get("fallback_dir", "Misc"))
        new_name = build_target_filename(item, config.get("date_source", "mtime"))
        rows.append({"搬移": True, "檔案": item.name,
                     "規則": rule["name"] if rule else "FALLBACK",
                     "新檔名": new_name, "目的資料夾": str(folder)})
    return {"source": source, "log_path": log_path, "rows": rows}


def apply_plan(plan: dict, rows: list[dict]) -> None:
    """只複製預覽清單中有勾選的檔案，原檔保留。"""
    copied = skipped = 0
    for row in rows:
        item = plan["source"] / row["檔案"]
        try:
            folder = Path(row["目的資料夾"])
            folder.mkdir(parents=True, exist_ok=True)
            if not item.is_file():
                raise FileNotFoundError("來源檔案已不存在")
            same = folder / row["新檔名"]
            if same.exists() and filecmp.cmp(same, item, shallow=False):
                skipped += 1  # 之前已複製過，不重複
                continue
            target = resolve_non_conflicting_path(folder, row["新檔名"])
            shutil.copy2(str(item), str(target))
        except OSError as error:
            st.error(f"複製失敗 {item.name}：{error}")
            continue
        copied += 1
        if plan["log_path"]:
            try:
                append_log(plan["log_path"], {
                    "timestamp": datetime.now().isoformat(timespec="seconds"),
                    "status": "copied", "rule": row["規則"],
                    "source": str(item), "destination": str(target)})
            except OSError as error:
                st.warning(f"已複製但紀錄寫入失敗：{item} -> {target}（{error}）")
    st.success(f"完成：複製 {copied} 個，已存在略過 {skipped} 個（共 {len(rows)} 個）。原檔都還在。")


st.set_page_config(page_title="檔案歸檔", layout="wide")
st.title("檔案歸檔")

st.session_state.setdefault("source", "")
st.button("📁 選擇來源資料夾", on_click=pick_source)
source_text = st.text_input("來源資料夾", key="source").strip().strip('"')
config_text = st.text_input("規則設定檔", str(APP_DIR / "rules.json")).strip().strip('"')

# 路徑一改，舊的預覽就作廢

inputs = (source_text, config_text)
if st.session_state.get("plan_inputs") != inputs:
    st.session_state.pop("plan", None)

if st.button("🔍 預覽（不搬移）", type="primary"):
    st.session_state.pop("plan", None)
    source = Path(source_text).expanduser()
    if not source_text or not source.is_dir():
        st.error("找不到來源資料夾")
    elif source.resolve() == APP_DIR:
        st.error("不能整理程式所在的資料夾，否則程式檔會被搬走")
    else:
        try:
            st.session_state.plan = make_plan(source, Path(config_text).expanduser())
            st.session_state.plan_inputs = inputs
            st.session_state.plan_id = st.session_state.get("plan_id", 0) + 1
        except (OSError, ValueError, KeyError, TypeError) as error:
            st.error(f"預覽失敗，請檢查規則設定檔：{error!r}")

plan = st.session_state.get("plan")
if plan:
    if not plan["rows"]:
        st.info("沒有需要整理的檔案")
    else:
        plan_id = st.session_state.plan_id
        st.write("取消勾選的檔案不會搬移。")
        edited = st.data_editor(
            plan["rows"], hide_index=True, key=f"table{plan_id}",
            disabled=["檔案", "規則", "新檔名", "目的資料夾"])
        chosen = [row for row in edited if row["搬移"]]
        confirmed = st.checkbox(f"我已確認清單，要搬移 {len(chosen)} 個檔案",
                                key=f"confirm{plan_id}")

        if st.button("📦 正式搬移", disabled=not (confirmed and chosen)):
            apply_plan(plan, chosen)
            st.session_state.pop("plan")