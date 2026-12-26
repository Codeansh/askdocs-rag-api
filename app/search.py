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
        sql = '''SELECT source, content, embedding <=> %s AS distance
                FROM chunks
                ORDER BY  embedding <=> %s
                LIMIT %s''' 
        return conn.execute(sql, (vec, vec, k)).fetchall()

if __name__ == "__main__":
    for source, content, distance in search(sys.argv[1]):
        print(round(1 - distance, 3), source)
        print(content[:200], "\n")