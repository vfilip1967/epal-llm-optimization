import sys, httpx, psycopg
q = " ".join(sys.argv[1:])
v = httpx.post("http://127.0.0.1:8081/v1/embeddings", json={"input":[q],"model":"bge-m3"}, timeout=60).json()["data"][0]["embedding"]
with psycopg.connect("dbname=rag") as db:
    for t,u,s in db.execute("""SELECT d.title, d.url, 1-(c.embedding <=> %s::vector) s FROM chunks c
        JOIN documents d ON d.id=c.doc_id ORDER BY c.embedding <=> %s::vector LIMIT 4""", ("["+",".join(map(str,v))+"]",)*2):
        print(f"  {s:.2f}  {t[:70]}")
