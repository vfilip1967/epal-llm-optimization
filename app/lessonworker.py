"""Lesson plan drafts: picks queued rows from lesson_plans, runs Qwen4 on its own llama-server (only while working), stores a DRAFT.
A teacher edits and approves in /admin; only approved plans are shown by the chatbot. Service: llm-lesson."""
import os, re, json, time, subprocess, httpx, psycopg
from lesson_test import check_calcs

ROOT = "/srv/llm/rag/static"
BIN = "/srv/llm/llama.cpp/build/bin"
GGUF = "/srv/llm/models/qwen4-35b-a3b/Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf"
PORT = 8090
LOG = "/srv/llm/eval/lesson/worker.server.log"
SYSTEM = ("Είσαι έμπειρος καθηγητής μαθηματικών σε ΕΠΑΛ. Γράφεις σωστά, φυσικά ελληνικά, σε απλό κείμενο χωρίς markdown και χωρίς καμία ξένη λέξη. "
          "Χρησιμοποιείς ΜΟΝΟ τη θεωρία, τις ασκήσεις και τις απαντήσεις που σου δίνονται. Δεν εφευρίσκεις νέες ασκήσεις και δεν κάνεις δικούς σου υπολογισμούς.")

def prompt(sec):
    theory = json.load(open(f"{ROOT}/perilipseis.json", encoding="utf-8"))[sec]
    ex = json.load(open(f"{ROOT}/ylika.json", encoding="utf-8"))[sec]
    return (f"ΘΕΩΡΙΑ:\n{theory}\n\nΑΣΚΗΣΕΙΣ ΤΟΥ ΒΙΒΛΙΟΥ ΜΕ ΤΙΣ ΣΩΣΤΕΣ ΑΠΑΝΤΗΣΕΙΣ:\n{ex}\n\n"
            f"Γράψε σχέδιο μαθήματος για ΜΙΑ διδακτική ώρα 45 λεπτών για την παράγραφο {sec}, με: στόχους, προαπαιτούμενα, φάσεις με διάρκεια γραμμένη ως «(Ν λεπτά)» με άθροισμα 45, "
            "συνηθισμένα λάθη, διαφοροποίηση, εργασία για το σπίτι. Οι ασκήσεις για το σπίτι πρέπει να είναι ΔΙΑΦΟΡΕΤΙΚΕΣ από όσες λύνονται στην τάξη. "
            "Μην προσπαθήσεις να καλύψεις όλη τη θεωρία αν δεν χωράει στην ώρα. "
            "Χρησιμοποίησε μόνο ασκήσεις από την παραπάνω λίστα, με τον αριθμό τους. Γράψε τις εξισώσεις ΜΕ ΣΥΜΒΟΛΑ, αντιγράφοντάς τες ακριβώς (π.χ. x³ − 125 = 0), ποτέ με λόγια. "
            "Στην εργασία για το σπίτι γράψε μόνο τις εκφωνήσεις, χωρίς λύσεις. "
            "Χρησιμοποίησε ακριβώς αυτούς τους τίτλους ενοτήτων: ΣΤΟΧΟΙ, ΠΡΟΑΠΑΙΤΟΥΜΕΝΑ, ΦΑΣΕΙΣ ΜΑΘΗΜΑΤΟΣ, ΣΥΝΗΘΙΣΜΕΝΑ ΛΑΘΗ, ΔΙΑΦΟΡΟΠΟΙΗΣΗ, ΕΡΓΑΣΙΑ ΓΙΑ ΤΟ ΣΠΙΤΙ.")

def warnings_for(t, material=""):
    w = []
    num = lambda x: set(re.findall(r"\d{2,}", x))
    new = sorted(num(re.sub(r"\(\d{1,2}\s*(?:λεπτ|΄|')[^)]*\)|45|§\s*\d\.\d", " ", t)) - num(material), key=int)
    if material and new: w.append("Αριθμοί που ΔΕΝ υπάρχουν στο υλικό του βιβλίου (πιθανές επινοημένες ασκήσεις): " + ", ".join(new[:12]))
    mins = [int(x) for line in t.splitlines() if re.search(r"(?i)φάση|φαση|ΦΑΣΗ", line) for x in re.findall(r"\((\d{1,2})\s*(?:λεπτ|΄|')", line)]
    if mins and sum(mins) != 45: w.append(f"Οι διάρκειες των φάσεων αθροίζονται σε {sum(mins)} λεπτά αντί 45.")
    if t.count("=") < 3: w.append("Οι εξισώσεις δεν είναι γραμμένες με σύμβολα.")
    if not mins: w.append("Δεν βρέθηκαν διάρκειες φάσεων.")
    foreign = re.findall(r"[^\x00-Ͽἀ-῿ -⏿€]+", t)
    words = [x for x in re.findall(r"[A-Za-z]{4,}", t)]
    if foreign or words: w.append("Πιθανές ξένες λέξεις: " + ", ".join(sorted(set(foreign + words))[:10]))
    bad = check_calcs(t)[1]
    if bad: w.append("Πιθανοί λάθος υπολογισμοί: " + "; ".join(b[0] for b in bad[:5]))
    return "\n".join(w)

def generate(sec):
    free = int(subprocess.check_output(["nvidia-smi", "--query-gpu=memory.free", "--format=csv,noheader,nounits"]).split()[0])
    if free < 4500: raise RuntimeError("Δεν υπάρχει αρκετή ελεύθερη μνήμη στην κάρτα γραφικών. Δοκιμάστε αργότερα.")
    srv = None
    try:
        for moe in ("30", "99"):
            srv = subprocess.Popen([f"{BIN}/llama-server", "-m", GGUF, "-ngl", "99", "--n-cpu-moe", moe, "-c", "8192", "-np", "1", "--jinja", "--host", "127.0.0.1", "--port", str(PORT)],
                                   stdout=open(LOG, "w"), stderr=subprocess.STDOUT)
            for _ in range(600):
                time.sleep(1)
                if srv.poll() is not None: break
                try:
                    if httpx.get(f"http://127.0.0.1:{PORT}/health", timeout=2).status_code == 200:
                        r = httpx.post(f"http://127.0.0.1:{PORT}/v1/chat/completions", timeout=900, json={"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt(sec)}],
                                       "temperature": 0.2, "max_tokens": 3000, "chat_template_kwargs": {"enable_thinking": False}})
                        r.raise_for_status()
                        return r.json()["choices"][0]["message"]["content"].strip()
                except httpx.ConnectError: pass
            srv.terminate(); srv.wait()
        raise RuntimeError("Το μοντέλο δεν ξεκίνησε (βλ. worker.server.log).")
    finally:
        if srv and srv.poll() is None: srv.terminate(); srv.wait()

def run_one():
    with psycopg.connect("dbname=rag") as db:
        row = db.execute("""update lesson_plans set status='running' where id=(select id from lesson_plans where status='queued' order by id limit 1 for update skip locked)
                            returning id, sec""").fetchone()
    if not row: return False
    pid, sec = row
    try:
        text = generate(sec); args = ("draft", text, warnings_for(text, prompt(sec)), pid)
    except Exception as e:
        print("plan", pid, "failed:", e, flush=True); args = ("failed", None, str(e)[:300], pid)
    with psycopg.connect("dbname=rag") as db:
        db.execute("update lesson_plans set status=%s, text=%s, warnings=%s where id=%s", args)
    print("plan", pid, sec, args[0], flush=True)
    return True

if __name__ == "__main__":
    with psycopg.connect("dbname=rag") as db: db.execute("update lesson_plans set status='failed', warnings='Διακόπηκε από επανεκκίνηση.' where status='running'")
    while True:
        try:
            if not run_one(): time.sleep(5)
        except Exception as e:
            print("worker:", e, flush=True); time.sleep(30)
