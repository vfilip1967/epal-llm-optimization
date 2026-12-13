"""Index the official Α΄ ΕΠΑΛ course 'Αρχές Ηλεκτρολογίας και Ηλεκτρονικής' (ΥΠΑΙΘΑ Ρ27Θ46ΝΚΠΔ-ΣΧ3, 04.08.2026). Only that grade's section. Re-run safely."""
import re, httpx, psycopg
SRC = "/srv/llm/official/YA-104811-2026-08-04-Ilektrologias-A-B-G-EPAL.txt"
URL = "official:ya-104811-2026-a-epal-arxes-ilektrologias"
TITLE = "Ύλη και οδηγίες διδασκαλίας: Αρχές Ηλεκτρολογίας και Ηλεκτρονικής, Α΄ ΕΠΑΛ 2026-2027"
HDR = "Έγγραφο ΥΠΑΙΘΑ Ρ27Θ46ΝΚΠΔ-ΣΧ3 της 04.08.2026 (Ύλη και Οδηγίες διδασκαλίας, μάθημα Επιλογής «Αρχές Ηλεκτρολογίας και Ηλεκτρονικής», Α΄ τάξη ΕΠΑ.Λ., 2026-2027)"
L = open(SRC, encoding="utf-8").read().split("\n")
a = next(i for i, l in enumerate(L) if l.strip().startswith("ΜΑΘΗΜΑ: ΑΡΧΕΣ ΗΛΕΚΤΡΟΛΟΓΙΑΣ ΚΑΙ ΗΛΕΚΤΡΟΝΙΚΗΣ"))
b = next(i for i, l in enumerate(L) if i > a and l.strip().startswith("ΜΑΘΗΜΑ: ΗΛΕΚΤΡΟΤΕΧΝΙΑ"))
body = [l.strip() for l in L[a:b] if l.strip() and not re.match(r"^(ΑΔΑ: |\d{1,3}$|ΤΟΜΕΑΣ ΗΛΕΚΤΡΟΛΟΓΙΑΣ, ΗΛΕΚΤΡΟΝΙΚΗΣ ΚΑΙ ΑΥΤΟΜΑΤΙΣΜΟΥ$|Β΄ ΤΑΞΗ ΗΜΕΡΗΣΙΟΥ ΚΑΙ ΕΣΠΕΡΙΝΟΥ ΕΠΑ\.Λ\.$|ΤΕΧΝΟΛΟΓΙΚΑ-ΕΠΑΓΓΕΛΜΑΤΙΚΑ ΜΑΘΗΜΑΤΑ$)", l.strip())]
chunks, cur = [], ""
for l in body:
    if len(cur) + len(l) > 1100 and cur: chunks.append(cur); cur = ""
    cur += (" " if cur else "") + l
if cur: chunks.append(cur)
OVERVIEW = ("Το μάθημα Επιλογής «Αρχές Ηλεκτρολογίας και Ηλεκτρονικής» διδάσκεται στην Α΄ τάξη του Ημερήσιου και του Εσπερινού ΕΠΑ.Λ. "
            "και έχει 2 ώρες θεωρίας την εβδομάδα (2Θ) τόσο στο Ημερήσιο όσο και στο Εσπερινό. Αποτελείται από δύο μέρη: 1ο μέρος Αρχές Ηλεκτρολογίας (βιβλίο «Στοιχεία Ηλεκτρολογίας», Δημόπουλος, Παγιάτης, Πάγκαλος) "
            "και 2ο μέρος Αρχές Ηλεκτρονικής (βιβλίο «Στοιχεία Ηλεκτρονικής», Βαρζάκας, Πάσχος, Τσελέκας). Πόσες ώρες διδάσκεται εβδομαδιαίως, ώρες διδασκαλίας, βιβλία του μαθήματος.")
chunks = [OVERVIEW] + chunks
chunks = [f"{HDR} - μέρος {i + 1}/{len(chunks)}: {c}" for i, c in enumerate(chunks)]
emb = httpx.Client(timeout=120); db = psycopg.connect("dbname=rag")
db.execute("delete from documents where url=%s", (URL,))
did = db.execute("""insert into documents(source,url,title,kind,published,modified,categories,content)
    values('official',%s,%s,'official','2026-08-04','2026-08-04','{}',%s) returning id""", (URL, TITLE, "\n\n".join(chunks))).fetchone()[0]
for i, c in enumerate(chunks):
    text = f"{TITLE}\n(Ημερομηνία: 2026-08-04)\n{c}"
    v = emb.post("http://127.0.0.1:8081/v1/embeddings", json={"input": [text], "model": "bge-m3"}).json()["data"][0]["embedding"]
    db.execute("insert into chunks(doc_id,ord,text,embedding) values(%s,%s,%s,%s::vector)", (did, i, text, "[" + ",".join(map(str, v)) + "]"))
db.commit(); print("doc", did, "chunks", len(chunks), "chars", sum(map(len, chunks)))
