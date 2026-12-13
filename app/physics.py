"""Physics Α' ΕΠΑΛ: only the examinable sections of ΦΕΚ Β΄ 4607/2026. The model writes NOTHING here: formulas are lost in
text extraction and the book has no official solutions, so every answer is a fixed sentence plus page images of the book.
  python physics.py build   -> static/physics.json, book_chunks(course='fy'), static/lyseis/f-<printed page>.png"""
import os, re, sys, glob, json, subprocess, unicodedata, httpx, psycopg
from history import IEP_NOTE

ROOT = "/srv/llm/rag/static"; IMG = ROOT + "/lyseis"
PDF = "/srv/llm/books/fysiki-a-epal/Fysiki-A-EPAL.pdf"; OFFSET = 1          # PDF page = printed page + 1
BOOK = "Φυσική Α΄ ΕΠΑΛ (Γαροφαλάκης, Παγώνης, Σπυροπούλου)"
# (number, title, first and last printed page, limits set by the ΦΕΚ); pages from the book's table of contents
SECS = [("2.1", "Η έννοια της δύναμης", 25, 26, ""), ("2.2", "Τα χαρακτηριστικά της δύναμης", 26, 28, ""),
        ("2.3", "Δυνάμεις επαφής και δυνάμεις από απόσταση", 29, 31, ""), ("2.5", "Η δύναμη ως αιτία παραμόρφωσης – Νόμος Hooke", 35, 38, ""),
        ("2.6", "Μέτρηση δυνάμεων με το δυναμόμετρο", 39, 39, ""), ("2.8", "Σύνθεση δυνάμεων", 45, 49, "Μόνο συγγραμμικές και κάθετες· εκτός το λυμένο παράδειγμα."),
        ("2.9", "Ανάλυση δύναμης σε συνιστώσες", 50, 53, ""), ("2.10", "Δράση – Αντίδραση, 3ος νόμος του Νεύτωνα", 54, 56, ""),
        ("4.1", "Το αίνιγμα της κίνησης (μέση και στιγμιαία ταχύτητα)", 90, 101, "Εκτός ο μαθηματικός προβληματισμός στη στιγμιαία ταχύτητα."),
        ("4.2", "Αδράνεια – 1ος νόμος του Νεύτωνα", 102, 103, "Εκτός το ιστορικό σημείωμα."), ("4.3", "Ευθύγραμμη ομαλή κίνηση", 104, 107, ""),
        ("4.4", "Ευθύγραμμη ομαλά μεταβαλλόμενη κίνηση – Επιτάχυνση", 108, 118, "Εκτός οι αποδείξεις τύπων και το παράδειγμα 3."),
        ("4.5", "Δύναμη και επιτάχυνση – 2ος νόμος του Νεύτωνα, βάρος", 124, 137, "Στο βάρος περιλαμβάνονται τα παραδείγματα 1, 3, 4, 5."),
        ("4.9", "Τριβή", 161, 162, ""), ("4.10", "Στατική τριβή", 163, 164, "Εκτός ο υπολογισμός του συντελεστή."),
        ("4.11", "Τριβή ολίσθησης", 165, 172, "Εκτός το παράδειγμα με τα δύο σώματα και την τροχαλία και το «ας στοχαστούμε»."),
        ("5.1", "Από τη βιολογική εργασία στο φυσικό έργο", 183, 184, ""), ("5.2", "Έργο σταθερής δύναμης", 185, 188, "Μέχρι την αναφορά στον James P. Joule, μαζί με το παράδειγμα."),
        ("5.3", "Έργο γνωστών δυνάμεων (βάρος)", 189, 195, ""), ("5.4", "Ρυθμοί έργου", 196, 197, "Μέχρι τη σχέση 5.3."),
        ("5.6", "Έργο και ενέργεια", 201, 208, "Εκτός οι αποδείξεις· περιλαμβάνεται το δεύτερο παράδειγμα.")]
# end-of-section «Ερωτήσεις – Ασκήσεις» pages per chapter
QUESTIONS = {"2": [43, 44, 61, 62, 63, 64], "4": [119, 120, 121, 122, 123, 138, 139, 140, 141, 177, 178, 179, 180, 181, 182], "5": [211, 212, 213, 214, 215, 216]}

def plain(s): return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if not unicodedata.combining(c)).replace("ς", "σ")

def embed(text):
    v = httpx.post("http://127.0.0.1:8081/v1/embeddings", json={"input": [text], "model": "bge-m3"}, timeout=180).json()["data"][0]["embedding"]
    return "[" + ",".join(map(str, v)) + "]"

def render(p):
    subprocess.run(["pdftoppm", "-f", str(p + OFFSET), "-l", str(p + OFFSET), "-r", "90", "-png", "-singlefile", PDF, f"{IMG}/f-{p}"], check=True)

def build():
    with psycopg.connect("dbname=rag") as db:
        db.execute("delete from book_chunks where course='fy'")
        for num, title, a, b, _ in SECS:
            for p in range(a, b + 1):
                t = subprocess.run(["pdftotext", "-f", str(p + OFFSET), "-l", str(p + OFFSET), PDF, "-"], capture_output=True, text=True, check=True).stdout
                t = f"{title}. " + re.sub(r"\s+", " ", t)[:2500]
                db.execute("insert into book_chunks(course,sec,page,text,embedding) values('fy',%s,%s,%s,%s::vector)", (num, p, t, embed(t)))
                render(p)
    for pages in QUESTIONS.values():
        for p in pages: render(p)
    json.dump([{"n": n, "title": t, "pages": list(range(a, b + 1)), "note": note} for n, t, a, b, note in SECS], open(f"{ROOT}/physics.json", "w", encoding="utf-8"), ensure_ascii=False)
    print("sections", len(SECS), "pages", sum(b - a + 1 for _, _, a, b, _ in SECS), "question pages", sum(map(len, QUESTIONS.values())))

# ---------- question bank (official platform trapeza.iep.edu.gr, zip of the subject) ----------
TRAPEZA = "/srv/llm/trapeza/fysiki-2026"
EXAM_SRC = "Τράπεζα Θεμάτων (ΙΕΠ), Φυσική Α΄ ΕΠΑΛ"

def build_exams():
    """items whose platform tags are all inside the syllabus (in_syllabus.json), ordered by section"""
    items = json.load(open(f"{TRAPEZA}/in_syllabus.json", encoding="utf-8"))
    key = lambda s: tuple(int(x) for x in s.split("."))
    for old in glob.glob(f"{IMG}/p[0-9][0-9][0-9][0-9][0-9]-*.png"): os.remove(old)
    out = []
    for it in sorted(items, key=lambda i: (max(map(key, i["secs"])), i["theme"], i["code"])):
        code = it["code"]; imgs = {}
        for kind, src in (("q", f"{TRAPEZA}/{code}.pdf"), ("a", f"{TRAPEZA}/{code}_SOLUTION.pdf")):
            subprocess.run(["pdftoppm", "-r", "90", "-png", src, f"{IMG}/p{code}-{kind}"], check=True)
            imgs[kind] = []
            for i, p in enumerate(sorted(glob.glob(f"{IMG}/p{code}-{kind}-*.png")), 1):
                name = f"p{code}-{kind}{i}.png"; os.replace(p, f"{IMG}/{name}"); imgs[kind].append(name)
        out.append({"code": code, "theme": it["theme"], "secs": sorted(set(it["secs"]), key=key), "q": imgs["q"], "a": imgs["a"]})
    json.dump(out, open(f"{ROOT}/physics_exams.json", "w", encoding="utf-8"), ensure_ascii=False)
    print("items", len(out))

def exam_answer(low):
    """«θέματα», «θέματα 4.3», «θέμα 7», «λύση θέμα 7»; None if the question is not about the bank"""
    one = re.search(r"(?:θεμα(?:τοσ)?)\s*(?:νο\.?\s*)?(\d{1,5})(?!\d|\.\d)", low)
    many = re.search(r"\bθεματα\b|τραπεζα θεματων|διαγωνισμα", low)
    if not one and not many: return None
    exams = json.load(open(f"{ROOT}/physics_exams.json", encoding="utf-8"))
    def out(text, images=()):
        if images: text += "\n\n" + IEP_NOTE
        return text, ([{"title": EXAM_SRC, "date": "", "url": "", "images": list(images)}] if images else []), 1.0, False
    if one:
        n = int(one.group(1))
        i = n if 1 <= n <= len(exams) else next((k for k, e in enumerate(exams, 1) if e["code"] == one.group(1)), None)
        if not i: return out(f"Τα θέματα είναι αριθμημένα 1 έως {len(exams)}.")
        e = exams[i - 1]; head = f"Θέμα {i} (κωδ. {e['code']}, {e['theme']}ο θέμα, ενότητες {', '.join(e['secs'])})"
        if re.search(r"λυσ|απαντ", low): return out(f"{head}: η ενδεικτική απάντηση της Τράπεζας.", e["a"])
        return out(f"{head}. Λύσε το πρώτα μόνος σου και μετά γράψε «λύση θέμα {i}».", e["q"])
    sm = re.search(r"(?<!\d)([245])\s*\.\s*(\d{1,2})(?!\d)", low)
    cm = re.search(r"κεφ(?:αλαι\w*|\.)\s*(\d)", low)
    want = f"{sm.group(1)}.{int(sm.group(2))}" if sm else None
    sel = [(i, e) for i, e in enumerate(exams, 1) if (not want or want in e["secs"]) and (want or not cm or any(s.startswith(cm.group(1) + ".") for s in e["secs"]))]
    if not want and not cm:
        return out(f"Υπάρχουν {len(exams)} θέματα της Τράπεζας στην ύλη (2ο και 4ο θέμα). Γράψε π.χ. «θέματα 4.3» ή «θέματα κεφαλαίου 5», και μετά «θέμα 1» ή «λύση θέμα 1».")
    if not sel: return out("Δεν υπάρχουν θέματα της Τράπεζας γι' αυτή την επιλογή. Γράψε «ύλη» για τις ενότητες.")
    by = {t: [str(i) for i, e in sel if e["theme"] == t] for t in ("2", "4")}
    return out(f"Θέματα για {'την ενότητα ' + want if want else 'το κεφάλαιο ' + cm.group(1)}:\n" + "\n".join(f"{t}ο θέμα: {', '.join(v)}" for t, v in by.items() if v) + "\nΓράψε «θέμα» και τον αριθμό.")

def answer(q, chat=None):
    """-> (text, sources, score, blocked), same shape as app.answer."""
    low = plain(q)
    def out(text, pages=(), title=BOOK, score=1.0):
        return text, ([{"title": title, "date": "", "url": "", "images": [f"f-{p}.png" for p in pages]}] if pages else []), score, False
    ex = exam_answer(low)
    if ex: return ex
    listing = "\n".join(f"{n}. {t}" for n, t, *_ in SECS)
    def section(s, lead=""):
        n, t, a, b, note = s
        return out(f"{lead}Ενότητα {n}: {t} (σελ. βιβλίου {a}-{b})." + (f"\nΠροσοχή στην ύλη: {note}" if note else ""), range(a, b + 1), f"{BOOK}, ενότητα {n}")
    sm = re.search(r"(?<!\d)([1-7])\s*\.\s*(\d{1,2})(?!\d)", low)
    cm = re.search(r"κεφ(?:αλαι\w*|\.)\s*(\d)", low) or re.search(r"(\d)\s*(?:ο|ου)\s*κεφ", low)
    if re.search(r"ερωτησ|ασκησ|προβλημα", low):
        ch = cm.group(1) if cm else (sm.group(1) if sm else None)
        if ch not in QUESTIONS: return out("Γράψε και το κεφάλαιο της ύλης (2, 4 ή 5), π.χ. «ασκήσεις κεφαλαίου 4».")
        return out(f"Ερωτήσεις και ασκήσεις του βιβλίου για το κεφάλαιο {ch}. Δεν υπάρχουν επίσημες λύσεις και δεν λύνω ασκήσεις. Κάποιες μπορεί να αφορούν ενότητες εκτός ύλης.", QUESTIONS[ch])
    if sm:
        n = f"{sm.group(1)}.{int(sm.group(2))}"
        s = next((s for s in SECS if s[0] == n), None)
        return section(s) if s else out(f"Η ενότητα {n} δεν είναι στην εξεταστέα ύλη. Γράψε «ύλη» για να τις δεις.")
    if len(q) < 70 and re.search(r"\bυλη\b|ενοτητεσ|περιεχομενα", low):
        return out(f"Εξεταστέα ύλη Φυσικής 2026-2027 (ΦΕΚ Β΄ 4607/2026):\n{listing}\nΓράψε π.χ. «ενότητα 4.3», «ασκήσεις κεφαλαίου 4» ή «θέματα 4.3».")
    if cm:
        sel = [f"{n}. {t}" for n, t, *_ in SECS if n.startswith(cm.group(1) + ".")]
        if not sel: return out(f"Το κεφάλαιο {cm.group(1)} δεν ανήκει στην εξεταστέα ύλη (κεφάλαια 2, 4, 5).")
        return out(f"Κεφάλαιο {cm.group(1)}, στην ύλη:\n" + "\n".join(sel))
    vec = embed(q)
    with psycopg.connect("dbname=rag", connect_timeout=3) as db:
        hit = db.execute("select sec, 1-(embedding <=> %s::vector) from book_chunks where course='fy' order by embedding <=> %s::vector limit 1", (vec, vec)).fetchone()
    if not hit or hit[1] < 0.50: return out("Δεν βρήκα κάτι σχετικό στην εξεταστέα ύλη της Φυσικής. Γράψε «ύλη» για να δεις τις ενότητες.")
    s = next(s for s in SECS if s[0] == hit[0])
    text, src, _, blocked = section(s, "Στη Φυσική δεν γράφω δικές μου εξηγήσεις· διάβασε το σχετικό σημείο του βιβλίου. ")
    return text, src, float(hit[1]), blocked

if __name__ == "__main__" and sys.argv[1:] == ["build"]: build(); build_exams()
elif __name__ == "__main__" and sys.argv[1:] == ["exams"]: build_exams()
