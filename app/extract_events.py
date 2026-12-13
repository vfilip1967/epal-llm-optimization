"""Extract structured 'events' (trips, hostings, meetings) from school articles with the local LLM. Results go to table events with status='pending' for human review."""
import sys, re, json, httpx, psycopg, unicodedata
def norm(t):
    t = "".join(c for c in unicodedata.normalize("NFD", (t or "").lower()) if unicodedata.category(c) != "Mn"); return t.replace("ς", "σ")
sys.path.insert(0, "/srv/llm/rag")
CHAT = "http://127.0.0.1:8082"
COUNTRIES = {"Ισπανία": ["ισπανι"], "Ιταλία": ["ιταλι"], "Γερμανία": ["γερμανι"], "Γαλλία": ["γαλλι"], "Πορτογαλία": ["πορτογαλι"], "Κύπρος": ["κυπρ"], "Ρουμανία": ["ρουμανι"],
    "Πολωνία": ["πολωνι"], "Τουρκία": ["τουρκι"], "Κροατία": ["κροατι"], "Σλοβενία": ["σλοβενι"], "Φινλανδία": ["φινλανδ"], "Βουλγαρία": ["βουλγαρι"], "Ουγγαρία": ["ουγγαρι"],
    "Λιθουανία": ["λιθουανι"], "Λετονία": ["λετονι"], "Εσθονία": ["εσθονι"], "Μάλτα": ["μαλτα", "μαλτη"], "Αυστρία": ["αυστρι"], "Βέλγιο": ["βελγι"], "Ολλανδία": ["ολλανδ"], "Δανία": ["δανι"],
    "Σουηδία": ["σουηδι"], "Νορβηγία": ["νορβηγι"], "Ιρλανδία": ["ιρλανδ"], "Τσεχία": ["τσεχι"], "Σλοβακία": ["σλοβακι"], "Σερβία": ["σερβι"], "Αλβανία": ["αλβανι"], "Βόρεια Μακεδονία": ["βορεια μακεδονι"],
    "Βρετανία": ["βρετανι", "αγγλι", "ηνωμενο βασιλειο"], "ΗΠΑ": ["ηπα", "η.π.α", "αμερικ"], "Ελβετία": ["ελβετι"], "Λουξεμβούργο": ["λουξεμβουργ"], "Ισλανδία": ["ισλανδ"], "Ιορδανία": ["ιορδανι"], "Αίγυπτος": ["αιγυπτ"]}
KINDS = ["trip_abroad_students", "trip_abroad_staff", "foreign_visitors_hosted"]
SCHEMA = {"type": "object", "properties": {"events": {"type": "array", "items": {"type": "object", "properties": {
    "kind": {"type": "string", "enum": KINDS}, "country": {"type": "string"}, "city": {"type": "string"}, "partner": {"type": "string"},
    "start_date": {"type": "string"}, "end_date": {"type": "string"}, "program": {"type": "string"}, "evidence": {"type": "string"}},
    "required": ["kind", "country", "city", "partner", "start_date", "end_date", "program", "evidence"]}}}, "required": ["events"]}
SYS = ("Εξάγεις γεγονότα από άρθρα του 1ου ΕΠΑΛ Ηρακλείου. Καταχώρισε ΜΟΝΟ: (α) trip_abroad_students: μαθητές του 1ου ΕΠΑΛ ταξίδεψαν ΕΚΤΟΣ ΕΛΛΑΔΑΣ (π.χ. Erasmus+), "
       "(β) trip_abroad_staff: εκπαιδευτικοί του σχολείου ταξίδεψαν εκτός Ελλάδας, (γ) foreign_visitors_hosted: μαθητές ή καθηγητές από ξένη χώρα επισκέφθηκαν το 1ο ΕΠΑΛ στο Ηράκλειο. "
       "ΜΗΝ καταχωρίσεις: ενημερώσεις προγραμμάτων χωρίς ταξίδι, εκδρομές στην Ελλάδα, συναντήσεις μέσα στην Ελλάδα, διαδικτυακές συναντήσεις, γενικές αναφορές σε χώρες, ή γεγονότα άλλων σχολείων. "
       "Ένα γεγονός ανά ταξίδι ή επίσκεψη (όχι ανά μέρα). country στα ελληνικά, ονομαστική (π.χ. Ισπανία). Γράφε μόνο ό,τι αναφέρεται ρητά· αλλιώς κενό \"\". "
       "start_date/end_date: YYYY-MM-DD ή κενό. evidence: ακριβές παράθεμα (έως 25 λέξεις) από το κείμενο. Αν δεν υπάρχει τέτοιο γεγονός, επίστρεψε κενή λίστα.")
def extract(title, date, text):
    r = httpx.post(f"{CHAT}/v1/chat/completions", timeout=300, json={"messages": [{"role": "system", "content": SYS},
        {"role": "user", "content": f"Τίτλος: {title}\nΗμερομηνία δημοσίευσης: {date}\n\n{text[:6000]}"}],
        "temperature": 0, "max_tokens": 900, "response_format": {"type": "json_schema", "json_schema": {"name": "events", "strict": True, "schema": SCHEMA}}})
    r.raise_for_status(); return json.loads(r.json()["choices"][0]["message"]["content"])["events"]
def d(s):
    return s if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s or "") else None
if __name__ == "__main__":
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else 10**6
    with psycopg.connect("dbname=rag") as db:
        db.execute("""create table if not exists events(id serial primary key, doc_id int references documents(id) on delete cascade, kind text, direction text, country text, city text,
            partner text, start_date date, end_date date, program text, evidence text, status text not null default 'pending', note text, created timestamptz default now())""")
        db.execute("create table if not exists events_done(doc_id int primary key, n int, ts timestamptz default now(), err text)")
        db.commit()
        only = [int(x) for x in sys.argv[2].split(",")] if len(sys.argv) > 2 else None
        rows = db.execute("select id, title, published::date, content from documents where not excluded and source in ('wp','file') and id not in (select doc_id from events_done) order by published desc").fetchall()
        stems = [st for v in COUNTRIES.values() for st in v]
        def cand(c):
            n = norm(c); return any(w in n for w in ("erasmus", "κινητικοτητ", "ταξιδι", "φιλοξεν", "επισκεψη", "etwinning", "ανταλλαγ")) and any(st in n for st in stems)
        docs = [r for r in rows if (r[0] in only if only else cand(r[3]))][:limit]
        print("candidates:", len(docs), flush=True)
        for i, (id_, title, pub, content) in enumerate(docs, 1):
            try:
                evs = extract(title, pub, content); nc = norm(content); kept = []
                for e in evs:
                    canon = next((k for k, v in COUNTRIES.items() if k == e["country"] or any(e["country"] and norm(e["country"]).startswith(x) for x in v)), None)
                    w = [x for x in re.findall(r"\w+", norm(e["evidence"])) if len(x) > 3]; ev_ok = bool(w) and sum(x in nc for x in w) / len(w) >= 0.7
                    if canon and any(st in nc for st in COUNTRIES[canon]) and ev_ok: e["country"] = canon; kept.append(e)
                    else: print("   dropped:", e["kind"], e["country"], "| evidence ok:", ev_ok, flush=True)
                evs = kept
                for e in evs:
                    db.execute("insert into events(doc_id,kind,country,city,partner,start_date,end_date,program,evidence) values(%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                               (id_, e["kind"], e["country"] or None, e["city"] or None, e["partner"] or None, d(e["start_date"]), d(e["end_date"]), (e["program"] or "")[:120] or None, e["evidence"][:400]))
                db.execute("insert into events_done(doc_id,n) values(%s,%s)", (id_, len(evs))); db.commit()
                print(f"[{i}/{len(docs)}] {id_} {len(evs)} events  {title[:50]}", flush=True)
            except Exception as ex:
                db.rollback(); db.execute("insert into events_done(doc_id,n,err) values(%s,0,%s)", (id_, str(ex)[:200])); db.commit(); print("ERR", id_, ex, flush=True)
