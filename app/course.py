"""Electrology / Electronics of the 1st EPAL grade: textbook pages and official solutions as IMAGES, limited to the
2026-27 syllabus (ΥΠΑΙΘΑ Ρ27Θ46ΝΚΠΔ-ΣΧ3, 04.08.2026); free questions are answered from the syllabus pages only.
  python course.py build"""
import re, sys, glob, json, html, subprocess, unicodedata, httpx, psycopg

ROOT = "/srv/llm/rag/static"; IMG = ROOT + "/lyseis"
BOOKS = "/srv/llm/books/"
NAME = {"el": "Αρχές Ηλεκτρολογίας", "en": "Αρχές Ηλεκτρονικής"}
PDF = {"el": BOOKS + "stoicheia-ilektrologias-a-b-epal/*.pdf", "en": BOOKS + "stoicheia-ilektronikis-a-epal/*.pdf", "sol": BOOKS + "ilektrologia-lyseis/*.pdf"}

def T(s): return [(a, int(b), c) for a, b, c in (l.split("|") for l in s.strip().split("\n"))]
# section | first PDF page | title   (only what the syllabus lists)
SECS = {"el": T("""1.1|18|Δομή του ατόμου – ηλεκτρικό φορτίο
1.2|22|Το ηλεκτρικό ρεύμα
1.3|24|Αγωγοί, μονωτές και ημιαγωγοί
1.4|26|Η ηλεκτρική τάση
1.5|29|Οι ηλεκτρικές πηγές
1.6|36|Το ηλεκτρικό κύκλωμα
1.7|41|Η ένταση του ηλεκτρικού ρεύματος
1.8|43|Μέτρηση της τάσης και της έντασης
1.9|45|Η ηλεκτρική αντίσταση
2.1|59|Ο νόμος του Ωμ
2.2|64|Τρόποι σύνδεσης αντιστάσεων
2.3|76|Εφαρμογές του νόμου του Ωμ
3.1|93|Μηχανική ενέργεια και ισχύς
3.2|96|Ηλεκτρική ισχύς
3.3|103|Ηλεκτρική ενέργεια
3.4|104|Μέτρηση της ηλεκτρικής ισχύος και ενέργειας
4.1|118|Συνεχές και εναλλασσόμενο ρεύμα
4.6|132|Ο πυκνωτής
5.1|148|Μαγνήτες
5.2|152|Το μαγνητικό πεδίο
5.3|155|Ηλεκτρικό ρεύμα και μαγνητικό πεδίο
5.4|160|Ο ηλεκτρονόμος
5.5|163|Η ηλεκτρομαγνητική επαγωγή
5.6|167|Η αυτεπαγωγή
5.7|169|Το πηνίο στο εναλλασσόμενο ρεύμα
6.2|185|Δομή μιας ηλεκτρικής εγκατάστασης
6.3|189|Αγωγοί
6.4|195|Σωλήνες
6.5|201|Διακόπτες
6.6|205|Ασφάλειες
6.7|210|Ρευματοδότες – ρευματολήπτες
6.8|211|Πίνακες διανομής
7.1|223|Ηλεκτροπληξία
7.2|226|Πρώτες βοήθειες
7.3|230|Προστασία από την ηλεκτροπληξία
7.4|240|Ο ρόλος της γείωσης
8.1|256|Γεννήτριες – κινητήρες
8.2|257|Μηχανές συνεχούς και εναλλασσόμενου ρεύματος
8.3|267|Ηλεκτρικές μηχανές εναλλασσόμενου ρεύματος
8.4|285|Ροπή και ισχύς των κινητήρων
8.5|289|Εγκατάσταση των ηλεκτρικών κινητήρων
8.6|298|Συνήθεις βλάβες κινητήρων
8.7|300|Μετασχηματιστές
8.8|306|Ανόρθωση εναλλασσόμενου ρεύματος
9.1|316|Αυτοματισμοί – εισαγωγή
9.2|319|Διάκριση αυτοματισμών
9.3|324|Ηλεκτρικοί αυτοματισμοί
9.4|336|Ηλεκτρονικά στοιχεία αυτοματισμών – αισθητήρια
9.5|344|Πνευματικοί αυτοματισμοί
9.6|347|Υδραυλικοί αυτοματισμοί
9.7|347|Σύνθετα συστήματα αυτοματισμού"""),
        "en": T("""1.1|16|Γενικά (στερεά σώματα)
1.2|21|Ενεργειακές ζώνες
1.3|23|Μονωτές – αγωγοί – ημιαγωγοί
1.4|27|Ημιαγωγοί με προσμίξεις
1.5|32|Επίδραση θερμοκρασίας και φωτός στους ημιαγωγούς
2.1|46|Δίοδοι – γενικά
2.2|50|Πόλωση διόδου
2.3|67|Ειδικές δίοδοι
2.6|85|Συμβολισμός και κώδικες διόδων
4.1|134|Θυρίστορ – γενικά
4.2|147|Αμφίδρομα θυρίστορ
5.1|156|Τρανζίστορ – γενικά
5.2|161|Λειτουργία τρανζίστορ
5.3|167|Βασικές συνδεσμολογίες τρανζίστορ
5.4|181|Ενισχυτική διάταξη κοινού εκπομπού
8.1|224|Ψηφιακά ηλεκτρονικά – γενικά
8.2|228|Βασικές λογικές πύλες
8.3|244|Σχεδίαση λογικών κυκλωμάτων""")}
# last page of the sections that are NOT followed directly by the next listed one
LAST = {"el": {"1.9": 52, "2.3": 84, "3.4": 107, "4.1": 120, "4.6": 139, "5.7": 172, "6.8": 216, "7.4": 249, "8.8": 311, "9.6": 347, "9.7": 374},
        "en": {"1.5": 40, "2.3": 79, "2.6": 90, "4.2": 150, "5.4": 182, "8.3": 246}}
NOTE = {("en", "5.1"): "Η υποενότητα 5.1.1 είναι εκτός ύλης.", ("en", "5.4"): "Η υποενότητα 5.4.3 είναι εκτός ύλης.", ("en", "2.6"): "Από την 2.6 διδάσκεται η 2.6.2."}
EN_QUESTIONS = {"1": [41], "2": [91, 92], "4": [151, 152], "5": [193, 194], "8": [247, 248, 249, 250, 251]}
SOL_PAGES = {1: (16, 29), 2: (30, 51), 3: (52, 69), 4: (70, 83), 5: (84, 99), 6: (100, 109), 7: (110, 117), 8: (118, 131), 9: (132, 143)}

def pdf(k): return glob.glob(PDF[k])[0]

def ranges(c):
    out, S = {}, SECS[c]
    for i, (sec, start, title) in enumerate(S):
        end = LAST[c].get(sec)
        if end is None:
            nxt = S[i + 1][1]
            head = [l.strip() for l in subprocess.run(["pdftotext", "-f", str(nxt), "-l", str(nxt), "-layout", pdf(c), "-"], capture_output=True, text=True).stdout.split("\n") if l.strip()]
            at_top = any(l.startswith(S[i + 1][0]) for l in head[:2])      # does the next section start at the top of its page?
            end = max(start, nxt - 1 if at_top else nxt)
        out[sec] = (start, end, title)
    return out

def png(src, page, name, dpi=90, crop=None):
    extra = [] if crop is None else ["-x", "0", "-y", str(crop[0]), "-W", str(crop[2]), "-H", str(crop[1])]
    subprocess.run(["pdftoppm", "-f", str(page), "-l", str(page), "-r", str(dpi), "-png", "-singlefile"] + extra + [src, f"{IMG}/{name}"], check=True)
    return name + ".png"

def solutions():
    TOP, BOTTOM, DPI = 75, 685, 110
    x = subprocess.run(["pdftotext", "-bbox-layout", pdf("sol"), "-"], capture_output=True, text=True, check=True).stdout
    pages = []
    for body in re.findall(r"<page (.*?)</page>", x, re.S):
        w = float(re.search(r'width="([\d.]+)"', body).group(1)); ls = []
        for line in re.findall(r"<line [^>]*>(.*?)</line>", body, re.S):
            ws = [(float(a), float(b), html.unescape(t)) for a, b, t in re.findall(r'<word xMin="([\d.]+)" yMin="([\d.]+)"[^>]*>(.*?)</word>', line)]
            if ws: ls.append((min(y for _, y, _ in ws), min(a for a, _, _ in ws), " ".join(t for _, _, t in ws)))
        pages.append((w, sorted(ls)))
    items = []
    for ch, (first, lastp) in SOL_PAGES.items():
        kind, last, mine = ("a" if ch <= 5 else "q"), 0, []
        for p in range(first, lastp + 1):
            w, ls = pages[p - 1]
            body = [l for l in ls if TOP < l[0] < BOTTOM]
            margin = min((xx for _, xx, t in body if re.match(r"\d{1,2}[.)]", t) and xx < 130), default=110)
            for y, xx, t in body:
                m = re.match(r"(\d{1,2})\.(?!\d)", t)
                if not m and kind == "a": m = re.match(rf"({last + 1})\)", t)          # one exercise is written "5)"
                if not m or xx - margin > 14: continue
                n = int(m.group(1))
                if kind == "a" and n == 1 and last >= 2: kind, last = "q", 0
                if n in (last + 1, last + 2): last = n; mine.append({"ch": ch, "kind": kind, "n": n, "page": p, "y": y, "w": w})
        for i, it in enumerate(mine):
            end = (mine[i + 1]["page"], mine[i + 1]["y"]) if i + 1 < len(mine) else (lastp, BOTTOM)
            it["images"] = []
            for p in range(it["page"], end[0] + 1):
                y0 = it["y"] - 6 if p == it["page"] else TOP
                y1 = end[1] - 4 if p == end[0] else BOTTOM
                if y1 - y0 < 16: continue
                k = DPI / 72
                it["images"].append(png(pdf("sol"), p, f"s{ch}-{it['kind']}-{it['n']}-{p}", DPI, (int(y0 * k), int((y1 - y0) * k), int(it["w"] * k))))
        items += mine
    return items

def build():
    data = {"secs": {}, "sol": []}
    emb = httpx.Client(timeout=300)
    with psycopg.connect("dbname=rag") as db:
        db.execute("delete from book_chunks where course in ('el','en')")
        for c in SECS:
            data["secs"][c] = {}
            done = set()
            for sec, (a, b, title) in ranges(c).items():
                names = [png(pdf(c), p, f"{'e' if c == 'el' else 'n'}{sec.replace('.', '_')}-{p}") for p in range(a, b + 1)]
                data["secs"][c][sec] = {"title": title, "images": names, "pages": [a, b]}
                for p in range(a, b + 1):
                    if p in done: continue
                    done.add(p)
                    t = subprocess.run(["pdftotext", "-f", str(p), "-l", str(p), pdf(c), "-"], capture_output=True, text=True).stdout
                    t = re.sub(r"\s+", " ", re.sub(r"-\n(?=[α-ω])", "", t)).strip()
                    for part in [t[i:i + 1100] for i in range(0, len(t), 950)]:
                        if len(part) < 150: continue
                        text = f"{NAME[c]}, § {sec} {title}: {part}"
                        v = emb.post("http://127.0.0.1:8081/v1/embeddings", json={"input": [text], "model": "bge-m3"}).json()["data"][0]["embedding"]
                        db.execute("insert into book_chunks(course,sec,page,text,embedding) values(%s,%s,%s,%s,%s::vector)", (c, sec, p, text, "[" + ",".join(map(str, v)) + "]"))
            print(c, len(data["secs"][c]), "sections")
        print("chunks", db.execute("select count(*) from book_chunks").fetchone()[0])
    data["sol"] = [{k: i[k] for k in ("ch", "kind", "n", "images")} for i in solutions()]
    for ch in SOL_PAGES:
        print(" solutions ch", ch, {k: [i["n"] for i in data["sol"] if i["ch"] == ch and i["kind"] == k][-1:] + [sum(1 for i in data["sol"] if i["ch"] == ch and i["kind"] == k)] for k in "aq"})
    json.dump(data, open(f"{ROOT}/courses.json", "w", encoding="utf-8"), ensure_ascii=False)

# ---------------------------------------------------------------- questions
def norm(q): return "".join(ch for ch in unicodedata.normalize("NFD", q.lower()) if not unicodedata.combining(ch))
_ORD = ["πρωτ", "δευτερ", "τριτ", "τεταρτ", "πεμπτ", "εκτ", "εβδομ", "ογδο", "ενατ", "δεκατ"]

def detect(q, chosen):
    """Which course the question belongs to; None = not a course question."""
    if chosen in ("el", "en"): return chosen
    n = norm(q)
    c = "el" if re.search(r"ηλεκτρολογ", n) else "en" if re.search(r"ηλεκτρονικ", n) else None
    if c and re.search(r"ασκ|ερωτησ|§|παραγραφ|κεφαλαι|θεωρια|βιβλι|[1-9]\.[1-9]", n) and not re.search(r"ειδικοτητ|τομε[ασ]|υλη|εξετα|ωρ(ες|εσ)\b", n): return c
    return None

def answer(q, c, chat):
    """-> (text, sources, score, blocked), same shape as app.answer."""
    n = norm(q)
    data = json.load(open(f"{ROOT}/courses.json", encoding="utf-8"))
    secs = data["secs"][c]
    book = f"«Στοιχεία {'Ηλεκτρολογίας' if c == 'el' else 'Ηλεκτρονικής'}» (σχολικό βιβλίο)"
    def out(text, images=(), title=book):
        return text, ([{"title": title, "date": "", "url": "", "images": list(images)}] if images else []), 1.0, False
    chapters = sorted({s.split(".")[0] for s in secs}, key=int)
    sm = re.search(r"(?<![\d.])([1-9])\s*[.,]\s*([1-9])(?![\d.])", n)
    cm = re.search(r"κεφ(?:αλαι\w*|\.)\s*(\d)", n) or re.search(r"(\d)\s*(?:ο|ου)\s*κεφ", n)
    ch = cm.group(1) if cm else (sm.group(1) if sm else None)
    if re.search(r"ασκ|ερωτησ", n):
        rest = re.sub(r"κεφ(?:αλαι\w*|\.)\s*\d|\d\s*(?:ο|ου)\s*κεφ\w*|[1-9]\s*[.,]\s*[1-9]", " ", n)
        m = (re.search(r"(?<!\d)(\d{1,2})\s*(?:η|ης|ην)?\s*(?:ασκ|ερωτησ)", rest) or re.search(r"(?:ασκ\w*\.?|ερωτησ\w*)\s*(?:νο\.?|αρ\.?)?\s*(\d{1,2})", rest))
        num = int(m.group(1)) if m else next((i for i, w in enumerate(_ORD, 1) if re.search(w + r"(η|ην|ης)\s+(ασκ|ερωτησ)", rest)), None)
        if not ch: return out(f"Γράψε και το κεφάλαιο, π.χ. «άσκηση 3 του κεφαλαίου 2» ({NAME[c]}). Κεφάλαια στην ύλη: {', '.join(chapters)}.")
        if ch not in chapters: return out(f"Το κεφάλαιο {ch} δεν ανήκει στη διδακτέα ύλη του μαθήματος {NAME[c]}.")
        if c == "en":
            imgs = [f"n{ch}_0-{p}.png" for p in EN_QUESTIONS.get(ch, [])]
            return out(f"Για την Ηλεκτρονική δεν υπάρχει επίσημο βιβλίο λύσεων, οπότε δεν δίνω απαντήσεις. Ακολουθούν οι ερωτήσεις και ασκήσεις του κεφαλαίου {ch} από το βιβλίο.", imgs)
        kind = "q" if re.search(r"ερωτησ", n) or int(ch) > 5 else "a"
        here = [i for i in data["sol"] if i["ch"] == int(ch) and i["kind"] == kind]
        what = "άσκηση" if kind == "a" else "ερώτηση"
        e = next((i for i in here if i["n"] == num), None)
        if not e:
            return out(f"Στο κεφάλαιο {ch} υπάρχουν λύσεις για {what}: {', '.join(str(i['n']) for i in here)}. Γράψε π.χ. «{what} {here[0]['n']} του κεφαλαίου {ch}»." if here else "Δεν έχω λύσεις γι' αυτό το κεφάλαιο.")
        text = f"{NAME[c]}, κεφάλαιο {ch}, {what} {num}. Η λύση από το επίσημο βιβλίο λύσεων:"
        if kind == "a":
            import explain                          # (explain imports this module)
            x = explain.shown(int(ch), num)
            if x: text = f"{explain.header(ch, num)}\n\n{x}\n\nΗ λύση από το επίσημο βιβλίο λύσεων:"
        return out(text, e["images"], "Στοιχεία Ηλεκτρολογίας – Λύσεις των ασκήσεων (επίσημο βιβλίο)")
    def listing(chs):
        return "\n".join(f"- § {s} {e['title']}" for s, e in secs.items() if s.split(".")[0] in chs)
    if re.search(r"(διδακτε|εξεταστε)?α?\s*υλη\b|περιεχομεν", n):
        return out(f"Διδακτέα ύλη 2026-2027, {NAME[c]} (έγγραφο ΥΠΑΙΘΑ, 04.08.2026):\n{listing(chapters)}")
    if sm:
        sec = f"{sm.group(1)}.{sm.group(2)}"
        if sec not in secs: return out(f"Η παράγραφος {sec} δεν ανήκει στη διδακτέα ύλη του μαθήματος {NAME[c]}.")
        e = secs[sec]
        return out(f"{NAME[c]}, § {sec} «{e['title']}» ({len(e['images'])} σελίδες). {NOTE.get((c, sec), '')}".strip(), e["images"])
    if ch and len(n) < 60:
        if ch not in chapters: return out(f"Το κεφάλαιο {ch} δεν ανήκει στη διδακτέα ύλη του μαθήματος {NAME[c]}.")
        return out(f"Κεφάλαιο {ch} ({NAME[c]}), στην ύλη:\n{listing([ch])}\nΓράψε π.χ. «§ {ch}.1» για να δεις τις σελίδες.")
    if re.search(r"\d+(?:[.,]\d+)?\s*(v|a|ω|w|kw|kwh|ma|βολτ|αμπερ|ωμ|ohm)\b", n) and re.search(r"υπολογ|βρες|βρειτε|ποσ[ηοα]|λυσε", n):
        return out("Δεν κάνω υπολογισμούς σε ασκήσεις, γιατί μπορεί να βγάλω λάθος αποτέλεσμα. Μπορώ να δείξω τη λυμένη άσκηση του βιβλίου, π.χ. «άσκηση 1 του κεφαλαίου 2», ή τη θεωρία, π.χ. «§ 2.1».")
    v = httpx.post("http://127.0.0.1:8081/v1/embeddings", json={"input": [q], "model": "bge-m3"}, timeout=60).json()["data"][0]["embedding"]
    vec = "[" + ",".join(map(str, v)) + "]"
    with psycopg.connect("dbname=rag", connect_timeout=3) as db:
        hits = db.execute("select sec, page, text, 1-(embedding <=> %s::vector) from book_chunks where course=%s order by embedding <=> %s::vector limit 4", (vec, c, vec)).fetchall()
    if not hits or hits[0][3] < 0.45:
        return out(f"Δεν βρήκα κάτι σχετικό στην ύλη του μαθήματος {NAME[c]}. Γράψε «ύλη» για να δεις τις ενότητες.")
    ctx = "\n\n".join(f"[{i}] {h[2]}" for i, h in enumerate(hits, 1))
    ans = chat([{"role": "system", "content": "Είσαι βοηθός μαθητών ΕΠΑΛ. Απάντησε ΜΟΝΟ με όσα γράφουν τα αποσπάσματα του σχολικού βιβλίου, σε απλά ελληνικά, χωρίς markdown, σε έως 6 σύντομες προτάσεις. Μην κάνεις υπολογισμούς και μην προσθέτεις δικές σου γνώσεις. Αν τα αποσπάσματα δεν απαντούν, πες το."},
                {"role": "user", "content": f"ΑΠΟΣΠΑΣΜΑΤΑ:\n{ctx}\n\nΕΡΩΤΗΣΗ: {q}"}])
    pre = "e" if c == "el" else "n"
    imgs, seen = [], set()
    for s, p, _, _ in hits[:2]:
        name = f"{pre}{s.replace('.', '_')}-{p}.png"
        if name in secs[s]["images"] and p not in seen: imgs.append(name); seen.add(p)
    text = f"{ans}\n\n(Αυτόματη εξήγηση από την § {hits[0][0]} «{secs[hits[0][0]]['title']}». Έλεγξέ την με τις σελίδες του βιβλίου.)"
    return text, [{"title": f"{book}, § {hits[0][0]}", "date": "", "url": "", "images": imgs}], float(hits[0][3]), False

if __name__ == "__main__" and sys.argv[1:] == ["build"]:
    for ch_, ps in EN_QUESTIONS.items():
        for p_ in ps: png(pdf("en"), p_, f"n{ch_}_0-{p_}")
    build()
