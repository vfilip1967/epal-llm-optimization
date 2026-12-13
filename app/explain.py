"""Explanations of the numerical electrology exercises, written ONCE by the local model from the text of the official solution.
  python explain.py build   (keeps the ones a teacher has checked)"""
import re, sys, subprocess, psycopg
import course

SYS = ("Είσαι καθηγητής ηλεκτρολογίας σε ΕΠΑΛ. Εξήγησε στον μαθητή, με απλά και σωστά ελληνικά, χωρίς markdown, τη λύση που σου δίνεται από το βιβλίο: τι ζητάει η άσκηση, "
       "ποιον τύπο χρησιμοποιούμε σε κάθε βήμα και γιατί. Χρησιμοποίησε ΑΚΡΙΒΩΣ τους αριθμούς, τους τύπους και τα αποτελέσματα του βιβλίου και μην κάνεις δικούς σου υπολογισμούς. "
       "Μην ονομάζεις νόμους ή αρχές που δεν αναφέρει η λύση. Τα N (νιούτον) μετρούν δύναμη ή βάρος, όχι μάζα. Έως 8 σύντομες προτάσεις.")

def texts():
    """{(ch, n): text of the official solution}, cut at the same places as its images"""
    seen, orig = {}, course.png
    def fake(src, page, name, dpi=90, crop=None):
        seen[name + ".png"] = (src, page, dpi, crop); return name + ".png"
    course.png = fake
    try: items = course.solutions()
    finally: course.png = orig
    out = {}
    for e in (i for i in items if i["kind"] == "a"):
        parts = []
        for f in e["images"]:
            src, page, dpi, (y, h, w) = seen[f]; k = 72 / dpi
            parts.append(subprocess.run(["pdftotext", "-f", str(page), "-l", str(page), "-layout", "-x", "0", "-y", str(int(y * k)), "-W", str(int(w * k)), "-H", str(int(h * k)), src, "-"],
                                        capture_output=True, text=True).stdout)
        out[(e["ch"], e["n"])] = re.sub(r"[ \t]+", " ", "\n".join(parts)).strip()
    return out

def build():
    import app
    for (ch, n), t in texts().items():
        with psycopg.connect("dbname=rag") as db:
            if db.execute("select 1 from explanations where ch=%s and n=%s and checked_by is not null", (ch, n)).fetchone(): continue
        x = app.chat([{"role": "system", "content": SYS}, {"role": "user", "content": "ΛΥΣΗ ΑΠΟ ΤΟ ΒΙΒΛΙΟ:\n" + t[:5000]}], 800)
        with psycopg.connect("dbname=rag") as db:
            db.execute("insert into explanations(ch,n,text) values(%s,%s,%s) on conflict (ch,n) do update set text=excluded.text, created=now()", (ch, n, x))
        print(f"===== {ch}.{n} (πηγή {len(t)} χαρ.)\n{x}", flush=True)

def header(ch, n): return f"Αρχές Ηλεκτρολογίας, κεφάλαιο {ch}, άσκηση {n}."

def shown(ch, n):
    """text to put above the solution image, or None"""
    with psycopg.connect("dbname=rag", connect_timeout=3) as db:
        r = db.execute("select text, checked_by, checked_at from explanations where ch=%s and n=%s", (ch, n)).fetchone()
        if not r: return None
        open_reports = db.execute("select count(*) from error_reports where answer like %s and (%s::timestamptz is null or ts > %s)", (header(ch, n) + "%", r[2], r[2])).fetchone()[0]
    text, checked, _ = r
    head = (f"Εξήγηση (ελεγμένη από {checked}· σωστή είναι πάντα η εικόνα από το βιβλίο):" if checked.startswith("Claude") else "Εξήγηση (ελεγμένη από καθηγητή):") if checked else "Αυτόματη εξήγηση (μπορεί να έχει λάθη· σωστή είναι πάντα η εικόνα από το βιβλίο):"
    warn = "⚠ ΠΡΟΣΟΧΗ: έχει αναφερθεί πιθανό λάθος σε αυτή την εξήγηση και δεν έχει ελεγχθεί ακόμη.\n\n" if open_reports else ""
    return f"{warn}{head}\n{text}"

if __name__ == "__main__" and sys.argv[1:] == ["build"]: build()
