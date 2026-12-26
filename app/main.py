import requests
from fastapi import FastAPI
from pydantic import BaseModel
from search import search
import os

THRESHOLD = 0.35
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
LLM_MODEL = os.getenv("LLM_MODEL", "llama3.2")

app = FastAPI()

class Question(BaseModel):
    question: str

def build_prompt(question: str, context: str) -> str:
    instructions = (
        "You answer questions about technical documentation.\n"
        "1. Use ONLY the context below. Do not use outside knowledge.\n"
        "2. Answer from the context even if it is partial. Only if the context is unrelated "
        "to the question, reply exactly: Not found in the documents.\n"
        "3. Answer in at most 5 sentences. Add a short code example only if the context has one.\n"
        "4. When the context contains a code example, copy it exactly. Do not rewrite or shorten it.\n"
    )
    return f"{instructions}\n\nContext:\n{context}\n\nQuestion: {question}\nAnswer:"

def call_llm(prompt: str) -> str:
    try:
        r = requests.post(
            f"{OLLAMA_URL}/api/generate",
            json={"model": LLM_MODEL, "prompt": prompt, "stream": False,
                "options": {"temperature": 0, "num_ctx": 8192}
            },
            
            timeout=300,
        )
        r.raise_for_status()
    except requests.RequestException as e:
        raise HTTPException(status_code=503, detail=f"LLM unavailable: {e}")
    return r.json()["response"]

@app.post("/ask")
def ask(q: Question):
    rows = search(q.question)   # (source, content, distance)
    if not rows or 1 - rows[0][2] < THRESHOLD:
        return {"answer": "Not found in the documents.", "sources": []}
    context = "\n\n---\n\n".join(content for _, content, _ in rows)
    # print("prompt characters:", len(build_prompt(q.question, context)))
    # print(context)
    answer = call_llm(build_prompt(q.question, context))
    return {"answer": answer, "sources": sorted({s for s, _, _ in rows})}