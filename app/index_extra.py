"""OCR for scanned PDFs + .doc via antiword. Reuses the same rules as index_files.py."""
import sys, re, io, json, html, subprocess, tempfile, pathlib, httpx, psycopg
LAN_IP="192.0.2.11"; EMBED="http://127.0.0.1:8081/v1/embeddings"
EXCL=[l.strip().lower() for l in open("/srv/llm/eval/index-exclusions.txt",encoding="utf-8") if l.strip() and not l.startswith("#")]
PII=re.compile(r"ΑΜΚΑ|Α\.Μ\.Κ\.Α|ΑΦΜ|Α\.Φ\.Μ|\b\d{11}\b|\b[Α-ΩA-Z]{1,2}\s?\d{6}\b",re.I)
NAMELIST=re.compile(r"(ΚΑΤΑΛΟΓΟΣ|ΑΠΟΤΕΛΕΣΜΑΤΑ|ΒΑΘΜΟΛΟΓΙ|ΟΝΟΜΑΤΕΠΩΝΥΜΟ).{0,40}ΜΑΘΗΤ",re.I)
web=httpx.Client(verify=False,timeout=120,headers={"Host":"school.example.org"},follow_redirects=True); emb=httpx.Client(timeout=180)
MAXPAGES=25
def chunks(text,size=900,overlap=150):
    paras,out,cur=[p.strip() for p in text.split("\n") if p.strip()],[],""
    for p in paras:
        if len(cur)+len(p)+1<=size: cur=(cur+"\n"+p).strip()
        else:
            if cur: out.append(cur)
            while len(p)>size: out.append(p[:size]); p=p[size-overlap:]
            cur=p
    if cur: out.append(cur)
    return out
def embed(t):
    r=emb.post(EMBED,json={"input":t,"model":"bge-m3"}); r.raise_for_status(); return [d["embedding"] for d in r.json()["data"]]
def ocr_pdf(data):
    with tempfile.TemporaryDirectory() as d:
        f=pathlib.Path(d,"in.pdf"); f.write_bytes(data)
        subprocess.run(["pdftoppm","-r","200","-gray","-l",str(MAXPAGES),"-png",str(f),str(pathlib.Path(d,"p"))],check=True,timeout=300)
        out=[]
        for img in sorted(pathlib.Path(d).glob("p-*.png")):
            r=subprocess.run(["tesseract",str(img),"-","-l","ell+eng","--psm","3"],capture_output=True,text=True,timeout=180); out.append(r.stdout)
        return "\n".join(out)
def read_doc(data):
    with tempfile.NamedTemporaryFile(suffix=".doc") as f:
        f.write(data); f.flush()
        return subprocess.run(["antiword","-m","UTF-8.txt",f.name],capture_output=True,text=True,timeout=120).stdout

media={m["source_url"]:m for m in json.load(open("/srv/llm/rag/media_docs.json"))}
jobs=[]
for l in open("/srv/llm/index-files-report.txt",encoding="utf-8"):
    k,*r=l.rstrip("\n").split("\t")
    if (k=="NOTEXT(scan?)" or (k=="ERROR" and "cryptography" in l)) and r[0].lower().endswith(".pdf"): jobs.append(("ocr",r[0]))
jobs+=[("doc",u) for u,m in media.items() if m["mime_type"]=="application/msword"]
if len(sys.argv)>1: jobs=jobs[:int(sys.argv[1])]
db=psycopg.connect("dbname=rag"); st=dict(ok=0,chunks=0,empty=0,pii=0,err=0,excl=0); rep=open("/srv/llm/index-extra-report.txt","w",encoding="utf-8")
for n,(mode,url) in enumerate(jobs,1):
    m=media[url]; title=html.unescape(m["title"]["rendered"]).strip() or url.rsplit("/",1)[-1]
    if any(x in (title+url).lower() for x in EXCL) or db.execute("select 1 from documents where url=%s",(url,)).fetchone(): continue
    try:
        r=web.get(f"https://{LAN_IP}{url.split('school.example.org',1)[1]}"); r.raise_for_status()
        text=ocr_pdf(r.content) if mode=="ocr" else read_doc(r.content)
        text=re.sub(r"[ \t ]+"," ",text); text=re.sub(r"\n\s*\n+","\n",text).strip()
    except Exception as e:
        rep.write(f"ERROR\t{mode}\t{url}\t{str(e)[:80]}\n"); st["err"]+=1; continue
    if len(text)<80: rep.write(f"EMPTY\t{mode}\t{url}\n"); st["empty"]+=1; continue
    if len(PII.findall(text))>=3 or NAMELIST.search(title+text[:600]): rep.write(f"PII-SKIPPED\t{mode}\t{url}\n"); st["pii"]+=1; continue
    if re.search(r"σίσυφ|σισυφ|sisyph",text,re.I): rep.write(f"SISYPHOS-SKIPPED\t{mode}\t{url}\n"); st["excl"]+=1; continue
    parts=[f"{title}\n(Αρχείο, ημερομηνία: {m['date_gmt'][:10]})\n"+c for c in chunks(text)][:300]
    with db.cursor() as cur:
        cur.execute("""INSERT INTO documents(source,url,title,kind,published,modified,categories,content)
          VALUES('file',%s,%s,%s,%s,%s,%s,%s) RETURNING id""",(url,title,"ocr-pdf" if mode=="ocr" else "doc",m["date_gmt"],m["date_gmt"],[],text))
        did=cur.fetchone()[0]
        for i in range(0,len(parts),16):
            for j,v in enumerate(embed(parts[i:i+16])):
                cur.execute("INSERT INTO chunks(doc_id,ord,text,embedding) VALUES(%s,%s,%s,%s::vector)",(did,i+j,parts[i+j],"["+",".join(map(str,v))+"]"))
    db.commit(); st["ok"]+=1; st["chunks"]+=len(parts)
    if n%10==0: print(n,"/",len(jobs),st,flush=True)
print("DONE",st,flush=True); rep.close()
