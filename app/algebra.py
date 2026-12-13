"""Algebra Α' course: syllabus of ΦΕΚ Β΄ 4607/2026, official solutions and book pages (existing code), question bank items.
  python algebra.py exams   -> static/algebra_exams.json + static/lyseis/m<code>-*.png   (needs the items in TRAPEZA)"""
import os, re, sys, glob, json, subprocess, unicodedata
from history import IEP_NOTE

ROOT = "/srv/llm/rag/static"; IMG = ROOT + "/lyseis"
TRAPEZA = "/srv/llm/trapeza/algebra-2026"
EXAM_SRC = "Τράπεζα Θεμάτων (ΙΕΠ), Άλγεβρα Α΄ ΕΠΑΛ"
SECS = {"Ε.2": "Σύνολα", "2.1": "Οι πράξεις και οι ιδιότητές τους", "2.2": "Διάταξη πραγματικών αριθμών", "2.3": "Απόλυτη τιμή",
        "2.4": "Ρίζες πραγματικών αριθμών", "3.1": "Εξισώσεις 1ου βαθμού", "3.2": "Η εξίσωση x^ν = α", "3.3": "Εξισώσεις 2ου βαθμού",
        "4.1": "Ανισώσεις 1ου βαθμού", "4.2": "Ανισώσεις 2ου βαθμού", "5.1": "Ακολουθίες", "5.2": "Αριθμητική πρόοδος", "5.3": "Γεωμετρική πρόοδος",
        "6.1": "Η έννοια της συνάρτησης", "6.2": "Γραφική παράσταση συνάρτησης", "6.3": "Η συνάρτηση f(x) = αx + β"}
LIMITS = {"2.2": "εκτός η απόδειξη της ιδιότητας 4", "2.4": "εκτός οι ιδιότητες 3 και 4", "3.3": "χωρίς τις αποδείξεις", "4.2": "χωρίς τις αποδείξεις",
          "5.2": "εκτός η απόδειξη του αθροίσματος", "5.3": "εκτός η απόδειξη του αθροίσματος", "6.2": "χωρίς την απόσταση σημείων"}

def plain(s): return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if not unicodedata.combining(c)).replace("ς", "σ")

def num(sec): return tuple(int(x) for x in sec.split("."))

def build_exams(TRAPEZA=TRAPEZA, SECS=SECS, prefix="m", listfile="algebra_exams.json", secof=None):
    items = json.load(open(f"{TRAPEZA}/items.json", encoding="utf-8"))
    ready = []
    for it in items:
        keys = [(secof or (lambda t: (m := re.match(r"(\d\.\d{1,2})", t)) and m.group(1)))(t) for t in it["tags"]]
        if keys and all(k in SECS for k in keys) and os.path.isfile(f"{TRAPEZA}/{it['id']}.pdf"):     # a few items have no published answer
            ready.append((sorted(set(keys), key=num), it["theme"], it["id"]))
    for old in glob.glob(f"{IMG}/{prefix}[0-9][0-9][0-9][0-9][0-9]-*.png"): os.remove(old)
    out = []
    for secs, theme, code in sorted(ready, key=lambda r: (num(r[0][-1]), r[1], r[2])):
        imgs = {}
        for kind, src in (("q", f"{TRAPEZA}/{code}.pdf"), ("a", f"{TRAPEZA}/{code}_SOLUTION.pdf")):
            imgs[kind] = []
            if not os.path.isfile(src): continue
            subprocess.run(["pdftoppm", "-r", "90", "-png", src, f"{IMG}/{prefix}{code}-{kind}"], check=True)
            for i, p in enumerate(sorted(glob.glob(f"{IMG}/{prefix}{code}-{kind}-*.png")), 1):
                name = f"{prefix}{code}-{kind}{i}.png"; os.replace(p, f"{IMG}/{name}"); imgs[kind].append(name)
        out.append({"code": code, "theme": theme, "secs": secs, "q": imgs["q"], "a": imgs["a"]})
    json.dump(out, open(f"{ROOT}/{listfile}", "w", encoding="utf-8"), ensure_ascii=False)
    print("items", len(out), "of", len(items), "most pages", max((len(e[k]) for e in out for k in "qa"), default=0))

def exam_answer(low, listfile="algebra_exams.json", title=EXAM_SRC, subject="Άλγεβρα", example="3.3", unit=None):
    """«θέματα», «θέματα 3.3», «θέμα 7», «λύση θέμα 7»; None if the question is not about the bank"""
    one = re.search(r"(?:θεμα(?:τοσ)?)\s*(?:νο\.?\s*)?(\d{1,5})(?!\d|\.\d)", low)
    many = len(low) < 70 and re.search(r"\bθεματα\b|τραπεζα θεματων|διαγωνισμα", low)
    if not one and not many: return None
    def out(text, images=()):
        if images: text += "\n\n" + IEP_NOTE
        return text, ([{"title": title, "date": "", "url": "", "images": list(images)}] if images else []), 1.0, False
    try: exams = json.load(open(f"{ROOT}/{listfile}", encoding="utf-8"))
    except OSError: return out(f"Τα θέματα της Τράπεζας σε αυτό το μάθημα ({subject}) δεν έχουν προστεθεί ακόμη.")
    if one:
        n = int(one.group(1))
        i = n if 1 <= n <= len(exams) else next((k for k, e in enumerate(exams, 1) if e["code"] == one.group(1)), None)
        if not i: return out(f"Τα θέματα είναι αριθμημένα 1 έως {len(exams)}.")
        e = exams[i - 1]; head = f"Θέμα {i} (κωδ. {e['code']}, {e['theme']}ο θέμα, ενότητες {', '.join(e['secs'])})"
        if re.search(r"λυσ|απαντ", low):
            return out(f"{head}: η ενδεικτική λύση της Τράπεζας.", e["a"]) if e["a"] else out(f"{head}: η Τράπεζα δεν έχει δημοσιεύσει απάντηση γι' αυτό το θέμα.")
        return out(f"{head}. Λύσε το πρώτα μόνος σου και μετά γράψε «λύση θέμα {i}».", e["q"])
    sm = re.search(r"(?<!\d)([1-6])\s*\.\s*(\d{1,2})(?!\d)", low)
    cm = re.search(r"κεφ(?:αλαι\w*|\.)\s*(\d)", low)
    um = unit and (re.search(r"(?:unit|ενοτητ\w*)\s*(\d)", low) or re.search(r"(\d)\s*η?\s*ενοτητ", low))
    if um:
        sm = cm = None
    elif unit:
        return out(f"Υπάρχουν {len(exams)} θέματα της Τράπεζας. Γράψε π.χ. «θέματα {unit} 3», και μετά «θέμα 1» ή «λύση θέμα 1».")
    if not sm and not cm and not um:
        return out(f"Υπάρχουν {len(exams)} θέματα της Τράπεζας στην ύλη. Γράψε π.χ. «θέματα {example}» ή «θέματα κεφαλαίου {example[0]}», και μετά «θέμα 1» ή «λύση θέμα 1».")
    want = um.group(1) if um else (f"{sm.group(1)}.{sm.group(2)}" if sm else None)
    sel = [(i, e) for i, e in enumerate(exams, 1) if (want in e["secs"] if want else any(s.startswith(cm.group(1) + ".") for s in e["secs"]))]
    where = f"την ενότητα {want}" if want else f"το κεφάλαιο {cm.group(1)}"
    if not sel: return out(f"Δεν υπάρχουν θέματα της Τράπεζας για {where}.")
    by = {t: [str(i) for i, e in sel if e["theme"] == t] for t in sorted({e["theme"] for _, e in sel})}
    return out(f"Θέματα για {where}:\n" + "\n".join(f"{t}ο θέμα: {', '.join(v)}" for t, v in by.items()) + "\nΓράψε «θέμα» και τον αριθμό.")

def answer(q, exercise_solution, theory, solve_or_decline):
    """-> (text, sources, score, blocked). The three helpers are the existing algebra ones; no free model answers here."""
    low = plain(q)
    def say(t): return t, [], 1.0, False
    ex = exam_answer(low)
    if ex: return ex
    if len(q) < 70 and re.search(r"\bυλη\b|ενοτητεσ|περιεχομενα", low):
        return say("Εξεταστέα ύλη Άλγεβρας 2026-2027 (ΦΕΚ Β΄ 4607/2026):\n" + "\n".join(f"{k}. {v}" + (f" ({LIMITS[k]})" if k in LIMITS else "") for k, v in SECS.items())
                   + "\nΓράψε π.χ. «θεωρία 3.3», «άσκηση 3 της 3.1» ή «θέματα 3.3».")
    sm = re.search(r"(?<![\d.])([1-9])\s*[.,]\s*([1-9])(?!\d)", low)
    outside = f"\nΠροσοχή: η παράγραφος {sm.group(1)}.{sm.group(2)} δεν είναι στην εξεταστέα ύλη." if sm and f"{sm.group(1)}.{sm.group(2)}" not in SECS else ""
    s = exercise_solution(q + " άλγεβρας")
    if s: return s[0] + outside, s[1], s[2], s[3]
    th = theory(q + " άλγεβρας") or (theory(f"παράγραφος {sm.group(1)}.{sm.group(2)} άλγεβρας") if sm and not re.search(r"=|x\s*\^|x²", low) else None)
    if th: return th[0] + outside, ([{"title": "Άλγεβρα και Στοιχεία Πιθανοτήτων Α΄ Λυκείου (σχολικό βιβλίο)", "date": "", "url": "", "images": th[1]}] if th[1] else []), 1.0, False
    mt = solve_or_decline(q)
    if mt: return say(mt)
    return say("Στην Άλγεβρα δείχνω: την «ύλη», τη θεωρία (π.χ. «θεωρία 3.3»), τις λύσεις του βιβλίου (π.χ. «άσκηση 3 της 3.1») και τα θέματα της Τράπεζας (π.χ. «θέματα 3.3»).")

if __name__ == "__main__" and sys.argv[1:] == ["exams"]: build_exams()
