"""Index the public WordPress site (pages + posts) into pgvector. Public material only."""
import sys, re, html, httpx, psycopg
from bs4 import BeautifulSoup

SITE = "https://school.example.org"
# From inside the school LAN the public IP does not hairpin: reach the web server via its LAN address.
LAN_IP = "192.0.2.11"
EMBED = "http://127.0.0.1:8081/v1/embeddings"
EXCL = [l.strip().lower() for l in open("/srv/llm/eval/index-exclusions.txt", encoding="utf-8")
        if l.strip() and not l.startswith("#")]
LIMIT = int(sys.argv[1]) if len(sys.argv) > 1 else None   # test run: max docs per kind

transport = httpx.HTTPTransport(local_address=None)
wp = httpx.Client(verify=False, timeout=60, headers={"Host": "school.example.org"})  # TLS to LAN IP, cert is for the domain
emb = httpx.Client(timeout=120)

def wp_get(path, **params):
    return wp.get(f"https://{LAN_IP}{path}", params=params)

def clean(raw):
    s = BeautifulSoup(raw, "lxml")
    for t in s(["script", "style", "noscript", "iframe"]): t.decompose()
    text = s.get_text("\n")
    text = html.unescape(text)
    text = re.sub(r"[ \t ]+", " ", text)
    return re.sub(r"\n\s*\n+", "\n\n", text).strip()

def chunks(text, size=900, overlap=150):
    paras, out, cur = [p.strip() for p in text.split("\n") if p.strip()], [], ""
    for p in paras:
        if len(cur) + len(p) + 1 <= size: cur = (cur + "\n" + p).strip()
        else:
            if cur: out.append(cur)
            while len(p) > size: out.append(p[:size]); p = p[size - overlap:]
            cur = p
    if cur: out.append(cur)
    return out

def embed(texts):
    r = emb.post(EMBED, json={"input": texts, "model": "bge-m3"}); r.raise_for_status()
    return [d["embedding"] for d in r.json()["data"]]

cats = {c["id"]: html.unescape(c["name"]) for c in wp_get("/wp-json/wp/v2/categories", per_page=100, _fields="id,name").json()}
db = psycopg.connect("dbname=rag", autocommit=False)
n_docs = n_chunks = skipped = 0

for kind in ("pages", "posts"):
    page = 1
    while True:
        r = wp_get(f"/wp-json/wp/v2/{kind}", per_page=50, page=page, status="publish",
                   _fields="link,title,date_gmt,modified_gmt,categories,content")
        if r.status_code != 200: break
        items = r.json()
        for it in items:
            title = html.unescape(it["title"]["rendered"]).strip()
            if any(x in title.lower() for x in EXCL): skipped += 1; continue
            body = clean(it["content"]["rendered"])
            if len(body) < 40: skipped += 1; continue
            names = [cats.get(c, "") for c in it.get("categories", [])]
            head = f"{title}\n(Ημερομηνία: {it['date_gmt'][:10]})\n"
            with db.cursor() as cur:
                cur.execute("""INSERT INTO documents(source,url,title,kind,published,modified,categories,content)
                  VALUES('wp',%s,%s,%s,%s,%s,%s,%s) ON CONFLICT(url) DO UPDATE SET title=EXCLUDED.title,
                  modified=EXCLUDED.modified, content=EXCLUDED.content, categories=EXCLUDED.categories RETURNING id""",
                  (it["link"], title, kind[:-1], it["date_gmt"], it["modified_gmt"], names, body))
                doc_id = cur.fetchone()[0]
                cur.execute("DELETE FROM chunks WHERE doc_id=%s", (doc_id,))
                parts = [head + c for c in chunks(body)]
                for i in range(0, len(parts), 16):
                    for j, v in enumerate(embed(parts[i:i+16])):
                        cur.execute("INSERT INTO chunks(doc_id,ord,text,embedding) VALUES(%s,%s,%s,%s::vector)",
                                    (doc_id, i + j, parts[i + j], "[" + ",".join(map(str, v)) + "]"))
                n_chunks += len(parts)
            db.commit(); n_docs += 1
            if LIMIT and n_docs % LIMIT == 0: break
        print(f"{kind} page {page}: docs={n_docs} chunks={n_chunks} skipped={skipped}", flush=True)
        if LIMIT and n_docs >= LIMIT: break
        if len(items) < 50: break
        page += 1
print("DONE", n_docs, n_chunks, skipped)
