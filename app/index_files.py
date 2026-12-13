"""Index PDF/DOCX files from the WordPress media library. Skips files that look like personal data."""
import sys, re, io, json, html, httpx, psycopg, pypdf, docx
LAN_IP = "192.0.2.11"; EMBED = "http://127.0.0.1:8081/v1/embeddings"
EXCL = [l.strip().lower() for l in open("/srv/llm/eval/index-exclusions.txt", encoding="utf-8") if l.strip() and not l.startswith("#")]
PII = re.compile(r"ΑΜΚΑ|Α\.Μ\.Κ\.Α|ΑΦΜ|Α\.Φ\.Μ|\b\d{11}\b|\b[Α-ΩA-Z]{1,2}\s?\d{6}\b", re.I)
NAMELIST = re.compile(r"(ΚΑΤΑΛΟΓΟΣ|ΑΠΟΤΕΛΕΣΜΑΤΑ|ΒΑΘΜΟΛΟΓΙ|ΟΝΟΜΑΤΕΠΩΝΥΜΟ).{0,40}ΜΑΘΗΤ", re.I)
web = httpx.Client(verify=False, timeout=90, headers={"Host": "school.example.org"}, follow_redirects=True)
emb = httpx.Client(timeout=180)
LIMIT = int(sys.argv[1]) if len(sys.argv) > 1 else None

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
def embed(t):
    r = emb.post(EMBED, json={"input": t, "model": "bge-m3"}); r.raise_for_status()
    return [d["embedding"] for d in r.json()["data"]]
def extract(data, mime):
    if mime == "application/pdf":
        rd = pypdf.PdfReader(io.BytesIO(data)); return "\n".join((p.extract_text() or "") for p in rd.pages)
    d = docx.Document(io.BytesIO(data)); parts = [p.text for p in d.paragraphs]
    for t in d.tables:
        for row in t.rows: parts.append(" | ".join(c.text.strip() for c in row.cells))
    return "\n".join(parts)

docs = json.load(open("/srv/llm/rag/media_docs.json"))
docs = [m for m in docs if m["mime_type"] in ("application/pdf", "application/vnd.openxmlformats-officedocument.wordprocessingml.document")]
db = psycopg.connect("dbname=rag"); stats = dict(ok=0, chunks=0, noext=0, pii=0, err=0, excl=0, old=0)
report = open("/srv/llm/index-files-report.txt", "w", encoding="utf-8")
for n, m in enumerate(docs, 1):
    url = m["source_url"]; title = html.unescape(m["title"]["rendered"]).strip() or url.rsplit("/", 1)[-1]
    if any(x in (title + url).lower() for x in EXCL): stats["excl"] += 1; continue
    if db.execute("select 1 from documents where url=%s", (url,)).fetchone(): continue
    try:
        path = url.split("school.example.org", 1)[1]
        r = web.get(f"https://{LAN_IP}{path}"); r.raise_for_status()
        if len(r.content) > 40_000_000: report.write(f"TOOBIG\t{url}\n"); stats["err"] += 1; continue
        text = re.sub(r"[ \t ]+", " ", extract(r.content, m["mime_type"])); text = re.sub(r"\n\s*\n+", "\n", text).strip()
    except Exception as e:
        report.write(f"ERROR\t{url}\t{str(e)[:80]}\n"); stats["err"] += 1; continue
    if len(text) < 80: report.write(f"NOTEXT(scan?)\t{url}\n"); stats["noext"] += 1; continue
    if len(PII.findall(text)) >= 3 or NAMELIST.search(title + text[:600]):
        report.write(f"PII-SKIPPED\t{url}\n"); stats["pii"] += 1; continue
    if re.search(r"σίσυφ|σισυφ|sisyph", text, re.I): report.write(f"SISYPHOS-SKIPPED\t{url}\n"); stats["excl"] += 1; continue
    head = f"{title}\n(Αρχείο, ημερομηνία: {m['date_gmt'][:10]})\n"
    parts = [head + c for c in chunks(text)][:300]
    with db.cursor() as cur:
        cur.execute("""INSERT INTO documents(source,url,title,kind,published,modified,categories,content)
            VALUES('file',%s,%s,%s,%s,%s,%s,%s) RETURNING id""",
            (url, title, "pdf" if "pdf" in m["mime_type"] else "docx", m["date_gmt"], m["date_gmt"], [], text))
        doc_id = cur.fetchone()[0]
        for i in range(0, len(parts), 16):
            for j, v in enumerate(embed(parts[i:i+16])):
                cur.execute("INSERT INTO chunks(doc_id,ord,text,embedding) VALUES(%s,%s,%s,%s::vector)",
                            (doc_id, i + j, parts[i + j], "[" + ",".join(map(str, v)) + "]"))
    db.commit(); stats["ok"] += 1; stats["chunks"] += len(parts)
    if n % 25 == 0: print(n, "/", len(docs), stats, flush=True)
    if LIMIT and stats["ok"] >= LIMIT: break
print("DONE", stats, flush=True); report.close()
