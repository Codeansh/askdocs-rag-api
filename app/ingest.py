import re
from pathlib import Path

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent   # app/ -> project root
DOCS_ROOT = PROJECT_ROOT / "data" / "fastapi-src" / "docs" / "en" / "docs"

def load_docs(root: str, folders: list[str]) -> list[tuple[str, str]]: 
    """Return (relative_path, text) for every .md file in the 4 chosen folders."""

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
    # 1. heading anchors: { #run-it }
    text = re.sub(r"\s*\{\s*#[^}]*\}", "", text)
    # 2. delete {* ... *} lines
    text = re.sub(r"\{\*[^}]*\*\}", "", text)
    # 3. '/// tip | Title' -> 'tip: Title', then delete closing '///' lines
    text = re.sub(r"^/{3,}[ \t]*(\w+)[ \t]*\|?", r"\1:", text, flags=re.MULTILINE)
    text = re.sub(r"^/{3,}[ \t]*$", "", text, flags=re.MULTILINE)
    # 4. remove HTML tags (keep the text inside)
    text = re.sub(
        r"</?(?:div|span|img|font|b|u|dfn|abbr|code|td|tr|th|br|details|summary|a|small|table|form|tbody|thead|strong)\b[^>]*>",
        "", text,
    )
    # 5. [text](url) -> text
    text = re.sub(r"\[([^]]*)]\([^)]*\)", r"\1", text)
    # 6. 3+ newlines -> 2
    text = re.sub(r"\n{3,}", r"\n\n", text)
    return text.strip()

if __name__ == "__main__":
    docs = load_docs(DOCS_ROOT, ["tutorial", "advanced", "deployment", "how-to"])
    paths = [p for p, _ in docs]
    print(len(docs), len(set(paths)))
    path, text = next(d for d in docs if d[0].endswith("security/first-steps.md"))
    cleaned = clean_markdown(text)
    print(len(text), "->", len(cleaned))
    print(cleaned[:1500])

    from collections import Counter
    tags = Counter()
    for _, t in docs:
        tags.update(re.findall(r"</?([a-zA-Z][\w-]*)[^>\n]*>", clean_markdown(t)))
    print(tags.most_common(15))