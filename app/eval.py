import os
import psycopg
from dotenv import load_dotenv
from ingest import PROJECT_ROOT
from search import search

TESTS = [
    # tutorial/
    ("How do I run a task after returning a response?",     "tutorial/background-tasks.md"),
    ("How do I split my app into multiple files?",           "tutorial/bigger-applications.md"),
    ("How do I validate a field's minimum length?",          "tutorial/query-params-str-validations.md"),
    ("How do I allow requests from another domain?",         "tutorial/cors.md"),
    ("How do I write tests for my endpoints?",               "tutorial/testing.md"),
    ("How do I stream events to the browser?",               "tutorial/server-sent-events.md"),
    ("How do I close a database session after the request?", "tutorial/dependencies/dependencies-with-yield.md"),

    # tutorial/security/
    ("How do I protect an endpoint with a password?",        "tutorial/security/index.md"),
    ("How do I get the logged-in user in my endpoint?",      "tutorial/security/simple-oauth2.md"),
    ("How do I issue and verify JWT tokens?",                "tutorial/security/oauth2-jwt.md"),

    # advanced/
    ("How do I build a websocket endpoint?",                 "advanced/websockets.md"),
    ("How do I render HTML templates?",                      "advanced/templates.md"),
    ("How do I use basic auth with a username and password?","advanced/security/http-basic-auth.md"),

    # deployment/
    ("How do I containerize my app?",                        "deployment/docker.md"),

    # how-to/
    ("How do I turn off the docs page in production?",       "how-to/conditional-openapi.md"),
    ("Why do my input and output models show up separately?","how-to/separate-openapi-schemas.md"),

    # expected to be rejected by the threshold
    ("What is the best pasta recipe?",                       "NONE"),
    ("How do I center a div in CSS?",                        "NONE"),
]

def check_paths():
    load_dotenv(PROJECT_ROOT / ".env")
    with psycopg.connect(
        host="localhost", port=5432,
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        dbname=os.environ["POSTGRES_DB"],
    ) as conn:
        known = {r[0] for r in conn.execute("SELECT DISTINCT source FROM chunks")}
    bad = [e for _, e in TESTS if e != "NONE" and e not in known]
    if bad:
        print("These expected paths are not in the database:")
        for b in bad:
            print("  ", b)
        raise SystemExit(1)
    print(f"all {len(TESTS)} expected paths verified")

def run(k=4):
    hits = top1 = rejected = 0
    for question, expected in TESTS:
        results = search(question, k=k)
        sources = [s for s, _, _ in results]
        print(f"  k={k} got {len(results)} results, top sim {1-results[0][2]:.3f}" if results else "  no results")
        if expected in sources:
            hits += 1
        if sources and sources[0] == expected:
            top1 += 1
        print("MISS" if expected not in sources else "  ok",
                  question[:45], "->", sources[:2])
        if not results or (1 - results[0][2]) < 0.30:
            rejected += 1          # would wrongly return "not found"

    n = len(TESTS)
    print(f"\nk={k}  hit@k {hits}/{n} ({hits/n:.0%})  "
          f"top-1 {top1}/{n} ({top1/n:.0%})  false-not-found {rejected}")

if __name__ == "__main__":
    check_paths()
    for k in (2, 4, 6):
        run(k)