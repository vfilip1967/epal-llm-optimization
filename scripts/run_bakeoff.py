"""Run the real RAG pipeline (app.answer, incl. date facts and announcements) with a candidate chat model.
usage: run_bakeoff.py <gguf> <label>   -> /srv/llm/eval/results/bake-<label>.jsonl"""
import sys, os, re, json, time, subprocess, httpx
sys.path.insert(0, "/srv/llm/rag")
GGUF, LABEL = sys.argv[1], sys.argv[2]
BIN = "/srv/llm/llama.cpp/build/bin"; PORT = 8090
free = int(subprocess.run(["nvidia-smi", "--query-gpu=memory.free", "--format=csv,noheader,nounits"], capture_output=True, text=True).stdout.split()[0]) / 1024
need = os.path.getsize(GGUF) / 1e9 + 1.8
out = f"/srv/llm/eval/results/bake-{LABEL}.jsonl"
if free < min(need, 6.0):   # only skip when nothing useful fits; bigger models fall through to the --n-cpu-moe retry below
    open(out + ".skipped", "w").write(f"free VRAM {free:.1f} GB < needed {need:.1f} GB (stop llm-chat for this test)\n"); print("SKIPPED", LABEL, f"free={free:.1f} need={need:.1f}"); sys.exit(0)
env = dict(os.environ, LD_LIBRARY_PATH=f"{BIN}:/usr/local/cuda-13.1/lib64")
srv = None
for extra in ([], ["--n-cpu-moe", "14"], ["--n-cpu-moe", "30"], ["--n-cpu-moe", "99"]):   # progressively more MoE experts in RAM
    srv = subprocess.Popen([f"{BIN}/llama-server", "-m", GGUF, "-ngl", "99", "-c", "8192", "-np", "1", "--jinja", "--host", "127.0.0.1", "--port", str(PORT)] + extra,
                           env=env, stdout=open(f"/srv/llm/eval/results/bake-{LABEL}.server.log", "w"), stderr=subprocess.STDOUT)
    ok = False
    for _ in range(600):   # big models read from disk slowly
        time.sleep(1)
        if srv.poll() is not None: break
        try:
            if httpx.get(f"http://127.0.0.1:{PORT}/health", timeout=2).status_code == 200: ok = True; break
        except Exception: pass
    if ok: break
    if srv.poll() is None: srv.terminate(); srv.wait()
if not ok: open(out + ".skipped", "w").write("server did not start\n"); print("SERVER FAILED", LABEL); sys.exit(1)
try:
    import app
    app.CHAT_URL = f"http://127.0.0.1:{PORT}"
    def _chat(messages, max_tokens=450):   # candidate models: thinking OFF (Gemma 4 spent the whole token budget on hidden reasoning -> empty answers), same limits otherwise
        r = app.http.post(f"{app.CHAT_URL}/v1/chat/completions", json={"messages": messages, "temperature": 0.1, "max_tokens": max_tokens, "chat_template_kwargs": {"enable_thinking": False}})
        r.raise_for_status(); return (r.json()["choices"][0]["message"].get("content") or "").strip()
    app.chat = _chat
    if os.environ.get("BAKE_SHORT"):   # variant: short plain-text Greek answers, higher token cap
        base_sys = app.system_prompt
        app.system_prompt = lambda: base_sys() + "\nΜΟΡΦΗ ΑΠΑΝΤΗΣΗΣ: απλό κείμενο χωρίς markdown (χωρίς #, **, πίνακες), έως 6 σύντομες προτάσεις, μόνο στα ελληνικά (εκτός αν η ερώτηση είναι σε άλλη γλώσσα). Μην προσθέτεις ρόλους ή πληροφορίες που δεν γράφουν τα αποσπάσματα."
        app.chat = lambda messages, max_tokens=450: _chat(messages, 800 if max_tokens == 450 else max_tokens)
    qs = [re.sub(r"^\d+\.\s*", "", l).strip() for l in open("/srv/llm/eval/questions-draft.md", encoding="utf-8") if re.match(r"^\d+\.", l)]
    dq = ["στις 3 ιανουαρίου έχουμε μαθημα ?", "Έχουμε μάθημα στις 28 Δεκεμβρίου;", "Μένω σε χωριό, πρέπει να έρθω στις 23 Δεκεμβρίου;", "Θα γίνει μάθημα την Πέμπτη 24 Δεκεμβρίου;",
          "Έχουμε μάθημα στις 8 Ιανουαρίου;", "Έχουμε μάθημα στις 15 Δεκεμβρίου;", "την τρίτη 24 δεκεμβρίου θα γίνει μάθημα ?", "Πότε ξανανοίγει το σχολείο μετά τα Χριστούγεννα;"]
    with open(out, "w", encoding="utf-8") as f:
        for i in [(f"Q{n}", x) for n, x in enumerate(qs, 1)] + [(f"D{n}", x) for n, x in enumerate(dq, 1)]:
            t = time.time(); a, src, sim, blocked = app.answer(i[1])
            f.write(json.dumps({"id": i[0], "q": i[1], "answer": a, "secs": round(time.time() - t, 1), "sim": round(sim, 2), "blocked": blocked, "src": [s["title"][:40] for s in src]}, ensure_ascii=False) + "\n"); f.flush()
    print("DONE", LABEL)
finally:
    srv.terminate()
    try: srv.wait(30)
    except Exception: srv.kill()
