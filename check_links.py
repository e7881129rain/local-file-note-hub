# 本機連結斷鏈檢查

from __future__ import annotations

import argparse
import re
from pathlib import Path
from urllib.parse import unquote

from note_cli import FENCE, iter_markdown, read_text

TARGET = r"(<[^<>]*>|(?:[^()\s]|\([^()\s]*\))+)"
INLINE_LINK = re.compile(r"\]\(\s*" + TARGET + r"""(?:\s+(?:"[^"]*"|'[^']*'))?\s*\)""")
REF_LINK = re.compile(r"^ {0,3}\[[^\]^]+\]:\s*(<[^<>]*>|\S+)")
INLINE_CODE = re.compile(r"(`+).+?\1")
URL_SCHEME = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]+:")


def iter_links(text: str):
    """回傳 (行號, 連結目標)，略過程式碼區塊與行內程式碼。"""
    fence = ""
    for number, line in enumerate(text.splitlines(), start=1):
        match = FENCE.match(line)
        if fence:
            if match and match[1].startswith(fence) and not match[2].strip():
                fence = ""
            continue
        if match:
            fence = match[1]
            continue
        line = INLINE_CODE.sub("", line)
        for found in INLINE_LINK.finditer(line):
            yield number, found[1]
        ref = REF_LINK.match(line)
        if ref:
            yield number, ref[1]


def is_broken(note: Path, root: Path, link: str) -> bool | None:
    """True 為斷鏈，False 為正常，None 為不檢查（網址、頁內錨點）。"""
    link = link.strip("<>").strip()
    if not link or link.startswith(("#", "//")) or URL_SCHEME.match(link):
        return None
    link = unquote(link.split("#", 1)[0].split("?", 1)[0])
    if link.startswith("/"):
        target = root / link.lstrip("/")
    else:
        target = note.parent / link
    try:
        return not target.exists()
    except OSError:
        return True


def main() -> None:
    parser = argparse.ArgumentParser(description="Markdown 相對路徑斷鏈檢查")
    parser.add_argument("root", nargs="?", default=".",
                        help="筆記資料夾（預設：目前資料夾）")
    args = parser.parse_args()

    root = Path(args.root).expanduser()
    if not root.is_dir():
        parser.error(f"找不到資料夾：{root}")

    file_count = checked = broken = 0
    for note in iter_markdown(root):
        try:
            text = read_text(note)
        except OSError as error:
            print(f"[無法讀取] {note}：{error}")
            continue
        file_count += 1
        for number, link in iter_links(text):
            result = is_broken(note, root, link)
            if result is None:
                continue
            checked += 1
            if result:
                broken += 1
                print(f"{note.relative_to(root)}:{number}  找不到 -> {link}")

    print(f"\n掃描 {file_count} 個檔案，檢查 {checked} 個本機連結，斷鏈 {broken} 個")


if __name__ == "__main__":
    main()
