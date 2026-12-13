"""Chemistry, Modern Greek and English of Α' ΕΠΑΛ. Fixed sentences, book page images and question bank items; the model writes nothing.
  python courses.py build   -> book page images, item images, static/<name>_exams.json"""
import re, sys, subprocess
import algebra

IMG = "/srv/llm/rag/static/lyseis"; BOOKS = "/srv/llm/books"; T = "/srv/llm/trapeza"
CHEM = {"1.1": ("Με τι ασχολείται η Χημεία", 12, 13), "1.2": ("Γνωρίσματα της ύλης: μάζα, όγκος, πυκνότητα", 14, 18),
        "1.3": ("Δομικά σωματίδια της ύλης, ατομικός και μαζικός αριθμός, ισότοπα", 19, 23), "1.5": ("Διαλύματα και περιεκτικότητες διαλυμάτων", 27, 35),
        "2.1": ("Ηλεκτρονική δομή των ατόμων", 53, 55), "2.2": ("Περιοδικός Πίνακας", 56, 60), "2.3": ("Χημικός δεσμός: ιοντικός και ομοιοπολικός", 61, 70),
        "2.4": ("Γλώσσα της Χημείας: αριθμός οξείδωσης, χημικοί τύποι, ονοματολογία", 71, 78), "3.5": ("Χημικές αντιδράσεις", 104, 113)}
CHEM_NOTE = {"1.5": "μόνο η υποενότητα «Διαλύματα – Περιεκτικότητες διαλυμάτων»",
             "3.5": "μόνο ο συμβολισμός, το πότε γίνεται μια αντίδραση και τα είδη (συντελεστές και χαρακτηρισμός, όχι εύρεση προϊόντων)"}
CHEM_QUESTIONS = {"1": (37, 49), "2": (79, 90), "3": (121, 133)}; CHEM_SOLUTIONS = {"1": (6, 12), "2": (13, 21), "3": (22, 29)}
GREEK = {"1": ("Βιώματα, εμπειρίες, ενδιαφέροντα των εφήβων", 10, 53), "2": ("Γνωριμία με τον κόσμο της επιστήμης και της τεχνολογίας", 54, 83),
         "3": ("Ο άνθρωπος και η φύση", 84, 103), "4": ("Ταξίδια", 104, 127), "5": ("Όψεις της σύγχρονης ενημέρωσης", 128, 151), "6": ("Πέρα από τα σύνορα", 152, 178)}
ENGLISH = {"1": ("Back to school", 13, 32), "2": ("Holiday memories", 33, 51), "3": ("Say it with words", 52, 69), "4": ("Eat well! Feel good!", 70, 89),
           "6": ("Getting around and shopping", 99, 115), "7": ("Art and graffiti", 116, 133)}
COURSES = {
    "xm": {"name": "Χημεία", "secs": CHEM, "pdf": f"{BOOKS}/chimeia-a-lykeiou/Chimeia-Mathiti.pdf", "img": "xb", "offset": 9, "items": "c", "folder": f"{T}/ximeia-2026",
           "list": "chemistry_exams.json", "book": "Χημεία Α΄ Λυκείου", "secof": lambda t: (m := re.match(r"(\d\.\d)", t)) and m.group(1)},
    "ne": {"name": "Νέα Ελληνικά", "secs": GREEK, "pdf": f"{BOOKS}/nea-ellinika-a-epal/Nea-Ellinika.pdf", "img": "nb", "offset": 1, "items": "n", "folder": f"{T}/nea-ellinika-2026",
           "list": "greek_exams.json", "book": "Νέα Ελληνικά Α΄ ΕΠΑΛ", "secof": lambda t: (m := re.match(r"(\d)η Ενότητα", t)) and m.group(1), "unit": "ενότητας"},
    "ag": {"name": "Αγγλικά", "secs": ENGLISH, "pdf": f"{BOOKS}/agglika-a-epal/Agglika.pdf", "img": "ab", "offset": 15, "items": "a", "folder": f"{T}/agglika-2026",
           "list": "english_exams.json", "book": "Γενικά Αγγλικά Α΄ ΕΠΑΛ", "secof": lambda t: (m := re.match(r"Unit (\d)", t)) and m.group(1), "unit": "unit"}}
FIRST = 8                                                   # unit pages shown at once; more with «σελίδα N»

def render(pdf, page, name):
    subprocess.run(["pdftoppm", "-f", str(page), "-l", str(page), "-r", "90", "-png", "-singlefile", pdf, f"{IMG}/{name}"], check=True)

def build():
    for code, c in COURSES.items():
        pages = {p for v in c["secs"].values() for p in range(v[1], v[2] + 1)}
        if code == "xm": pages |= {p for a, b in CHEM_QUESTIONS.values() for p in range(a, b + 1)}
        for p in sorted(pages): render(c["pdf"], p, f"{c['img']}-{p}")
        print(code, "book pages", len(pages))
        algebra.build_exams(c["folder"], c["secs"], c["items"], c["list"], c["secof"])
    for a, b in CHEM_SOLUTIONS.values():
        for p in range(a, b + 1): render(f"{BOOKS}/chimeia-a-lykeiou-lyseis/Chimeia-Lyseis.pdf", p, f"xl-{p}")

def answer(q, code):
    """-> (text, sources, score, blocked), same shape as app.answer."""
    c = COURSES[code]; secs = c["secs"]; unit = c.get("unit"); low = algebra.plain(q)
    def out(text, images=(), title=c["book"]):
        return text, ([{"title": title, "date": "", "url": "", "images": list(images)}] if images else []), 1.0, False
    ex = algebra.exam_answer(low, c["list"], f"Τράπεζα Θεμάτων (ΙΕΠ), {c['name']} Α΄ ΕΠΑΛ", c["name"], "1.5", unit)
    if ex: return ex
    example = f"«{'unit' if code == 'ag' else 'ενότητα'} 3»" if unit else "«θεωρία 1.5», «ασκήσεις κεφαλαίου 1», «λύσεις κεφαλαίου 1»"
    themes = f"«θέματα {unit} 3»" if unit else "«θέματα 1.5»"
    hint = f"Γράψε «ύλη», {example} ή {themes}."
    def listing():
        head = f"Εξεταστέα ύλη {c['name']} 2026-2027 (ΦΕΚ Β΄ 4607/2026):\n" + "\n".join(f"{k}. {v[0]}" for k, v in secs.items())
        if code == "ne": head = "Στα Νέα Ελληνικά εξετάζονται δραστηριότητες πάνω σε κείμενα των θεματικών ενοτήτων του βιβλίου (ΦΕΚ Β΄ 4607/2026):\n" + "\n".join(f"{k}. {v[0]}" for k, v in secs.items())
        if code == "ag": head += "\nΔεν εξετάζεται η κατανόηση προφορικού λόγου."
        return out(head + "\n" + hint)
    if len(q) < 70 and re.search(r"\bυλη\b|περιεχομενα|syllabus", low) or re.fullmatch(r"\W*(ενοτητεσ|units)\W*", low): return listing()
    pm = re.search(r"σελ(?:ιδα|\.)?\s*(\d{1,3})", low)
    if pm and unit:
        p = int(pm.group(1)) + c["offset"]                    # asked by the printed number
        if not any(v[1] <= p <= v[2] for v in secs.values()): return out(f"Η σελίδα {pm.group(1)} δεν είναι σε ενότητα της ύλης.")
        return out(f"Σελίδα {pm.group(1)} του βιβλίου.", [f"{c['img']}-{x}.png" for x in (p, p + 1) if any(v[1] <= x <= v[2] for v in secs.values())])
    if unit:
        um = re.search(r"(?:unit|ενοτητ\w*)\s*(\d)", low) or re.search(r"(\d)\s*η?\s*ενοτητ", low)
        if not um: return out(hint)
        if um.group(1) not in secs: return out(f"Η ενότητα {um.group(1)} δεν είναι στην εξεταστέα ύλη. " + hint)
        t, a, b = secs[um.group(1)]
        more = f" Δείχνω τις πρώτες {FIRST} σελίδες· για τις υπόλοιπες γράψε π.χ. «σελίδα {a - c['offset'] + FIRST}»." if b - a + 1 > FIRST else ""
        return out(f"Ενότητα {um.group(1)}: {t} (σελ. βιβλίου {a - c['offset']}-{b - c['offset']}).{more}", [f"{c['img']}-{p}.png" for p in range(a, min(b, a + FIRST - 1) + 1)])
    # chemistry
    cm = re.search(r"κεφ(?:αλαι\w*|\.)\s*(\d)", low)
    sm = re.search(r"(?<![\d.])([1-5])\s*\.\s*(\d)(?!\d)", low)
    if re.search(r"ασκ|λυσ|ερωτησ|προβλημ", low):
        ch = cm.group(1) if cm else (sm.group(1) if sm else None)
        if ch not in CHEM_QUESTIONS: return out("Γράψε και το κεφάλαιο (1, 2 ή 3), π.χ. «λύσεις κεφαλαίου 1».")
        if re.search(r"λυσ|απαντ", low):
            a, b = CHEM_SOLUTIONS[ch]
            return out(f"Λύσεις των ασκήσεων του κεφαλαίου {ch} από το επίσημο βιβλίο λύσεων. Βρες τον αριθμό της άσκησης. Κάποιες αφορούν ενότητες εκτός ύλης.",
                       [f"xl-{p}.png" for p in range(a, b + 1)], "Χημεία Α΄ Λυκείου, Λύσεις των ασκήσεων (επίσημο βιβλίο)")
        a, b = CHEM_QUESTIONS[ch]
        return out(f"Ερωτήσεις και ασκήσεις του βιβλίου, κεφάλαιο {ch}. Για τις λύσεις γράψε «λύσεις κεφαλαίου {ch}».", [f"xb-{p}.png" for p in range(a, b + 1)])
    if sm:
        k = f"{sm.group(1)}.{sm.group(2)}"
        if k not in secs: return out(f"Η παράγραφος {k} δεν είναι στην εξεταστέα ύλη. " + hint)
        t, a, b = secs[k]
        return out(f"§ {k} {t} (σελ. βιβλίου {a - c['offset']}-{b - c['offset']})." + (f"\nΠροσοχή στην ύλη: {CHEM_NOTE[k]}." if k in CHEM_NOTE else ""),
                   [f"xb-{p}.png" for p in range(a, b + 1)])
    if cm:
        sel = [f"{k}. {v[0]}" for k, v in secs.items() if k.startswith(cm.group(1) + ".")]
        return out(f"Κεφάλαιο {cm.group(1)}, στην ύλη:\n" + "\n".join(sel) if sel else f"Το κεφάλαιο {cm.group(1)} δεν είναι στην εξεταστέα ύλη. " + hint)
    for k, v in secs.items():                                # a topic word from the title
        words = [w[:6] for w in re.findall(r"\w{6,}", algebra.plain(v[0]))]
        if any(w in low for w in words): return answer(f"θεωρία {k}", code)
    return out("Στη Χημεία δεν γράφω δικές μου εξηγήσεις. " + hint)

if __name__ == "__main__" and sys.argv[1:] == ["build"]: build()
