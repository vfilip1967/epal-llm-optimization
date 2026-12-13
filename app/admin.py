"""Authenticated staff area: announcements (time-bounded) and standing rules for the school chatbot."""
import os, re, json, time, hmac, hashlib, base64, secrets, ipaddress, datetime, threading, httpx, psycopg
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, HTMLResponse
from pydantic import BaseModel, Field
import dates_gr

router = APIRouter()
EMBED_URL = os.getenv("EMBED_URL", "http://127.0.0.1:8081")
NETS = [ipaddress.ip_network(n) for n in os.getenv("ADMIN_ALLOWED_NETS", "127.0.0.1/32,::1/128,192.0.2.0/24").split(",")]
SESSION_SECS = 8 * 3600
_sp = "/srv/llm/rag/.secret"
if not os.path.exists(_sp):
    fd = os.open(_sp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600); os.write(fd, secrets.token_bytes(32)); os.close(fd)
SECRET = open(_sp, "rb").read()
_fails, _flock = {}, threading.Lock()

def dbc(): return psycopg.connect("dbname=rag", connect_timeout=5)
def hash_pw(pw):
    salt = secrets.token_bytes(16); h = hashlib.scrypt(pw.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32)
    return "scrypt$" + base64.b64encode(salt).decode() + "$" + base64.b64encode(h).decode()
def check_pw(pw, stored):
    try: _, s, h = stored.split("$"); salt, want = base64.b64decode(s), base64.b64decode(h)
    except Exception: return False
    return hmac.compare_digest(hashlib.scrypt(pw.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32), want)
def temp_password(): return "".join(secrets.choice("abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(14))
def sign(d): b = base64.urlsafe_b64encode(json.dumps(d).encode()).decode(); return b + "." + hmac.new(SECRET, b.encode(), "sha256").hexdigest()
def unsign(t):
    try: b, m = t.split("."); assert hmac.compare_digest(m, hmac.new(SECRET, b.encode(), "sha256").hexdigest()); return json.loads(base64.urlsafe_b64decode(b))
    except Exception: return None
def audit(user, action, detail=""):
    with dbc() as db: db.execute("insert into admin_audit(username,action,detail) values(%s,%s,%s)", (user, action, detail[:300]))

def guard_net(request):
    try: ip = ipaddress.ip_address(request.client.host)
    except Exception: return JSONResponse({"error": "forbidden"}, 403)
    if not any(ip in n for n in NETS): return JSONResponse({"error": "forbidden"}, 403)
    if request.method != "GET" and request.headers.get("x-requested-with") != "fetch": return JSONResponse({"error": "bad request"}, 400)
def user_of(request):
    s = unsign(request.cookies.get("sid", ""))
    if not s or s.get("exp", 0) < time.time(): return None
    with dbc() as db: r = db.execute("select username, role, active, must_change, pwver from users where username=%s", (s["u"],)).fetchone()
    if not r or not r[2] or r[4] != s["v"]: return None
    return {"u": r[0], "role": r[1], "must_change": r[3]}
def need(request, admin=False, allow_change=False):
    e = guard_net(request)
    if e: return None, e
    u = user_of(request)
    if not u: return None, JSONResponse({"error": "login required"}, 401)
    if u["must_change"] and not allow_change: return None, JSONResponse({"error": "password change required"}, 403)
    if admin and u["role"] != "admin": return None, JSONResponse({"error": "admin only"}, 403)
    return u, None

class Login(BaseModel): username: str = Field(max_length=60); password: str = Field(max_length=200)
class PwChange(BaseModel): old: str = Field(max_length=200); new: str = Field(min_length=10, max_length=200)
class NoteIn(BaseModel):
    kind: str = Field(pattern="^(announcement|rule)$"); title: str = Field(min_length=3, max_length=120)
    text: str = Field(min_length=10, max_length=1500); valid_from: datetime.date | None = None; valid_until: datetime.date | None = None
class UserIn(BaseModel): username: str = Field(pattern="^[a-z0-9._-]{3,40}$"); role: str = Field(pattern="^(editor|admin)$")

@router.get("/admin", response_class=HTMLResponse)
def page(request: Request):
    if guard_net(request): return HTMLResponse("Forbidden", 403)
    return open("/srv/llm/rag/static/admin.html", encoding="utf-8").read()

@router.post("/admin/api/login")
def login(b: Login, request: Request):
    e = guard_net(request)
    if e: return e
    ip, now = request.client.host, time.time()
    with _flock:
        _fails[ip] = [t for t in _fails.get(ip, []) if now - t < 600]
        if len(_fails[ip]) >= 8: return JSONResponse({"error": "Πάρα πολλές αποτυχημένες προσπάθειες. Δοκιμάστε σε 10 λεπτά."}, 429)
    with dbc() as db: r = db.execute("select pw_hash, active, must_change, pwver, role from users where username=%s", (b.username.strip().lower(),)).fetchone()
    ok = bool(r) and r[1] and check_pw(b.password, r[0])
    if not r: check_pw(b.password, "scrypt$AAAAAAAAAAAAAAAAAAAAAA==$" + base64.b64encode(bytes(32)).decode())   # equalise timing
    if not ok:
        with _flock: _fails.setdefault(ip, []).append(now)
        audit(b.username[:60], "login_failed"); return JSONResponse({"error": "Λάθος στοιχεία."}, 401)
    u = b.username.strip().lower()
    with dbc() as db: db.execute("update users set last_login=now() where username=%s", (u,))
    audit(u, "login")
    resp = JSONResponse({"role": r[4], "must_change": r[2]})
    resp.set_cookie("sid", sign({"u": u, "v": r[3], "exp": now + SESSION_SECS}), httponly=True, samesite="strict", max_age=SESSION_SECS, path="/")
    return resp

@router.post("/admin/api/logout")
def logout(request: Request):
    e = guard_net(request)
    if e: return e
    resp = JSONResponse({"ok": True}); resp.delete_cookie("sid", path="/"); return resp

@router.get("/admin/api/me")
def me(request: Request):
    u, e = need(request, allow_change=True)
    return e or u

@router.post("/admin/api/password")
def change_pw(b: PwChange, request: Request):
    u, e = need(request, allow_change=True)
    if e: return e
    with dbc() as db:
        r = db.execute("select pw_hash from users where username=%s", (u["u"],)).fetchone()
        if not check_pw(b.old, r[0]): return JSONResponse({"error": "Λάθος τρέχων κωδικός."}, 400)
        if b.new.lower() == u["u"] or b.new == b.old: return JSONResponse({"error": "Επιλέξτε διαφορετικό κωδικό."}, 400)
        v = db.execute("update users set pw_hash=%s, must_change=false, pwver=pwver+1 where username=%s returning pwver", (hash_pw(b.new), u["u"])).fetchone()[0]
    audit(u["u"], "password_changed")
    resp = JSONResponse({"ok": True}); resp.set_cookie("sid", sign({"u": u["u"], "v": v, "exp": time.time() + SESSION_SECS}), httponly=True, samesite="strict", max_age=SESSION_SECS, path="/")
    return resp

@router.get("/admin/api/notes")
def list_notes(request: Request):
    u, e = need(request)
    if e: return e
    with dbc() as db:
        rows = db.execute("""select id, note_kind, title, content, valid_from, valid_until, created_by, excluded, created_by = %s
            from documents where source='note' order by published desc, id desc limit 100""", (u["u"],)).fetchall()
    today = datetime.date.today()
    return [{"id": r[0], "kind": r[1], "title": r[2], "text": r[3], "from": str(r[4] or ""), "until": str(r[5] or ""), "by": r[6], "removed": r[7], "mine": r[8],
             "active": (not r[7]) and (not r[4] or r[4] <= today) and (not r[5] or r[5] >= today)} for r in rows]

@router.post("/admin/api/notes")
def add_note(b: NoteIn, request: Request):
    u, e = need(request)
    if e: return e
    if b.kind == "rule" and u["role"] != "admin": return JSONResponse({"error": "Μόνιμες οδηγίες μπορούν να προσθέσουν μόνο διαχειριστές."}, 403)
    bad = dates_gr.check(b.title + " " + b.text)
    if bad: return JSONResponse({"error": "Ελέγξτε την ημερομηνία: " + " ".join(bad) + " Διορθώστε την ημέρα της εβδομάδας και αποθηκεύστε ξανά."}, 400)
    vf = b.valid_from or datetime.date.today()
    if b.valid_until and b.valid_until < vf: return JSONResponse({"error": "Η λήξη είναι πριν την έναρξη."}, 400)
    with dbc() as db:
        did = db.execute("""insert into documents(source,url,title,kind,published,modified,categories,content,valid_from,valid_until,note_kind,created_by)
            values('note',%s,%s,'note',%s,%s,'{}',%s,%s,%s,%s,%s) returning id""",
            ("note:" + secrets.token_hex(6), b.title.strip(), vf, vf, b.text.strip(), vf, b.valid_until, b.kind, u["u"])).fetchone()[0]
        if b.kind == "announcement":
            span = f"ισχύει από {vf.strftime('%d/%m/%Y')}" + (f" έως {b.valid_until.strftime('%d/%m/%Y')}" if b.valid_until else "")
            chunk = f"ΑΝΑΚΟΙΝΩΣΗ ΔΙΕΥΘΥΝΣΗΣ ({span})\n{b.title.strip()}\n{b.text.strip()}"
            v = httpx.post(f"{EMBED_URL}/v1/embeddings", json={"input": [chunk], "model": "bge-m3"}, timeout=60).json()["data"][0]["embedding"]
            db.execute("insert into chunks(doc_id,ord,text,embedding) values(%s,0,%s,%s::vector)", (did, chunk, "[" + ",".join(map(str, v)) + "]"))
    audit(u["u"], f"note_added:{b.kind}", f"id={did} {b.title[:80]}")
    return {"id": did}

@router.delete("/admin/api/notes/{nid}")
def del_note(nid: int, request: Request):
    u, e = need(request)
    if e: return e
    with dbc() as db:
        r = db.execute("select created_by from documents where id=%s and source='note'", (nid,)).fetchone()
        if not r: return JSONResponse({"error": "not found"}, 404)
        if r[0] != u["u"] and u["role"] != "admin": return JSONResponse({"error": "Μπορείτε να διαγράψετε μόνο δικές σας ανακοινώσεις."}, 403)
        db.execute("update documents set excluded=true, excluded_reason='removed by '||%s where id=%s", (u["u"], nid))
    audit(u["u"], "note_removed", f"id={nid}"); return {"ok": True}

@router.get("/admin/api/users")
def users(request: Request):
    u, e = need(request, admin=True)
    if e: return e
    with dbc() as db: rows = db.execute("select username, role, active, must_change, last_login::timestamp(0) from users order by username").fetchall()
    return [{"username": r[0], "role": r[1], "active": r[2], "must_change": r[3], "last_login": str(r[4] or "")} for r in rows]

@router.post("/admin/api/users")
def add_user(b: UserIn, request: Request):
    u, e = need(request, admin=True)
    if e: return e
    tp = temp_password()
    with dbc() as db:
        if db.execute("select 1 from users where username=%s", (b.username,)).fetchone(): return JSONResponse({"error": "Υπάρχει ήδη."}, 409)
        db.execute("insert into users(username,pw_hash,role) values(%s,%s,%s)", (b.username, hash_pw(tp), b.role))
    audit(u["u"], "user_added", f"{b.username}:{b.role}"); return {"username": b.username, "temp_password": tp}

@router.post("/admin/api/users/{name}/reset")
def reset_user(name: str, request: Request):
    u, e = need(request, admin=True)
    if e: return e
    tp = temp_password()
    with dbc() as db:
        n = db.execute("update users set pw_hash=%s, must_change=true, pwver=pwver+1, active=true where username=%s", (hash_pw(tp), name)).rowcount
    if not n: return JSONResponse({"error": "not found"}, 404)
    audit(u["u"], "user_reset", name); return {"username": name, "temp_password": tp}

@router.post("/admin/api/users/{name}/disable")
def disable_user(name: str, request: Request):
    u, e = need(request, admin=True)
    if e: return e
    if name == u["u"]: return JSONResponse({"error": "Δεν μπορείτε να απενεργοποιήσετε τον εαυτό σας."}, 400)
    with dbc() as db: db.execute("update users set active=false, pwver=pwver+1 where username=%s", (name,))
    audit(u["u"], "user_disabled", name); return {"ok": True}


# ---------- event review (Erasmus trips etc.): the chatbot only counts APPROVED events ----------
KINDS = "^(trip_abroad_students|trip_abroad_staff|foreign_visitors_hosted)$"
class EventIn(BaseModel):
    kind: str | None = Field(default=None, pattern=KINDS); country: str | None = Field(default=None, max_length=60); city: str | None = Field(default=None, max_length=80)
    start_date: datetime.date | None = None; end_date: datetime.date | None = None; program: str | None = Field(default=None, max_length=400)
    status: str | None = Field(default=None, pattern="^(pending|approved|rejected|duplicate)$"); note: str | None = Field(default=None, max_length=300)
    doc_id: int | None = None

@router.get("/admin/api/reports")
def list_reports(request: Request):
    u, e = need(request)
    if e: return e
    with dbc() as db:
        rows = db.execute("""select id, ts, question, answer, wrong, correct, status, handled_by from error_reports
                             order by (status='new') desc, ts desc limit 100""").fetchall()
        new = db.execute("select count(*) from error_reports where status='new'").fetchone()[0]
    return {"new": new, "reports": [{"id": r[0], "ts": r[1].astimezone().strftime("%d/%m/%Y %H:%M"), "question": r[2], "answer": r[3], "wrong": r[4], "correct": r[5], "status": r[6], "by": r[7]} for r in rows]}

@router.post("/admin/api/reports/{rid}")
def close_report(rid: int, request: Request):
    u, e = need(request)
    if e: return e
    with dbc() as db:
        if not db.execute("update error_reports set status='done', handled_by=%s, handled_at=now() where id=%s and status='new'", (u["u"], rid)).rowcount: return JSONResponse({"error": "not found"}, 404)
    audit(u["u"], "report_done", f"id={rid}"); return {"ok": True}

@router.get("/admin/api/events")
def list_events(request: Request, status: str = "pending"):
    u, e = need(request)
    if e: return e
    if status not in ("pending", "approved", "rejected", "duplicate", "all"): status = "pending"
    with dbc() as db:
        rows = db.execute("""select e.id, e.kind, e.country, e.city, e.start_date, e.end_date, e.program, e.evidence, e.status, e.note, d.title, d.url, d.published::date, e.doc_id
            from events e left join documents d on d.id=e.doc_id where (%s='all' or e.status=%s) order by e.country nulls last, e.start_date nulls last, e.id limit 400""", (status, status)).fetchall()
        counts = dict(db.execute("select status, count(*) from events group by status").fetchall())
    return {"counts": counts, "events": [{"id": r[0], "kind": r[1], "country": r[2], "city": r[3], "start": str(r[4] or ""), "end": str(r[5] or ""), "program": r[6], "evidence": r[7],
            "status": r[8], "note": r[9], "title": r[10], "url": r[11] if (r[11] or "").startswith("https://school.example.org/") else None, "pub": str(r[12] or ""), "doc_id": r[13]} for r in rows]}

@router.post("/admin/api/events/{eid}")
def edit_event(eid: int, b: EventIn, request: Request):
    u, e = need(request)
    if e: return e
    sets = {k: v for k, v in b.model_dump(exclude={"doc_id"}).items() if v is not None}
    if not sets: return JSONResponse({"error": "nothing to change"}, 400)
    with dbc() as db:
        if not db.execute(f"update events set {', '.join(k + '=%s' for k in sets)} where id=%s", (*sets.values(), eid)).rowcount: return JSONResponse({"error": "not found"}, 404)
    if sets.get("status") == "approved": mark_duplicates(eid)
    audit(u["u"], "event_edit", f"id={eid} " + ",".join(f"{k}={v}" for k, v in sets.items() if k in ("status", "country", "kind"))); return {"ok": True}

@router.post("/admin/api/events")
def add_event(b: EventIn, request: Request):
    u, e = need(request)
    if e: return e
    if not b.kind or not b.country: return JSONResponse({"error": "Απαιτούνται είδος και χώρα."}, 400)
    with dbc() as db:
        r = db.execute("insert into events(doc_id,kind,country,city,start_date,end_date,program,evidence,status,note) values(%s,%s,%s,%s,%s,%s,%s,'(προστέθηκε χειροκίνητα)','approved',%s) returning id",
                       (b.doc_id, b.kind, b.country, b.city, b.start_date, b.end_date, b.program, b.note)).fetchone()
    audit(u["u"], "event_added", f"id={r[0]} {b.country}"); return {"id": r[0]}


TRIPS = ("trip_abroad_students", "trip_abroad_staff")
def mark_duplicates(eid):
    """The same real trip is usually described by several articles. When one event is approved, pending events with the same country, dates and kind-group become 'duplicate'."""
    with dbc() as db:
        r = db.execute("select country, start_date, end_date, kind from events where id=%s", (eid,)).fetchone()
        if not r or not r[0] or not r[1]: return
        grp = list(TRIPS) if r[3] in TRIPS else [r[3]]
        db.execute("update events set status='duplicate', note=coalesce(note,'') || 'διπλό του #' || %s where status='pending' and id<>%s and country=%s and start_date=%s and end_date is not distinct from %s and kind = any(%s)",
                   (eid, eid, r[0], r[1], r[2], grp))
