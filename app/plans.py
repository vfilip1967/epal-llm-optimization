"""/admin API for lesson plan drafts (staff only)."""
import json, psycopg
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, FileResponse
from pydantic import BaseModel, Field
from admin import need, audit, dbc
import explain

router = APIRouter()
ROOT = "/srv/llm/rag/static"

# teacher's books are for staff only: served behind the login, never through the public proxy
TEACHER_BOOKS = {"geometria": "/srv/llm/books/geometria-a-lykeiou-kathigiti/Geometria-Kathigiti.pdf"}

@router.get("/admin/api/teacher/{name}")
def teacher_book(name: str, request: Request):
    u, e = need(request)
    if e: return e
    if name not in TEACHER_BOOKS: return JSONResponse({"error": "not found"}, 404)
    return FileResponse(TEACHER_BOOKS[name], media_type="application/pdf")

class NewPlan(BaseModel): sec: str = Field(pattern=r"^\d\.\d$")
class EditPlan(BaseModel): text: str = Field(min_length=100, max_length=12000); approve: bool = False

@router.get("/admin/api/plans")
def list_plans(request: Request):
    u, e = need(request)
    if e: return e
    with dbc() as db:
        rows = db.execute("select id, sec, status, text, warnings, created_by, created, approved_by from lesson_plans order by id desc limit 30").fetchall()
    return {"sections": sorted(json.load(open(f"{ROOT}/ylika.json", encoding="utf-8"))),
            "plans": [{"id": r[0], "sec": r[1], "status": r[2], "text": r[3] or "", "warnings": r[4] or "", "by": r[5], "ts": r[6].astimezone().strftime("%d/%m/%Y %H:%M"), "approved_by": r[7]} for r in rows]}

@router.post("/admin/api/plans")
def new_plan(b: NewPlan, request: Request):
    u, e = need(request)
    if e: return e
    if b.sec not in json.load(open(f"{ROOT}/ylika.json", encoding="utf-8")): return JSONResponse({"error": "Δεν υπάρχει ακόμη υλικό για αυτή την ενότητα."}, 400)
    with dbc() as db:
        if db.execute("select count(*) from lesson_plans where status in ('queued','running')").fetchone()[0] >= 3: return JSONResponse({"error": "Υπάρχουν ήδη σχέδια σε αναμονή."}, 429)
        pid = db.execute("insert into lesson_plans(sec, created_by) values(%s,%s) returning id", (b.sec, u["u"])).fetchone()[0]
    audit(u["u"], "plan_requested", f"id={pid} §{b.sec}"); return {"id": pid}

@router.post("/admin/api/plans/{pid}")
def edit_plan(pid: int, b: EditPlan, request: Request):
    u, e = need(request)
    if e: return e
    with dbc() as db:
        n = db.execute("""update lesson_plans set text=%s, status=%s, approved_by=%s, approved_at=case when %s then now() end where id=%s and status in ('draft','approved')""",
                       (b.text.strip(), "approved" if b.approve else "draft", u["u"] if b.approve else None, b.approve, pid)).rowcount
    if not n: return JSONResponse({"error": "not found"}, 404)
    audit(u["u"], "plan_approved" if b.approve else "plan_saved", f"id={pid}"); return {"ok": True}

@router.delete("/admin/api/plans/{pid}")
def delete_plan(pid: int, request: Request):
    u, e = need(request)
    if e: return e
    with dbc() as db:
        if not db.execute("delete from lesson_plans where id=%s and status<>'running'", (pid,)).rowcount: return JSONResponse({"error": "not found"}, 404)
    audit(u["u"], "plan_deleted", f"id={pid}"); return {"ok": True}

# ---------- explanations of exercises: shown to students at once; reports flag them, staff correct them ----------
class Expl(BaseModel): text: str = Field(min_length=20, max_length=4000)

@router.get("/admin/api/explanations")
def list_expl(request: Request):
    u, e = need(request)
    if e: return e
    with dbc() as db:
        rows = db.execute("select ch, n, text, checked_by, checked_at from explanations order by ch, n").fetchall()
        reps = db.execute("select answer, wrong, correct, ts from error_reports").fetchall()
    out = [{"ch": r[0], "n": r[1], "text": r[2], "by": r[3], "reports": [{"wrong": w, "correct": c} for a, w, c, t in reps if a and a.startswith(explain.header(r[0], r[1])) and (r[4] is None or t > r[4])]} for r in rows]
    return sorted(out, key=lambda x: (not x["reports"], x["ch"], x["n"]))

@router.post("/admin/api/explanations/{ch}/{n}")
def save_expl(ch: int, n: int, b: Expl, request: Request):
    """Saving = the teacher has checked it: the flag goes and the open reports for it are closed."""
    u, e = need(request)
    if e: return e
    with dbc() as db:
        if not db.execute("update explanations set text=%s, checked_by=%s, checked_at=now() where ch=%s and n=%s", (b.text.strip(), u["u"], ch, n)).rowcount: return JSONResponse({"error": "not found"}, 404)
        db.execute("update error_reports set status='done', handled_by=%s, handled_at=now() where status='new' and answer like %s", (u["u"], explain.header(ch, n) + "%"))
    audit(u["u"], "explanation_checked", f"{ch}.{n}"); return {"ok": True}
