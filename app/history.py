"""History, 1st EPAL grade: ONLY the examinable sections of ΦΕΚ Β' 4607/24.07.2026. Book pages as images; free questions
are answered by the local model from the text of those sections only. No official answers exist.
  python history.py build"""
import os, re, sys, glob, json, subprocess, unicodedata, httpx, psycopg

ROOT = "/srv/llm/rag/static"; IMG = ROOT + "/lyseis"
PDF = "/srv/llm/books/istoria-a-epal/Istoria-Neoterou-Sygchronou-Kosmou-A-EPAL.pdf"
BOOK = "«Ιστορία του Νεότερου και Σύγχρονου Κόσμου» (σχολικό βιβλίο)"
OFFSET = 13                                   # PDF page = printed page + 13
# chapter | title | first printed page | last | heading in the text | NEXT heading in the book (the section ends there)
SECS = [l.split("|") for l in """1|Το κίνημα του Διαφωτισμού|9|10|Το κίνημα του Διαφωτισμού|
1|Η Γαλλική Επανάσταση (εισαγωγή)|11|11|Η Γαλλική Επανάσταση|Η έκρηξη της λαϊκής
1|Η σημασία της Γαλλικής Επανάστασης|14|15|Η σημασία της Γαλλικής|
2|Το κίνημα του Ανθρωπισμού και η Αναγέννηση|19|19|Το κίνημα του Ανθρωπισμού|Η αναγέννηση στην Τέχνη
2|Πολιτισμικές σχέσεις Ευρώπης και υπό ξένη κυριαρχία ελληνισμού|24|25|Πολιτισμικές σχέσεις|
3|Ο Αγώνας για την Ανεξαρτησία (εισαγωγή)|36|36|Ο Αγώνας για την Ανεξαρτησία|Ιστορικό Διάγραμμα
3|Ιστορικό διάγραμμα της Επανάστασης|36|38|Ιστορικό Διάγραμμα|Δυνάμεις Εμπολέμων
3|Η διακυβέρνηση του κράτους από τον Καποδίστρια|47|48|Η διακυβέρνηση του κράτους από|
5|Οι Βαλκανικές σχέσεις στις αρχές του 20ου αιώνα (εισαγωγή)|85|85|Οι Βαλκανικές σχέσεις στις αρχές|Βαλκανική αντιπαλότητα
5|Βαλκανική αντιπαλότητα|85|86|Βαλκανική αντιπαλότητα|Πολιτικά κινήματα και βαλκανικές
5|Πολιτικά κινήματα και βαλκανικές σχέσεις|86|87|Πολιτικά κινήματα και βαλκανικές|Οι Βαλκανικοί πόλεμοι
5|Οι Βαλκανικοί πόλεμοι|87|91|Οι Βαλκανικοί πόλεμοι|
5|Ο Πρώτος Παγκόσμιος Πόλεμος (εισαγωγή)|92|93|Ο Πρώτος Παγκόσμιος|Τα αίτια του πολέμου
5|Εθνικός Διχασμός στην Ελλάδα|94|96|Εθνικός Διχασμός|Προς το τέλος
5|Ο Μικρασιατικός πόλεμος (εισαγωγή)|103|104|Ο Μικρασιατικός πόλεμος|Πρώτη φάση
5|Η Συνθήκη της Λωζάννης|108|108|Η συνθήκη της Λωζάννης|Ένας απολογισμός
5|Μικρασιατικός πόλεμος: ένας απολογισμός|108|109|Ένας απολογισμός|
5|Οικονομική κρίση (Μεσοπόλεμος)|110|111|Οικονομική κρίση|Πολιτική κρίση
5|Πολιτική κρίση – ανάπτυξη των φασιστικών καθεστώτων|111|113|Πολιτική κρίση|Η Ελλάδα στο Μεσοπόλεμο
5|Ο Β΄ Παγκόσμιος Πόλεμος (εισαγωγή)|119|119|Παγκόσμιος Πόλεμος|Με βήμα ταχύ
5|Β΄ Παγκόσμιος Πόλεμος: ένας απολογισμός|122|124|Ένας απολογισμός|Η Ελλάδα στον πόλεμο
5|Η Ελλάδα στον πόλεμο|124|131|Η Ελλάδα στον πόλεμο|
5|Η Μεταπολεμική εποχή (εισαγωγή)|132|132|Η Μεταπολεμική εποχή|Η εικόνα του μεταπολεμικού
5|Η Μεταπολεμική Ελλάδα|141|146|Η Μεταπολεμική Ελλάδα|""".split("\n")]

_LOOK = str.maketrans("abehikmnoptxyz", "αβεηικμνορτχυζ")
def squash(t):
    """letters and digits only, no accents; plus the position of each in the original"""
    out, pos = [], []
    for i, ch in enumerate(t):
        for d in unicodedata.normalize("NFD", ch.lower().translate(_LOOK)):
            if d.isalnum(): out.append("σ" if d == "ς" else d); pos.append(i)
    return "".join(out), pos

def page_text(p):
    t = subprocess.run(["pdftotext", "-f", str(p + OFFSET), "-l", str(p + OFFSET), PDF, "-"], capture_output=True, text=True, check=True).stdout
    t = "\n".join(l for l in t.split("\n") if not re.search(r"\.indb|\.indd|^\s*\d{1,3}\s*$|\d{1,2}/\d{1,2}/\d{4}|^\s*\d{1,2}:\d\d:\d\d", l))
    return unicodedata.normalize("NFC", t)

def cut(a, b, head, nxt):
    """text of one section, from its heading to the next heading; also the pages it really covers"""
    text, starts = "", []
    for p in range(a, b + 1): starts.append((len(text), p)); text += page_text(p) + "\n"
    s, pos = squash(text)
    def heading(title, after=0):
        key = squash(title)[0]; k = s.find(key, after)
        while k >= 0:
            before = text[text.rfind("\n", 0, pos[k]) + 1:pos[k]]
            if re.fullmatch(r"[\W\d_]*(?:[Α-ΩAB]{1,2}[΄´’'.]+\W*)?(?:Ο\s+[ΒB]\W+)?", before): return k
            k = s.find(key, k + 1)
        return -1
    i = heading(head); warn = []
    if i < 0: warn.append("δεν βρέθηκε η επικεφαλίδα"); i = 0
    j = heading(nxt, i + len(squash(head)[0])) if nxt else -1
    if nxt and j < 0: warn.append("δεν βρέθηκε το τέλος")
    x = pos[i]; y = pos[j] if j >= 0 else len(text)
    pages = [p for k, (o, p) in enumerate(starts) if o < y and (starts[k + 1][0] if k + 1 < len(starts) else len(text)) > x + 40]
    return text[x:y], pages, warn

def build():
    data, emb = [], httpx.Client(timeout=300)
    with psycopg.connect("dbname=rag") as db:
        db.execute("delete from book_chunks where course='is'")
        for n, (ch, title, a, b, head, nxt) in enumerate(SECS, 1):
            text, pages, warn = cut(int(a), int(b), head, nxt)
            t = re.sub(r"\s+", " ", re.sub(r"-\n(?=[α-ωά-ώ])", "", text)).strip()
            for p in pages:
                subprocess.run(["pdftoppm", "-f", str(p + OFFSET), "-l", str(p + OFFSET), "-r", "90", "-png", "-singlefile", PDF, f"{IMG}/h-{p}"], check=True)
            data.append({"n": n, "ch": ch, "title": title, "pages": pages, "questions": [p for p in pages if re.search(r"Ερωτήσεις\s*[-–]\s*Δραστηριότητες", page_text(p))]})
            for part in [t[i:i + 1100] for i in range(0, len(t), 950)]:
                if len(part) < 120: continue
                chunk = f"Ιστορία, ενότητα «{title}»: {part}"
                v = emb.post("http://127.0.0.1:8081/v1/embeddings", json={"input": [chunk], "model": "bge-m3"}).json()["data"][0]["embedding"]
                db.execute("insert into book_chunks(course,sec,page,text,embedding) values('is',%s,%s,%s,%s::vector)", (str(n), pages[0], chunk, "[" + ",".join(map(str, v)) + "]"))
            print(f"{n:>2} σελ {pages} {len(t):>6} χαρ. {title[:45]} {'⚠ ' + ', '.join(warn) if warn else ''}| αρχή: {t[:50]}")
        print("chunks", db.execute("select count(*) from book_chunks where course='is'").fetchone()[0])
    json.dump(data, open(f"{ROOT}/history.json", "w", encoding="utf-8"), ensure_ascii=False)

# ---------- question bank (official platform trapeza.iep.edu.gr, zip of the subject) ----------
TRAPEZA = "/srv/llm/trapeza/istoria-2026"
EXAM_SRC = "Τράπεζα Θεμάτων (ΙΕΠ), Ιστορία Α΄ ΕΠΑΛ"
# tag prefix on the platform -> our syllabus section number
TAGS = {"1.Β": 1, "1.Γ": 2, "1.Γ.5": 3, "3.Γ": 6, "3.Γ.1": 7, "3.Γ.6": 8, "5.Α": 9, "5.Α.2": 11, "5.Α.3": 12, "5.Β": 13, "5.Β.2": 14,
        "5.Δ": 15, "5.Δ.3": 16, "5.Δ.4": 17, "5.Ε.1": 18, "5.Ε.2": 19, "5.ΣΤ": 20, "5.ΣΤ.3": 21, "5.ΣΤ.4": 22, "5.Ζ": 23, "5.Ζ.2": 24}

# wording IEP asks for wherever its items are shown (iep.edu.gr, question bank page)
IEP_NOTE = ("«Το/τα θέμα/τα προέρχεται και αντλήθηκε/αν από την πλατφόρμα της Τράπεζας Θεμάτων Διαβαθμισμένης Δυσκολίας που αναπτύχθηκε "
            "(MIS5070818-Τράπεζα θεμάτων Διαβαθμισμένης Δυσκολίας για τη Δευτεροβάθμια Εκπαίδευση, Γενικό Λύκειο-ΕΠΑΛ) και είναι διαδικτυακά στο "
            "δικτυακό τόπο του Ινστιτούτου Εκπαιδευτικής Πολιτικής (Ι.Ε.Π.) στη διεύθυνση https://www.iep.edu.gr/trapeza-thematon-arxiki-selida/».")

def build_exams():
    """items whose platform tags are all inside the syllabus, ordered by section"""
    items = json.load(open(f"{TRAPEZA}/items.json", encoding="utf-8"))
    ready = []
    for it in items:
        secs, bad = set(), []
        for t in it["tags"]:
            m = re.match(r"(\d\.[Α-Ω]{1,2}(?:\.\d)?)\.", t)
            if m and m.group(1) in TAGS: secs.add(TAGS[m.group(1)])
            elif not (re.match(r"\d+ο Κεφάλαιο", t) or t.startswith("5.Ε. ")): bad.append(t)
        if secs and not bad: ready.append((sorted(secs), it["theme"], it["id"]))
        else: print("left out", it["id"], bad)
    for old in glob.glob(f"{IMG}/t[0-9][0-9][0-9][0-9][0-9]-*.png"): os.remove(old)
    out = []
    for secs, theme, code in sorted(ready):
        imgs = {}
        for kind, src in (("q", f"{TRAPEZA}/{code}.pdf"), ("a", f"{TRAPEZA}/{code}_SOLUTION.pdf")):
            subprocess.run(["pdftoppm", "-r", "90", "-png", src, f"{IMG}/t{code}-{kind}"], check=True)
            imgs[kind] = []
            for i, p in enumerate(sorted(glob.glob(f"{IMG}/t{code}-{kind}-*.png")), 1):
                name = f"t{code}-{kind}{i}.png"; os.replace(p, f"{IMG}/{name}"); imgs[kind].append(name)
        out.append({"code": code, "theme": theme, "secs": secs, "q": imgs["q"], "a": imgs["a"]})
    json.dump(out, open(f"{ROOT}/history_exams.json", "w", encoding="utf-8"), ensure_ascii=False)
    print("items", len(out), "most pages", max(len(e[k]) for e in out for k in "qa"))

def exam_answer(low):
    """«θέματα», «θέματα ενότητας 16», «θέμα 7», «λύση θέμα 7»; None if the question is not about the bank"""
    one = re.search(r"(?:θεμα(?:τοσ)?)\s*(?:νο\.?\s*)?(\d{1,5})(?!\d)", low)
    many = len(low) < 70 and re.search(r"\bθεματα\b|τραπεζα θεματων", low)
    if not one and not many: return None
    exams = json.load(open(f"{ROOT}/history_exams.json", encoding="utf-8"))
    def out(text, images=()):
        if images: text += "\n\n" + IEP_NOTE
        return text, ([{"title": EXAM_SRC, "date": "", "url": "", "images": list(images)}] if images else []), 1.0, False
    if one:
        n = int(one.group(1))
        i = n if 1 <= n <= len(exams) else next((k for k, e in enumerate(exams, 1) if e["code"] == one.group(1)), None)
        if not i: return out(f"Τα θέματα είναι αριθμημένα 1 έως {len(exams)}.")
        e = exams[i - 1]; head = f"Θέμα {i} (κωδ. {e['code']}, {e['theme']}ο θέμα, ενότητες {', '.join(map(str, e['secs']))})"
        if re.search(r"λυσ|απαντ|κλειδ", low): return out(f"{head}: η ενδεικτική απάντηση της Τράπεζας.", e["a"])
        return out(f"{head}. Απάντησε πρώτα μόνος σου και μετά γράψε «λύση θέμα {i}».", e["q"])
    sm = re.search(r"(?:ενοτητ\w*|§)\s*(\d{1,2})(?!\d)", low)
    cm = re.search(r"κεφ(?:αλαι\w*|\.)\s*(\d)", low)
    if not sm and not cm:
        return out(f"Υπάρχουν {len(exams)} θέματα της Τράπεζας στην ύλη. Γράψε π.χ. «θέματα ενότητας 16» ή «θέματα κεφαλαίου 3», και μετά «θέμα 1» ή «λύση θέμα 1».")
    secs = {s["n"]: s["ch"] for s in json.load(open(f"{ROOT}/history.json", encoding="utf-8"))}
    sel = [(i, e) for i, e in enumerate(exams, 1) if (int(sm.group(1)) in e["secs"] if sm else any(secs[n] == cm.group(1) for n in e["secs"]))]
    where = f"την ενότητα {sm.group(1)}" if sm else f"το κεφάλαιο {cm.group(1)}"
    if not sel: return out(f"Δεν υπάρχουν θέματα της Τράπεζας για {where}.")
    by = {t: [str(i) for i, e in sel if e["theme"] == t] for t in sorted({e["theme"] for _, e in sel})}
    return out(f"Θέματα για {where}:\n" + "\n".join(f"{t}ο θέμα: {', '.join(v)}" for t, v in by.items()) + "\nΓράψε «θέμα» και τον αριθμό.")

def search(q, must=""):
    v = httpx.post("http://127.0.0.1:8081/v1/embeddings", json={"input": [q], "model": "bge-m3"}, timeout=60).json()["data"][0]["embedding"]
    vec = "[" + ",".join(map(str, v)) + "]"
    with psycopg.connect("dbname=rag", connect_timeout=3) as db:
        return db.execute("select sec, text, 1-(embedding <=> %s::vector) from book_chunks where course='is' and strpos(text, %s) > 0 or (course='is' and %s='') order by embedding <=> %s::vector limit 5", (vec, must, must, vec)).fetchall()

def answer(q, chat):
    """-> (text, sources, score, blocked), same shape as app.answer."""
    n = squash(q)[0]; low = "".join(c for c in unicodedata.normalize("NFD", q.lower()) if not unicodedata.combining(c))
    secs = json.load(open(f"{ROOT}/history.json", encoding="utf-8"))
    def out(text, pages=(), title=BOOK, score=1.0):
        return text, ([{"title": title, "date": "", "url": "", "images": [f"h-{p}.png" for p in pages]}] if pages else []), score, False
    ex = exam_answer(low.replace("ς", "σ"))
    if ex: return ex
    if re.search(r"διαγωνισμα|\bτεστ\b", low):
        return out("Δεν συντάσσω διαγωνίσματα. Για εξάσκηση υπάρχουν παλιά θέματα της Τράπεζας: γράψε «θέματα».")
    def listing(items): return "\n".join(f"{s['n']}. {s['title']} (κεφ. {s['ch']}, σελ. {s['pages'][0]}-{s['pages'][-1]})" for s in items)
    cm = re.search(r"κεφ(?:αλαι\w*|\.)\s*(\d)", low) or re.search(r"(\d)\s*(?:ο|ου)\s*κεφ", low)
    sm = re.search(r"(?:ενοτητ\w*|§)\s*(\d{1,2})(?!\d)", low)
    sec = next((s for s in secs if sm and s["n"] == int(sm.group(1))), None)
    chs = sorted({s["ch"] for s in secs})
    if sm and not sec: return out(f"Οι ενότητες της εξεταστέας ύλης είναι 1 έως {len(secs)}. Γράψε «ύλη» για να τις δεις.")
    if "ερωτησ" in n:
        sel = [sec] if sec else [s for s in secs if cm and s["ch"] == cm.group(1)]
        if not sel and re.search(r"\b(για|σχετικα)\b", low):
            hits = search(q)
            if hits and hits[0][2] >= 0.45:
                s = secs[int(hits[0][0]) - 1]
                head = f"Δεν φτιάχνω δικές μου ερωτήσεις. Το θέμα είναι στην ενότητα {s['n']} «{s['title']}»"
                if s["questions"]: return out(head + " και αυτές είναι οι ερωτήσεις του βιβλίου.", s["questions"])
                return out(head + ", που δεν έχει ερωτήσεις του βιβλίου. Δες τις σελίδες της.", s["pages"][:4])
        if not sel: return out("Γράψε και το κεφάλαιο ή την ενότητα, π.χ. «ερωτήσεις κεφαλαίου 3».")
        pages = sorted({p for s in sel for p in s["questions"]})
        if not pages: return out("Στις σελίδες της ύλης για αυτή την επιλογή δεν υπάρχουν ερωτήσεις του βιβλίου.")
        return out("Οι ερωτήσεις του βιβλίου (δεν υπάρχουν επίσημες απαντήσεις). Κάποιες μπορεί να αφορούν ενότητες εκτός ύλης.", pages)
    if sec: return out(f"Ενότητα {sec['n']}: {sec['title']} (σελ. βιβλίου {sec['pages'][0]}-{sec['pages'][-1]}).", sec["pages"])
    if (len(q) < 70 and re.search(r"\bυλη\b", low)) or re.fullmatch(r"(ποια|τι)?(ειναι)?(η)?(εξεταστεα|διδακτεα)?υλη(τησιστοριασ|στηνιστορια)?|περιεχομενα|ενοτητεσ", n):
        return out(f"Εξεταστέα ύλη Ιστορίας 2026-2027 (ΦΕΚ Β΄ 4607/2026):\n{listing(secs)}\nΓράψε π.χ. «ενότητα 4» για τις σελίδες, ή «θέματα» για παλιά θέματα της Τράπεζας.")
    if cm and len(q) < 50:
        if cm.group(1) not in chs: return out(f"Το κεφάλαιο {cm.group(1)} δεν ανήκει στην εξεταστέα ύλη (κεφάλαια: {', '.join(chs)}).")
        return out(f"Κεφάλαιο {cm.group(1)}, στην ύλη:\n{listing([s for s in secs if s['ch'] == cm.group(1)])}")
    hits = search(q)
    year = re.search(r"(?<!\d)(1[4-9]\d\d|20[0-2]\d)(?!\d)", q)
    if year:
        dated = search(q, year.group(1))
        if dated: hits = [(h[0], h[1], max(h[2], 0.45)) for h in dated]
    if not hits or hits[0][2] < 0.45: return out("Δεν βρήκα κάτι σχετικό στην εξεταστέα ύλη της Ιστορίας της Α΄ ΕΠΑΛ. Η ύλη είναι επιλεγμένες ενότητες του βιβλίου, από το 1453 και μετά, οπότε κάποια θέματα λείπουν. Για αυτά ρώτησε τον καθηγητή σου. Γράψε «ύλη» για να δεις τις ενότητες.")
    ctx = "\n\n".join(f"[{i}] {h[1]}" for i, h in enumerate(hits, 1))
    ans = chat([{"role": "system", "content": "Είσαι βοηθός μαθητών ΕΠΑΛ στην Ιστορία. Απάντησε ΜΟΝΟ με όσα γράφουν τα αποσπάσματα του σχολικού βιβλίου, σε απλά και σωστά ελληνικά, χωρίς markdown, σε έως 8 σύντομες προτάσεις. Μην προσθέτεις ημερομηνίες, ονόματα ή κρίσεις που δεν υπάρχουν στα αποσπάσματα. Αν δεν απαντούν στην ερώτηση, πες το."},
                {"role": "user", "content": f"ΑΠΟΣΠΑΣΜΑΤΑ:\n{ctx}\n\nΕΡΩΤΗΣΗ: {q}"}])
    top = secs[int(hits[0][0]) - 1]
    return out(f"{ans}\n\n(Αυτόματη απάντηση από την ενότητα «{top['title']}». Έλεγξέ την με τις σελίδες του βιβλίου.)", top["pages"][:4], f"{BOOK}, ενότητα {top['n']}", float(hits[0][2]))

if __name__ == "__main__" and sys.argv[1:] == ["build"]: build(); build_exams()
elif __name__ == "__main__" and sys.argv[1:] == ["exams"]: build_exams()
