"""Textbook theory shown as page IMAGES (the accessible-edition PDF has a broken text layer).
  python vivlio.py build  -> static/lyseis/v<sec>-<page>.png + static/vivlio.json"""
import re, sys, glob, json, subprocess, unicodedata, psycopg

ROOT = "/srv/llm/rag/static"
# volume -> [(section, first page, title)], end page of the volume's last section
VOL = {"1-78": ([("1.1", 30, "Δειγματικός χώρος – Ενδεχόμενα"), ("1.2", 47, "Έννοια της πιθανότητας"), ("2.1", 73, "Οι πράξεις και οι ιδιότητές τους"),
                 ("2.2", 89, "Διάταξη πραγματικών αριθμών"), ("2.3", 99, "Απόλυτη τιμή"), ("2.4", 110, "Ρίζες πραγματικών αριθμών")], 126),
       "79-144": ([("3.1", 11, "Εξισώσεις 1ου βαθμού"), ("3.2", 21, "Η εξίσωση x^ν = α"), ("3.3", 25, "Εξισώσεις 2ου βαθμού"), ("4.1", 45, "Ανισώσεις 1ου βαθμού"),
                   ("4.2", 52, "Ανισώσεις 2ου βαθμού"), ("4.3", 64, "Ανισώσεις γινόμενο και πηλίκο"), ("5.1", 74, "Ακολουθίες"), ("5.2", 81, "Αριθμητική πρόοδος"),
                   ("5.3", 93, "Γεωμετρική πρόοδος")], 106),
       "145-219": ([("6.1", 11, "Η έννοια της συνάρτησης"), ("6.2", 20, "Γραφική παράσταση συνάρτησης"), ("6.3", 30, "Η συνάρτηση f(x) = αx + β"),
                    ("6.4", 44, "Κατακόρυφη – οριζόντια μετατόπιση"), ("6.5", 54, "Μονοτονία, ακρότατα, συμμετρίες"), ("7.1", 78, "Μελέτη της f(x) = αx²"),
                    ("7.2", 89, "Μελέτη της f(x) = α/x"), ("7.3", 100, "Μελέτη της f(x) = αx² + βx + γ")], 146)}

def build():
    out = {}
    for vol, (secs, last) in VOL.items():
        pdf = glob.glob(f"/srv/llm/books/algebra-a-lykeiou/*__{vol}__*.pdf")[0]
        for i, (sec, start, title) in enumerate(secs):
            end = secs[i + 1][1] - 1 if i + 1 < len(secs) else last
            names = []
            for p in range(start, end + 1):
                name = f"v{sec.replace('.', '_')}-{p}"
                subprocess.run(["pdftoppm", "-f", str(p), "-l", str(p), "-r", "90", "-png", "-singlefile", pdf, f"{ROOT}/lyseis/{name}"], check=True)
                names.append(name + ".png")
            out[sec] = {"title": title, "images": names}
            print(sec, start, "-", end)
    json.dump(out, open(f"{ROOT}/vivlio.json", "w", encoding="utf-8"), ensure_ascii=False)

def theory(q):
    """'What does chapter/section X.Y of A' algebra say' -> (text, images) or None."""
    n = "".join(c for c in unicodedata.normalize("NFD", q.lower()) if not unicodedata.combining(c))
    if re.search(r"(σχεδιο|πλανο)\w*\W+(του\W+)?(μαθηματ|διδασκαλ)", n):       # lesson plans: only hand-checked ones
        m = re.search(r"(?<![\d.])([1-7])\s*[.,]\s*([1-9])(?![\d.])", n)
        try: plans = json.load(open(f"{ROOT}/sxedia.json", encoding="utf-8"))
        except Exception: return None
        try:
            with psycopg.connect("dbname=rag", connect_timeout=3) as db:
                for sec, text in db.execute("select sec, text from lesson_plans where status='approved' order by approved_at"): plans[sec] = text
        except Exception: pass
        if m and f"{m.group(1)}.{m.group(2)}" in plans and not re.search(r"γεωμετρ|φυσικη|[βγ]\W{0,2}(λυκ|ταξη)", n):
            return plans[f"{m.group(1)}.{m.group(2)}"], []
        return ("Ελεγμένο σχέδιο μαθήματος υπάρχει προς το παρόν μόνο για: " + ", ".join(f"Άλγεβρα Α΄ § {k}" for k in plans) + "."), []
    if re.search(r"ασκ|υλη|εξετα|θεματ|σοσ|ωρ(ες|εσ)\b", n): return None
    if re.search(r"γεωμετρ|φυσικη|χημει|ηλεκτρ|οικονομ|πληροφορικ|προγραμματισ|νεοελλ|ιστορι|[βγ]\W{0,2}(λυκ|ταξη)", n): return None
    if re.search(r"=|x\s*\^|x²|\d\s*[xχ]", q.lower()): return None          # a concrete equation: the solver's job
    topic = None
    if re.search(r"πως|τι λε|τι ειναι|εξηγ|θεωρια|βιβλιο|τυπο|λυνο|επιλυ|διακριν|vieta", n) and not re.search(r"ανισωσ|συστημα|συναρτησ", n):
        if re.search(r"(β|2|δευτερ\w*)\W{0,3}(ου\W*)?βαθμ|δευτεροβαθμ|διακρινουσ|vieta|βιετα", n): topic = "3.3"
        elif re.search(r"(εξισωσ\w*)\W+(του\W+)?(α|1|πρωτ\w*)\W{0,3}(ου\W*)?βαθμ|πρωτοβαθμ", n): topic = "3.1"
    sm = re.search(r"(?<![\d.])([1-7])\s*[.,]\s*([1-9])(?![\d.])", n)
    cm = re.search(r"κεφαλαι\w*\s*([1-7])(?![\d.,])|([1-7])\s*ο?\s*κεφαλαι", n)
    if not topic and not (re.search(r"αλγεβρ|§", n) and (sm or cm)) and not (sm and re.search(r"κεφαλαι|παραγραφ|ενοτητ", n)): return None
    try: book = json.load(open(f"{ROOT}/vivlio.json", encoding="utf-8"))
    except Exception: return None
    if sm or topic:
        sec = f"{sm.group(1)}.{sm.group(2)}" if sm else topic
        if sec not in book: return f"Δεν υπάρχει παράγραφος {sec} στην Άλγεβρα Α΄ Λυκείου.", []
        e = book[sec]
        try: summary = json.load(open(f"{ROOT}/perilipseis.json", encoding="utf-8")).get(sec)
        except Exception: summary = None
        if summary:                                            # written and checked against the pages, never by the model
            return (f"Άλγεβρα Α΄ Λυκείου, § {sec} (περίληψη του σχολικού βιβλίου)\n\n{summary}"
                    f"\n\nΑκολουθούν οι σελίδες του βιβλίου. Για λυμένη άσκηση γράψε π.χ. «άσκηση 1 της {sec}».", e["images"])
        return (f"Άλγεβρα Α΄ Λυκείου, § {sec} «{e['title']}». Ακολουθούν οι {len(e['images'])} σελίδες του σχολικού βιβλίου."
                f"\nΓια λυμένη άσκηση γράψε π.χ. «άσκηση 1 της {sec}».", e["images"])
    ch = cm.group(1) or cm.group(2)
    lst = "\n".join(f"- {s} {e['title']}" for s, e in book.items() if s.startswith(ch + "."))
    return f"Το κεφάλαιο {ch} της Άλγεβρας Α΄ Λυκείου έχει τις παραγράφους:\n{lst}\nΓράψε π.χ. «παράγραφος {ch}.1 άλγεβρας» για να δεις τις σελίδες.", []

if __name__ == "__main__" and sys.argv[1:] == ["build"]: build()
