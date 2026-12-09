import ast
from pathlib import Path

SKIP_DIRS = {"舊檔案", "venv", ".venv", "__pycache__", "node_modules"}


def skipped(path: Path) -> bool:
    if SKIP_DIRS & set(path.parts) or path.name == "make_index.py":
        return True
    return any((parent / "pyvenv.cfg").exists() for parent in path.parents)


for path in sorted(Path(".").rglob("*.py")):
    if skipped(path):
        continue
    try:
        tree = ast.parse(path.read_text(encoding="utf-8-sig"))
    except (SyntaxError, UnicodeDecodeError) as error:
        print(f"\n## {path}\n  [無法解析] {error}")
        continue
    print(f"\n## {path}")
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            doc = (ast.get_docstring(node) or "（無說明）").splitlines()[0]
            print(f"{node.lineno:>4}  {node.name}({ast.unparse(node.args)})")
            print(f"        {doc}")