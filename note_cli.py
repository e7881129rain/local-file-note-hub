# 列出檔案、關鍵字搜尋（支援 Markdown、CSV、Python 等文字檔）

from __future__ import annotations

import argparse
import os
import re
from pathlib import Path

SKIP_DIRS = {".git", ".venv", "venv", "node_modules", "__pycache__"}
DEFAULT_EXTENSIONS = (".md", ".markdown", ".csv", ".py")
SUPPORTED_EXTENSIONS = (".md", ".markdown", ".txt", ".csv", ".py", ".json", ".sql", ".log")
HEADING = re.compile(r"^ {0,3}#{1,6}\s")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")


def normalize_extensions(extensions: list[str] | tuple[str, ...] | None) -> tuple[str, ...]:
    """將副檔名標準化為小寫並加上前導點號。"""
    if not extensions:
        return DEFAULT_EXTENSIONS
    normalized: list[str] = []
    for ext in extensions:
        cleaned = ext.strip().lower()
        if not cleaned:
            continue
        if not cleaned.startswith("."):
            cleaned = f".{cleaned}"
        if cleaned not in normalized:
            normalized.append(cleaned)
    return tuple(normalized) or DEFAULT_EXTENSIONS


def iter_files(root: Path, extensions: list[str] | tuple[str, ...] | None = None):
    """逐一找出 root 底下符合指定副檔名的文字檔，略過不需要的資料夾。"""
    exts = normalize_extensions(extensions)
    for current, dirs, files in os.walk(root):
        dirs[:] = sorted(
            d for d in dirs
            if d not in SKIP_DIRS
            and not os.path.isfile(os.path.join(current, d, "pyvenv.cfg"))
        )
        for name in sorted(files):
            if name.lower().endswith(exts):
                yield Path(current) / name


def iter_markdown(root: Path):
    """保留舊介面相容性，預設只走訪 Markdown 檔。"""
    return iter_files(root, extensions=(".md", ".markdown"))


def read_text(path: Path) -> str:
    """先試 UTF-8，再試 Big5 (cp950)，最後以替代字元讀取。"""
    for encoding in ("utf-8-sig", "cp950"):
        try:
            return path.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
    return path.read_text(encoding="utf-8", errors="replace")


def iter_lines(text: str, title_only: bool, is_markdown: bool = True):
    """回傳 (行號, 內容)。title_only 時只回傳 Markdown 標題，並略過程式碼區塊。"""
    fence = ""
    for number, line in enumerate(text.splitlines(), start=1):
        if not title_only:
            yield number, line
            continue
        if not is_markdown:
            continue
        match = FENCE.match(line)
        if fence:
            if match and match[1].startswith(fence) and not match[2].strip():
                fence = ""
        elif match:
            fence = match[1]
        elif HEADING.match(line):
            yield number, line


def search_file(path: Path, keywords: list[str], match_any: bool,
                title_only: bool):
    """回傳符合條件的 (行號, 該行內容)，不分大小寫。"""
    is_md = path.suffix.lower() in {".md", ".markdown"}
    targets = [keyword.casefold() for keyword in keywords]
    combine = any if match_any else all
    for number, line in iter_lines(read_text(path), title_only, is_markdown=is_md):
        folded = line.casefold()
        if combine(target in folded for target in targets):
            yield number, line.strip()


def shorten(line: str, keywords: list[str], width: int = 80) -> str:
    """太長的行只顯示關鍵字附近的內容。"""
    if len(line) <= width:
        return line

    lowered = line.lower()
    found = [lowered.find(keyword.lower()) for keyword in keywords]
    position = min((p for p in found if p >= 0), default=0)
    start = max(position - width // 2, 0)
    end = start + width
    prefix = "..." if start > 0 else ""
    suffix = "..." if end < len(line) else ""
    return prefix + line[start:end] + suffix


def list_files(root: Path, extensions: tuple[str, ...] | None = None) -> None:
    exts = normalize_extensions(extensions)
    file_count = 0
    line_count = 0
    for path in iter_files(root, exts):
        try:
            lines = len(read_text(path).splitlines())
        except OSError as error:
            print(f"[無法讀取] {path}：{error}")
            continue
        file_count += 1
        line_count += lines
        print(f"{lines:>6} 行  {path.relative_to(root)}")

    print(f"\n共 {file_count} 個檔案（{', '.join(exts)}），{line_count} 行")


def search(root: Path, keywords: list[str], limit: int,
           match_any: bool, title_only: bool,
           extensions: tuple[str, ...] | None = None) -> None:
    exts = normalize_extensions(extensions)
    file_count = 0
    hit_count = 0
    for path in iter_files(root, exts):
        try:
            hits = list(search_file(path, keywords, match_any, title_only))
        except OSError as error:
            print(f"[無法讀取] {path}：{error}")
            continue
        if not hits:
            continue
        file_count += 1
        hit_count += len(hits)
        print(f"\n{path.relative_to(root)}（{len(hits)} 行符合）")
        for number, line in hits[:limit]:
            print(f"  {number:>5}: {shorten(line, keywords)}")
        if len(hits) > limit:
            print(f"         ... 另有 {len(hits) - limit} 行未顯示")

    joiner = " 或 " if match_any else " + "
    print(f"\n「{joiner.join(keywords)}」：{file_count} 個檔案，{hit_count} 行符合")


def main() -> None:
    parser = argparse.ArgumentParser(description="本機檔案檢索工具（支援 MD / CSV / PY 等）")
    parser.add_argument("root", nargs="?", default=".",
                        help="搜尋資料夾（預設：目前資料夾）")
    parser.add_argument("-s", "--search", nargs="+", metavar="關鍵字",
                        help="一個或多個關鍵字（預設需在同一行全部出現）")
    parser.add_argument("-e", "--ext", nargs="+", metavar="副檔名",
                        help="指定搜尋的副檔名（預設：.md .markdown .csv .py）")
    parser.add_argument("--any", action="store_true",
                        help="任一關鍵字符合即可")
    parser.add_argument("--title", action="store_true",
                        help="只搜尋 Markdown # 開頭的標題")
    parser.add_argument("--limit", type=int, default=5,
                        help="每個檔案最多顯示幾行（預設 5）")
    args = parser.parse_args()

    root = Path(args.root).expanduser()
    if not root.is_dir():
        parser.error(f"找不到資料夾：{root}")
    if args.limit < 1:
        parser.error("--limit 必須大於 0")

    exts = normalize_extensions(args.ext)

    if args.search is None:
        if args.any or args.title:
            parser.error("--any 和 --title 必須搭配 -s 使用")
        list_files(root, exts)
    elif not all(keyword.strip() for keyword in args.search):
        parser.error("關鍵字不可為空白")
    else:
        search(root, args.search, args.limit, args.any, args.title, exts)


if __name__ == "__main__":
    main()
