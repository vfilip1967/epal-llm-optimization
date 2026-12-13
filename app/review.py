"""Helper of the /elegxos command: the person runs it, Claude proposes, the person approves.
  review.py list            open error reports (with the explanation and the book images concerned)
  review.py list --all      plus every explanation not yet checked
  review.py save CH N FILE  store the APPROVED text of an explanation; closes its reports
  review.py done ID         close a report that has been dealt with"""
import sys, json, psycopg
import explain
IMG = "/srv/llm/rag/static/lyseis/"; BY = "admin"                        # who approved (audit, closed reports)
CHECKER = "Claude Sonnet 5.5"        # who checked against the book (shown to students)

def images(ch, n):
    d = json.load(open("/srv/llm/rag/static/courses.json", encoding="utf-8"))
    return [IMG + f for i in d["sol"] if (i["ch"], i["kind"], i["n"]) == (ch, "a", n) for f in i["images"]]

def show(everything):
    with psycopg.connect("dbname=rag") as db:
        reps = db.execute("select id, ts::date, question, answer, wrong, correct from error_reports where status='new' or answer like 'Αρχές Ηλεκτρολογίας, κεφάλαιο %' order by id").fetchall()
        expl = db.execute("select ch, n, text, checked_by, checked_at, (select count(*) from error_reports where status='new') from explanations order by ch, n").fetchall()
    used = set()
    with psycopg.connect("dbname=rag") as db:
        when = dict(db.execute("select id, ts from error_reports").fetchall())
    for ch, n, text, by, at, _ in expl:
        hist = [r for r in reps if (r[3] or "").startswith(explain.header(ch, n))]
        used |= {r[0] for r in hist}
        mine = [r for r in hist if at is None or when[r[0]] > at]
        if not mine and not (everything and (not by or hist)): continue          # «όλα»: also re-check the ones once reported
        mine = mine or hist
        print(f"===== ΕΞΗΓΗΣΗ κεφ {ch} άσκηση {n} ({'ελεγμένη: ' + by if by else 'χωρίς έλεγχο'})")
        for r in mine: print(f"  ΑΝΑΦΟΡΑ #{r[0]} {r[1]}: {r[4]} | σωστό: {r[5] or '-'}")
        print("ΕΙΚΟΝΕΣ:", *images(ch, n)); print(text)
    for r in reps:
        if r[0] not in used:
            print(f"===== ΑΛΛΗ ΑΝΑΦΟΡΑ #{r[0]} {r[1]}\nΕρώτηση: {r[2]}\nΑπάντηση: {(r[3] or '')[:900]}\nΛάθος: {r[4]}\nΣωστό: {r[5] or '-'}")
    print(f"--- ανοιχτές αναφορές: {sum(1 for r in reps if r[0] not in used) + sum(1 for e in expl if any((r[3] or '').startswith(explain.header(e[0], e[1])) and (e[4] is None or when[r[0]] > e[4]) for r in reps))}, εξηγήσεις χωρίς έλεγχο: {sum(1 for e in expl if not e[3])}/{len(expl)}")

def audit(db, action, detail): db.execute("insert into admin_audit(username,action,detail) values(%s,%s,%s)", (BY, action, detail))

def save(ch, n, path):
    text = open(path, encoding="utf-8").read().strip()
    if not 20 <= len(text) <= 4000: sys.exit("το κείμενο πρέπει να είναι 20-4000 χαρακτήρες")
    with psycopg.connect("dbname=rag") as db:
        if not db.execute("update explanations set text=%s, checked_by=%s, checked_at=now() where ch=%s and n=%s", (text, CHECKER, ch, n)).rowcount: sys.exit("δεν υπάρχει τέτοια άσκηση")
        k = db.execute("update error_reports set status='done', handled_by=%s, handled_at=now() where status='new' and answer like %s", (BY, explain.header(ch, n) + "%")).rowcount
        audit(db, "explanation_checked", f"{ch}.{n}")
    print(f"αποθηκεύτηκε {ch}.{n}, έκλεισαν {k} αναφορές")

def done(i):
    with psycopg.connect("dbname=rag") as db:
        k = db.execute("update error_reports set status='done', handled_by=%s, handled_at=now() where id=%s and status='new'", (BY, i)).rowcount
        if k: audit(db, "report_done", str(i))
    print("έκλεισε" if k else "δεν βρέθηκε ανοιχτή αναφορά")

if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["list"]: show("--all" in a)
    elif a[:1] == ["save"] and len(a) == 4: save(int(a[1]), int(a[2]), a[3])
    elif a[:1] == ["done"] and len(a) == 2: done(int(a[1]))
    else: sys.exit(__doc__)
