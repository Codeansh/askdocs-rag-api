import os
from pathlib import Path

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent   # app/ -> project root
DOCS_ROOT = PROJECT_ROOT / "data" / "fastapi-src" / "docs" / "en" / "docs"

"""Return (relative_path, text) for every .md file in the 4 chosen folders."""
def load_docs(root: str, folders: list[str]) -> list[tuple[str, str]]:
    base_path = Path(root)
    docs = []
    for folder in folders:
        folder_path = base_path / folder
        if not folder_path.exists():
            raise ValueError(f"Folder {folder_path} does not exist.")
        for md_file in sorted(folder_path.rglob("*.md")):
            text = md_file.read_text(encoding="utf-8")
            docs.append((md_file.relative_to(base_path).as_posix(), text))
    return docs



def clean_markdown(text: str) -> str:
    """Apply the cleanup rules above."""

docs = load_docs(DOCS_ROOT, ["tutorial", "advanced", "deployment", "how-to"])
paths = [p for p, _ in docs]
print(len(docs), len(set(paths)))   # both should be 108
print(paths[:3])