"""Geometry Α' course: syllabus of ΦΕΚ Β΄ 4607/2026. Only page images and fixed sentences; the model writes nothing.
  python geometry.py build -> static/lyseis/g-<book page>.png, gl-<solutions pdf page>.png, g<code>-*.png, static/geometry_exams.json"""
import re, sys, glob, subprocess, httpx
import algebra

IMG = "/srv/llm/rag/static/lyseis"
BOOK_PDF = glob.glob("/srv/llm/books/geometria-a-lykeiou/*.pdf"); SOL_PDF = "/srv/llm/books/geometria-a-lykeiou-lyseis/Lyseis.pdf"
OFFSET = 1                                                  # textbook: PDF page = printed page + 1
BOOK = "Ευκλείδεια Γεωμετρία Α΄ ΓΕΛ, Τεύχος Α΄"
SOL = "Γεωμετρία, Λύσεις των ασκήσεων (επίσημο βιβλίο)"
# section: (title, first and last printed page of the textbook, limits of the ΦΕΚ)
SECS = {"2.16": ("Απλές σχέσεις γωνιών", 25, 28, ""), "3.1": ("Είδη και στοιχεία τριγώνων", 40, 41, ""),
        "3.2": ("1ο κριτήριο ισότητας τριγώνων", 41, 43, "εκτός των αποδείξεων"), "3.3": ("2ο κριτήριο ισότητας τριγώνων", 44, 44, "εκτός η απόδειξη του θεωρήματος"),
        "3.4": ("3ο κριτήριο ισότητας τριγώνων", 44, 48, "εκτός των αποδείξεων"), "3.5": ("Ύπαρξη και μοναδικότητα καθέτου", 49, 49, "εκτός η απόδειξη του θεωρήματος"),
        "3.6": ("Κριτήρια ισότητας ορθογώνιων τριγώνων", 49, 54, "εκτός των αποδείξεων"), "3.7": ("Κύκλος – Μεσοκάθετος – Διχοτόμος", 55, 56, ""),
        "3.10": ("Σχέση εξωτερικής και απέναντι γωνίας", 59, 59, "εκτός η απόδειξη του θεωρήματος"), "3.11": ("Ανισοτικές σχέσεις πλευρών και γωνιών", 59, 60, "εκτός η απόδειξη του θεωρήματος"),
        "3.12": ("Τριγωνική ανισότητα", 60, 63, "εκτός η απόδειξη του θεωρήματος"), "3.14": ("Σχετικές θέσεις ευθείας και κύκλου", 66, 68, "εκτός η απόδειξη του θεωρήματος Ι"),
        "3.15": ("Εφαπτόμενα τμήματα", 68, 69, ""), "3.16": ("Σχετικές θέσεις δύο κύκλων", 69, 72, ""), "3.17": ("Απλές γεωμετρικές κατασκευές", 73, 75, ""),
        "3.18": ("Βασικές κατασκευές τριγώνων", 75, 78, ""), "4.1": ("Παράλληλες ευθείες: εισαγωγή", 80, 80, ""),
        "4.2": ("Τέμνουσα δύο ευθειών – Ευκλείδειο αίτημα", 80, 83, "εκτός οι αποδείξεις του Πορίσματος ΙΙ και των προτάσεων Ι–IV"),
        "4.4": ("Γωνίες με πλευρές παράλληλες", 84, 85, ""), "4.5": ("Αξιοσημείωτοι κύκλοι τριγώνου", 85, 87, "εκτός των αποδείξεων των θεωρημάτων"),
        "4.6": ("Άθροισμα γωνιών τριγώνου", 88, 89, ""), "4.8": ("Άθροισμα γωνιών κυρτού ν-γώνου", 90, 91, "εκτός η απόδειξη του πορίσματος")}
# solutions book is printed by groups of sections: group -> PDF pages
SOLS = {("2.16",): (9, 10), ("3.1", "3.2"): (17, 17), ("3.3", "3.4"): (18, 19), ("3.5", "3.6"): (20, 22), ("3.7",): (23, 23), ("3.10", "3.11", "3.12"): (26, 30),
        ("3.14", "3.15"): (31, 32), ("3.16",): (33, 33), ("3.17", "3.18"): (34, 35), ("4.1", "4.2", "4.4", "4.5"): (41, 44), ("4.6", "4.8"): (45, 48)}

def render(pdf, page, name):
    subprocess.run(["pdftoppm", "-f", str(page), "-l", str(page), "-r", "90", "-png", "-singlefile", pdf, f"{IMG}/{name}"], check=True)

def build():
    for p in sorted({p for _, a, b, _ in SECS.values() for p in range(a, b + 1)}): render(BOOK_PDF[0], p + OFFSET, f"g-{p}")
    for a, b in SOLS.values():
        for p in range(a, b + 1): render(SOL_PDF, p, f"gl-{p}")
    algebra.build_exams("/srv/llm/trapeza/geometria-2026", SECS, "g", "geometry_exams.json")

_titles = []
def closest(q):
    """section whose title is nearest to the question (embeddings of the titles only)"""
    def emb(texts): return [d["embedding"] for d in httpx.post("http://127.0.0.1:8081/v1/embeddings", json={"input": texts, "model": "bge-m3"}, timeout=120).json()["data"]]
    if not _titles: _titles.extend(zip(SECS, emb([t for t, *_ in SECS.values()])))
    v = emb([q])[0]; norm = lambda x: sum(i * i for i in x) ** .5
    return max((sum(a * b for a, b in zip(v, w)) / (norm(v) * norm(w)), sec) for sec, w in _titles)

def answer(q):
    """-> (text, sources, score, blocked), same shape as app.answer."""
    low = algebra.plain(q)
    def out(text, images=(), title=BOOK, score=1.0):
        return text, ([{"title": title, "date": "", "url": "", "images": list(images)}] if images else []), score, False
    ex = algebra.exam_answer(low, "geometry_exams.json", "Τράπεζα Θεμάτων (ΙΕΠ), Γεωμετρία Α΄ ΕΠΑΛ", "Γεωμετρία", "3.2")
    if ex: return ex
    if len(q) < 70 and re.search(r"\bυλη\b|ενοτητεσ|περιεχομενα", low):
        return out("Εξεταστέα ύλη Γεωμετρίας 2026-2027 (ΦΕΚ Β΄ 4607/2026):\n" + "\n".join(f"{k}. {v[0]}" + (f" ({v[3]})" if v[3] else "") for k, v in SECS.items())
                   + "\nΓράψε π.χ. «θεωρία 3.2», «λύσεις 3.2» ή «θέματα 3.2».")
    sm = re.search(r"(?<![\d.])([1-9])\s*[.,]\s*(\d{1,2})(?!\d)", low)
    want_sol = re.search(r"ασκ|λυσ|λυση", low)
    def section(sec, lead=""):
        title, a, b, note = SECS[sec]
        if want_sol:
            group = next(g for g in SOLS if sec in g); x, y = SOLS[group]
            return out(f"{lead}Λύσεις των ασκήσεων του βιβλίου για τις ενότητες {', '.join(group)}. Βρες τον αριθμό της άσκησης κάτω από την κατηγορία της (Εμπέδωσης, Αποδεικτικές κ.λπ.). Προσπάθησε πρώτα μόνος σου.",
                       [f"gl-{p}.png" for p in range(x, y + 1)], SOL)
        return out(f"{lead}§ {sec} {title} (σελ. βιβλίου {a}-{b})." + (f"\nΠροσοχή στην ύλη: {note}." if note else "") + f"\nΓια τις λύσεις γράψε «λύσεις {sec}».",
                   [f"g-{p}.png" for p in range(a, b + 1)])
    if sm:
        sec = f"{sm.group(1)}.{int(sm.group(2))}"
        return section(sec) if sec in SECS else out(f"Η παράγραφος {sec} δεν είναι στην εξεταστέα ύλη. Γράψε «ύλη» για να τις δεις.")
    cm = re.search(r"κεφ(?:αλαι\w*|\.)\s*(\d)", low)
    if cm:
        sel = [f"{k}. {v[0]}" for k, v in SECS.items() if k.startswith(cm.group(1) + ".")]
        return out(f"Κεφάλαιο {cm.group(1)}, στην ύλη:\n" + "\n".join(sel) if sel else f"Το κεφάλαιο {cm.group(1)} δεν είναι στην εξεταστέα ύλη (κεφάλαια 2, 3, 4).")
    score, sec = closest(q)
    if score < 0.55: return out("Στη Γεωμετρία δείχνω: την «ύλη», τη θεωρία (π.χ. «θεωρία 3.2»), τις λύσεις του βιβλίου (π.χ. «λύσεις 3.2») και τα θέματα της Τράπεζας (π.χ. «θέματα 3.2»).")
    t, src, _, b = section(sec, "Δεν γράφω δικές μου αποδείξεις· δες το βιβλίο. ")
    return t, src, score, b

if __name__ == "__main__" and sys.argv[1:] == ["build"]: build()
