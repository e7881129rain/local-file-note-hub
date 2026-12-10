from __future__ import annotations

import subprocess
import sys

import streamlit as st

_PICKER_SCRIPT = """
import sys, tkinter
from tkinter import filedialog
window = tkinter.Tk()
window.withdraw()
window.attributes("-topmost", True)
path = filedialog.askdirectory()
sys.stdout.buffer.write(path.encode("utf-8"))
"""


def pick_folder(state_key: str) -> None:
    """開啟系統資料夾選擇視窗，並將結果寫入指定的 session_state key。"""
    done = subprocess.run([sys.executable, "-c", _PICKER_SCRIPT], capture_output=True)
    if done.returncode != 0:
        st.session_state.picker_error = True
        return
    st.session_state.picker_error = False
    path = done.stdout.decode("utf-8").strip()
    if path:
        st.session_state[state_key] = path
