import re
from pathlib import Path
import os
import psycopg
from dotenv import load_dotenv
from pgvector.psycopg import register_vector
from sentence_transformers import SentenceTransformer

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
      # 7. replace {* path *} markers with the real code file
    def include_code(match):
        path = DOCS_ROOT.parent / match.group(1)
        if not path.exists():
            return ""
        code = path.read_text(encoding="utf-8").strip()
        return f"```python\n{code}\n```"

    text = re.sub(r"\{\*\s*(\S+)[^}]*\*\}", include_code, text)
    return text.strip()

def chunk_text(text: str, size: int = 800, overlap: int = 100) -> list[str]:
    chunks = []
    current = ""
    for para in text.split("\n\n"):
        if current and len(current) + len(para) > size:
            # blank 1: save current into chunks
            chunks.append(current)
            # blank 2: set current to its last `overlap` characters
            current = current[-overlap:]
        current = current + "\n\n" + para if current else para
    if current:
        chunks.append(current)
    return chunks

def store(docs):
    load_dotenv(PROJECT_ROOT / ".env")
    model = SentenceTransformer("all-MiniLM-L6-v2")
    total = too_long = 0
    with psycopg.connect(
        host="localhost", port=5432,
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        dbname=os.environ["POSTGRES_DB"],
    ) as conn:  # commits if no error
        register_vector(conn)  # lets psycopg send vectors
        for source, text in docs:
            chunks = chunk_text(clean_markdown(text))
            # remove old rows so re-running is safe
            conn.execute("DELETE FROM chunks WHERE source = %s", (source,))
            if not chunks:
                continue
            vectors = model.encode(chunks)
            for i, (chunk, vec) in enumerate(zip(chunks, vectors)):
                conn.execute(
                    "INSERT INTO chunks (source, chunk_index, content, embedding) "
                    "VALUES (%s, %s, %s, %s)",
                    (source, i, chunk, vec),
                )
                if len(model.tokenizer.encode(chunk)) > model.max_seq_length:
                    too_long += 1
            total += len(chunks)
    print("stored:", total, "too long:", too_long)

if __name__ == "__main__":
    # docs = load_docs(DOCS_ROOT, ["tutorial", "advanced", "deployment", "how-to"])
    # paths = [p for p, _ in docs]
    # print(len(docs), len(set(paths)))
    # path, text = next(d for d in docs if d[0].endswith("security/first-steps.md"))
    # cleaned = clean_markdown(text)
    # # print(len(text), "->", len(cleaned))
    # # print(cleaned[:1500])

    # chunks = chunk_text(cleaned)
    # print(len(chunks), [len(c) for c in chunks])
    # print(chunks[0])
    # print("-----")
    # print(chunks[1])
    # print("overlap ok:", chunks[0][-100:] == chunks[1][:100])
    docs = load_docs(DOCS_ROOT, ["tutorial", "advanced", "deployment", "how-to"])
    store(docs)