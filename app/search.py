import os
import sys
import psycopg
from dotenv import load_dotenv
from pgvector.psycopg import register_vector
from sentence_transformers import SentenceTransformer
from ingest import PROJECT_ROOT

load_dotenv(PROJECT_ROOT / ".env")
model = SentenceTransformer("all-MiniLM-L6-v2")
def search(question: str, k: int = 4):
    vec = model.encode(question)
    with psycopg.connect(
        host="localhost", port=5432,
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        dbname=os.environ["POSTGRES_DB"],
    ) as conn:
        register_vector(conn)

        # 1. same search as before, but we also ask for chunk_index
        #    so we know WHERE in the file each hit sits
        sql = """SELECT source, chunk_index, embedding <=> %s AS distance
                 FROM chunks
                 ORDER BY embedding <=> %s
                 LIMIT %s"""
        hits = conn.execute(sql, (vec, vec, k)).fetchall()

        results = []
        seen = set()                      # (source, index) pairs already added

        for source, idx, distance in hits:
            # 2. take the hit itself AND the chunk right after it
            for i in (idx, idx + 1):
                if (source, i) in seen:   # 3. two hits can be neighbours
                    continue
                seen.add((source, i))
                row = conn.execute(
                    "SELECT content FROM chunks WHERE source=%s AND chunk_index=%s",
                    (source, i),
                ).fetchone()
                if row:                   # None at the end of a file
                    results.append((source, row[0], distance))

        return results

 
if __name__ == "__main__":
    for source, content, distance in search(sys.argv[1]):
        print(round(1 - distance, 3), source)
        print(content[:200], "\n")