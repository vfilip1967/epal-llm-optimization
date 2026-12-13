"""Lesson-plan test for one book section (local model only, nothing leaves the server).
  python lesson_test.py SECTION.txt "Τίτλος ενότητας" OUT_PREFIX [--wait]   generate a plan from the section text, then check it
  python lesson_test.py --check PLAN.txt SECTION.txt                        only check an existing plan
  python lesson_test.py --selftest                                          test the checker on made-up text
Checks (by code, not by the model): (1) every 'a × b = c' style calculation is recomputed; (2) numbers in the plan that do not occur in the book section are listed;
(3) formulas of the form 'X = ...' are listed so a teacher can compare them with the book (text extraction loses fractions)."""
import re, sys, json, time, urllib.request
CHAT = "http://127.0.0.1:8082"
NUM = r"-?\d+(?:[.,]\d+)?"
U = r"[^\d\s=×*/:÷·+\-()\[\]]{0,4}"     # optional unit (V, A, Ω, kW ...)
CALC = re.compile(rf"({NUM})\s*{U}\s*([×x*/:÷·])\s*({NUM})\s*{U}\s*=\s*\**\s*({NUM})")
def f(s): return float(s.replace(",", "."))
def check_calcs(text):
    ok, bad = 0, []
    for m in CALC.finditer(text):
        a, op, b, c = f(m.group(1)), m.group(2), f(m.group(3)), f(m.group(4))
        if op in "/:÷" and b == 0: continue
        v = a * b if op in "×x*·" else a / b
        if abs(v - c) <= max(0.011 * abs(v), 0.006): ok += 1
        else: bad.append((m.group(0), round(v, 4)))
    return ok, bad
def numbers(text): return {n.replace(",", ".").rstrip("0").rstrip(".") if "." in n.replace(",", ".") else n for n in re.findall(r"\d+(?:[.,]\d+)?", text)}
def check(plan, src):
    ok, bad = check_calcs(plan)
    extra = sorted(numbers(plan) - numbers(src), key=lambda x: float(x))
    forms = sorted(set(re.findall(r"\b[A-Za-zΑ-Ω]{1,3}\s*=\s*[A-Za-zΑ-Ω0-9 ×/·()+\-]{1,30}", plan)))[:25]
    print(f"calculations checked: {ok + len(bad)}  correct: {ok}  WRONG: {len(bad)}")
    for b in bad: print("   WRONG:", b[0], "-> should be", b[1])
    print(f"numbers in the plan that are NOT in the book section ({len(extra)}): {extra[:40]}")
    print("formulas for the teacher to compare with the book:"); [print("   ", x) for x in forms]
    return len(bad)
def generate(src, title):
    sysmsg = ("Είσαι βοηθός εκπαιδευτικού ΕΠΑΛ. Φτιάχνεις σχέδιο μαθήματος ΜΟΝΟ από το κείμενο του βιβλίου που δίνεται. "
              "Μην προσθέτεις τύπους, αριθμούς ή ορισμούς που δεν υπάρχουν στο κείμενο. Αν κάτι λείπει, γράψε «(να συμπληρωθεί από τον εκπαιδευτικό)». Απάντησε στα ελληνικά.")
    user = (f"ΚΕΙΜΕΝΟ ΒΙΒΛΙΟΥ ({title}):\n{src}\n\nΦτιάξε σχέδιο μαθήματος 45 λεπτών για την Α΄ ΕΠΑΛ με: 1) Στόχους, 2) Ροή μαθήματος με χρόνους, "
            "3) Τρεις ασκήσεις με λύση (με αριθμητικά δεδομένα από τα παραδείγματα του βιβλίου), 4) Ερώτηση ελέγχου κατανόησης.")
    req = urllib.request.Request(CHAT + "/v1/chat/completions", json.dumps({"messages": [{"role": "system", "content": sysmsg}, {"role": "user", "content": user}], "temperature": 0.2, "max_tokens": 1400}).encode(), {"Content-Type": "application/json"})
    t = time.time(); r = json.load(urllib.request.urlopen(req, timeout=400))
    return r["choices"][0]["message"]["content"], time.time() - t, r["usage"]
if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["--selftest"]:
        plan = "Άσκηση: U = R × I = 4 × 3 = 12 V. Με μονάδες: I = 12V / 0.02Ω = **600A**. Λάθος: U = 16A × 80Ω = **1380V**. Ι = U / R = 12 / 4 = 3 A. Λάθος: P = 220 × 10 = 2300 W. Άλλο: 220 : 10 = 22"
        n_bad = check(plan, "12 V 4 Ω 220 V 10 A"); assert n_bad == 2, n_bad; print("SELFTEST OK (2 wrong caught incl. one with units)"); sys.exit(0)
    if a[:1] == ["--check"]: sys.exit(1 if check(open(a[1], encoding="utf-8").read(), open(a[2], encoding="utf-8").read()) else 0)
    sec, title, out = a[0], a[1], a[2]
    if "--wait" in a:
        while True:
            try:
                if urllib.request.urlopen(CHAT + "/health", timeout=3).status == 200: break
            except Exception: pass
            time.sleep(20)
    src = open(sec, encoding="utf-8").read()
    plan, secs, usage = generate(src, title)
    open(out + ".plan.txt", "w", encoding="utf-8").write(plan)
    print(f"generated in {secs:.0f}s (prompt {usage['prompt_tokens']} tokens, output {usage['completion_tokens']})\n"); print(plan, "\n\n=== CHECK ==="); check(plan, src)
