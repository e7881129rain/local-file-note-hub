import argparse
import csv
import filecmp
from datetime import datetime
import json
from pathlib import Path
import re
import shutil


ILLEGAL_CHARS_RE = re.compile(r'[\\/:*?"<>|]+')
MULTI_SPACE_RE = re.compile(r"\s+")
MULTI_UNDERSCORE_RE = re.compile(r"_+")
DATE_PREFIX_RE = re.compile(r"^\d{4}-\d{2}-\d{2}_")
SKIP_NAMES = {"desktop.ini", "thumbs.db"}
PROGRAM_DIR = Path(__file__).resolve().parent


def load_config(config_path: Path) -> dict:
    with config_path.open("r", encoding="utf-8") as f:
        return json.load(f)


def get_file_date_prefix(file_path: Path, date_source: str = "mtime") -> str:
    stat = file_path.stat()
    ts = stat.st_ctime if date_source == "ctime" else stat.st_mtime
    return datetime.fromtimestamp(ts).strftime("%Y-%m-%d_")


def sanitize_stem(stem: str) -> str:
    cleaned = ILLEGAL_CHARS_RE.sub("_", stem)
    cleaned = MULTI_SPACE_RE.sub("_", cleaned)
    cleaned = MULTI_UNDERSCORE_RE.sub("_", cleaned).strip(" ._")
    return cleaned or "untitled"


def build_target_filename(file_path: Path, date_source: str = "mtime") -> str:
    ext = file_path.suffix.lower()
    raw_stem = file_path.stem
    prefix = "" if DATE_PREFIX_RE.match(raw_stem) else get_file_date_prefix(file_path, date_source)
    clean_stem = sanitize_stem(raw_stem)
    if clean_stem.startswith(prefix):
        prefix = ""
    return f"{prefix}{clean_stem}{ext}"


def match_rule(file_path: Path, rules: list[dict]) -> dict | None:
    name_lower = file_path.name.lower()
    ext_lower = file_path.suffix.lower()

    for rule in rules:
        extensions = [e.lower() for e in rule.get("extensions", [])]
        keywords = [k.lower() for k in rule.get("keywords", [])]

        ext_ok = not extensions or ext_lower in extensions
        kw_ok = not keywords or any(kw in name_lower for kw in keywords)

        if extensions and keywords:
            if ext_ok and kw_ok:
                return rule
        elif extensions and ext_ok:
            return rule
        elif keywords and kw_ok:
            return rule
    return None


def resolve_non_conflicting_path(dest_dir: Path, filename: str) -> Path:
    candidate = dest_dir / filename
    if not candidate.exists():
        return candidate

    stem = candidate.stem
    ext = candidate.suffix
    counter = 1
    while True:
        next_candidate = dest_dir / f"{stem}_{counter}{ext}"
        if not next_candidate.exists():
            return next_candidate
        counter += 1


def append_log(log_path: Path, row: dict) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    file_exists = log_path.exists()
    fieldnames = ["timestamp", "status", "rule", "source", "destination"]
    with log_path.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if not file_exists:
            writer.writeheader()
        writer.writerow(row)


def archive_folder(
    source_dir: Path,
    config: dict,
    dry_run: bool = True,
    mode: str = "copy",
    target_base_override: Path | None = None,
    selected_files: set[str] | None = None,
) -> list[dict]:
    """執行歸檔預覽或複製/搬移，回傳每筆處理紀錄供 CLI 與 Streamlit 共用。"""
    if mode not in {"copy", "move"}:
        raise ValueError(f"不支援的操作模式：{mode}（僅支援 copy 或 move）")

    raw_target = target_base_override if target_base_override else Path(config["target_base"])
    target_base = raw_target.expanduser()
    fallback_dir = config.get("fallback_dir", "Misc")
    date_source = config.get("date_source", "mtime")
    rules = config.get("rules", [])
    exclude_exts = {e.lower() for e in config.get("exclude_extensions", [".lnk", ".url", ".tmp", ".crdownload"])}
    log_file = config.get("log_file")
    log_path = Path(log_file).expanduser() if log_file else None

    if not source_dir.exists() or not source_dir.is_dir():
        raise FileNotFoundError(f"來源資料夾不存在或非資料夾：{source_dir}")
    if source_dir.resolve() == PROGRAM_DIR:
        raise ValueError("不能整理程式所在的資料夾，否則程式檔會被處理")
    log_resolved = log_path.resolve() if log_path else None

    results: list[dict] = []
    action_tag = "COPY" if mode == "copy" else "MOVE"
    status_text = "copied" if mode == "copy" else "moved"

    for item in sorted(source_dir.iterdir()):
        if not item.is_file() or item.name.startswith("."):
            continue
        if item.suffix.lower() in exclude_exts:
            continue
        if item.name.lower() in SKIP_NAMES or item.name.startswith("~$"):
            continue
        if log_resolved and item.resolve() == log_resolved:
            continue
        if selected_files is not None and item.name not in selected_files:
            continue

        matched = match_rule(item, rules)
        rule_name = matched["name"] if matched else "FALLBACK"
        sub_dir = matched["dest_dir"] if matched else fallback_dir

        dest_folder = target_base / sub_dir
        new_filename = build_target_filename(item, date_source=date_source)
        existing = dest_folder / new_filename
        # 複製模式：目的地已有內容完全相同的檔案就略過，避免重複副本
        duplicate = (mode == "copy" and existing.is_file()
                     and filecmp.cmp(existing, item, shallow=False))
        dest_path = existing if duplicate else resolve_non_conflicting_path(dest_folder, new_filename)

        tag = "SKIP" if duplicate else action_tag
        mode_label = f"[DRY-RUN:{tag}]" if dry_run else f"[{tag}]"
        
        print(f"{mode_label} ({rule_name}) {item.name} -> {dest_path}")

        record = {
            "選取": True,
            "狀態": "已存在略過" if duplicate else (
                "預覽" if dry_run else ("已複製" if mode == "copy" else "已搬移")),
            "規則": rule_name,
            "來源檔案": item.name,
            "目標路徑": str(dest_path),
        }
        results.append(record)

        if not dry_run and not duplicate:
            try:
                dest_folder.mkdir(parents=True, exist_ok=True)
                if mode == "copy":
                    shutil.copy2(str(item), str(dest_path))
                else:
                    shutil.move(str(item), str(dest_path))
            except OSError as error:
                print(f"[ERROR] {item.name} -> {dest_path}: {error}")
                record["狀態"] = f"失敗：{error}"
                continue

            if log_path:
                try:
                    append_log(
                        log_path,
                        {
                            "timestamp": datetime.now().isoformat(timespec="seconds"),
                            "status": status_text,
                            "rule": rule_name,
                            "source": str(item),
                            "destination": str(dest_path),
                        },
                    )
                except OSError as error:
                    print(f"[WARN] 紀錄寫入失敗 {item.name}: {error}")

    return results


def parse_args() -> argparse.Namespace:
    default_config = Path(__file__).with_name("rules.json")
    parser = argparse.ArgumentParser(description="本機檔案分類與命名歸檔工具")
    parser.add_argument("source_dir", type=Path, help="要整理的來源資料夾路徑")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="指定儲存根目錄（未指定時使用 rules.json 的 target_base）",
    )
    parser.add_argument(
        "-m",
        "--mode",
        choices=["copy", "move"],
        default="copy",
        help="操作模式：copy（複製，預設）或 move（搬移）",
    )
    parser.add_argument(
        "-c",
        "--config",
        type=Path,
        default=default_config,
        help="規則設定檔路徑（預設：同目錄下的 rules.json）",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="實際執行複製或搬移；未加此旗標時預設為 dry-run 預覽",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    config = load_config(args.config)
    dry_run = not args.apply
    archive_folder(
        args.source_dir.expanduser(),
        config,
        dry_run=dry_run,
        mode=args.mode,
        target_base_override=args.output,
    )


if __name__ == "__main__":
    main()
