"""Official Algebra A' Lykeiou solutions book shown as page IMAGES (text extraction loses |x| and roots).
  python lyseis.py build   -> static/lyseis/*.png + index.json ; the router serves /lyseis (no model involved)."""
import re, os, sys, json, glob, subprocess, html
from fastapi import APIRouter
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse, Response
OUT = "/srv/llm/rag/static/lyseis"
PDF = glob.glob("/srv/llm/books/algebra-a-lykeiou-lyseis/*.pdf")
router = APIRouter()
TOP, BOTTOM, DPI = 78, 650, 130          # running header / footer limits in PDF points

def lines_of(pdf):
    x = subprocess.run(["pdftotext", "-bbox-layout", pdf, "-"], capture_output=True, text=True, check=True).stdout
    for pno, page in enumerate(re.findall(r"<page (.*?)</page>", x, re.S), 1):
        w = float(re.search(r'width="([\d.]+)"', page).group(1))
        ls = []
        for body in re.findall(r"<line [^>]*>(.*?)</line>", page, re.S):
            ws = [(float(a), float(b), html.unescape(t)) for a, b, t in re.findall(r'<word xMin="([\d.]+)" yMin="([\d.]+)"[^>]*>(.*?)</word>', body)]
            if ws: ls.append((min(y for _, y, _ in ws), min(a for a, _, _ in ws), " ".join(t for _, _, t in ws)))
        yield pno, w, sorted(ls)

def build():
    os.makedirs(OUT, exist_ok=True)
    items, breaks, sec, title, grp, last, widths = [], [], None, "", "Α", 0, {}
    for pno, w, ls in lines_of(PDF[0]):
        widths[pno] = w
        body = [l for l in ls if TOP < l[0] < BOTTOM]
        margin = min((x for _, x, t in body if re.match(r"(§\s*)?\d{1,2}\.", t)), default=0)
        for y, x, t in body:
            m = re.match(r"§\s*(\d\.\d)\.?\s*(.*)", t)
            if m: sec, title, grp, last = m.group(1), m.group(2), "Α", 0; breaks.append((pno, y)); continue
            m = re.search(r"(?<!\w)([ΑΒABαβ])\s*[΄´'’]?\s*ΟΜΑΔΑΣ", t)   # the book mixes Greek, Latin and lowercase letters
            if m: grp, last = ("Α" if m.group(1) in "ΑAα" else "Β"), 0; breaks.append((pno, y)); continue
            if re.match(r"(ΓΕΝΙΚΕΣ|ΕΡΩΤΗΣΕΙΣ|ΚΕΦΑΛΑΙΟ)", t): sec = None; breaks.append((pno, y)); continue
            m = re.match(r"(\d{1,2})\.(?!\d)", t)
            if sec and m and int(m.group(1)) == last + 1 and x - margin < 14:
                last += 1; items.append({"sec": sec, "title": title, "group": grp, "n": last, "page": pno, "y": y}); breaks.append((pno, y))
    breaks.sort()
    for it in items:
        start = (it["page"], it["y"]); end = next((b for b in breaks if b > start), (it["page"], BOTTOM))
        it["images"] = []
        for p in range(start[0], end[0] + 1):
            y0 = start[1] - 6 if p == start[0] else TOP
            y1 = end[1] - 4 if p == end[0] else BOTTOM
            if y1 - y0 < 14: continue
            name = f"a{it['sec'].replace('.', '_')}-{'a' if it['group'] == 'Α' else 'b'}-{it['n']}-{p}"
            k = DPI / 72
            subprocess.run(["pdftoppm", "-f", str(p), "-l", str(p), "-r", str(DPI), "-png", "-singlefile", "-x", "0", "-y", str(int(y0 * k)),
                            "-W", str(int(widths[p] * k)), "-H", str(int((y1 - y0) * k)), PDF[0], f"{OUT}/{name}"], check=True)
            it["images"].append(name + ".png")
    json.dump(items, open(f"{OUT}/index.json", "w", encoding="utf-8"), ensure_ascii=False)
    print(len(items), "exercises")
    for s in sorted({i["sec"] for i in items}):
        print(" ", s, {g: sum(1 for i in items if i["sec"] == s and i["group"] == g) for g in "ΑΒ"})

PAGE = """<!doctype html><html lang="el"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Λύσεις Άλγεβρας Α΄</title><style>body{font-family:sans-serif;max-width:760px;margin:1em auto;padding:0 1em}select,button{font-size:1.05em;padding:.3em;margin:.2em}img{width:100%;display:block}</style>
<h2>Άλγεβρα Α΄: λύσεις ασκήσεων (δοκιμή)</h2><p>Από το επίσημο βιβλίο «Λύσεις των ασκήσεων», όπως είναι τυπωμένο.</p>
<select id="s"></select><select id="g"></select><select id="n"></select><div id="out"></div>
<script>
let I=[];const $=i=>document.getElementById(i);
const fill=(el,v,f)=>{el.replaceChildren(...v.map(x=>{const o=document.createElement('option');o.value=x;o.textContent=f(x);return o}))};
const uniq=a=>[...new Set(a)];
function groups(){fill($('g'),uniq(I.filter(i=>i.sec==$('s').value).map(i=>i.group)),g=>g+'΄ ομάδα');nums()}
function nums(){fill($('n'),I.filter(i=>i.sec==$('s').value&&i.group==$('g').value).map(i=>i.n),n=>'Άσκηση '+n);show()}
function show(){const e=I.find(i=>i.sec==$('s').value&&i.group==$('g').value&&i.n==$('n').value);
 $('out').replaceChildren(...(e?e.images:[]).map(f=>{const m=new Image();m.src='lyseis/img/'+f;m.alt='Λύση';return m}))}
$('s').onchange=groups;$('g').onchange=nums;$('n').onchange=show;
fetch('lyseis/index.json').then(r=>r.json()).then(d=>{I=d;fill($('s'),uniq(d.map(i=>i.sec)),s=>'§ '+s+' '+d.find(i=>i.sec==s).title);
 if(d.some(i=>i.sec=='2.3'))$('s').value='2.3';groups()});
</script></html>"""

@router.get("/lyseis", response_class=HTMLResponse)
def page(): return PAGE
@router.get("/lyseis/index.json")
def index(): return FileResponse(f"{OUT}/index.json", media_type="application/json")
@router.get("/lyseis/img/{name}")
def img(name: str):
    if not re.fullmatch(r"a\d_\d-[ab]-\d{1,2}-\d{1,3}\.png|v\d_\d-\d{1,3}\.png|[en]\d_\d-\d{1,3}\.png|s\d-[aq]-\d{1,2}-\d{1,3}\.png|(?:[hfg]|gl|xb|xl|ab|nb)-\d{1,3}\.png|[tpmgcan]\d{5}-[qa]\d{1,2}\.png", name) or not os.path.isfile(f"{OUT}/{name}"): return Response(status_code=404)
    return FileResponse(f"{OUT}/{name}")

if __name__ == "__main__" and sys.argv[1:] == ["build"]: build()
