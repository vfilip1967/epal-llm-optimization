"""Check Greek 'weekday + day + month' expressions against the real calendar."""
import re, datetime, unicodedata
WD = ["δευτερα", "τριτη", "τεταρτη", "πεμπτη", "παρασκευη", "σαββατο", "κυριακη"]
WD_GR = ["Δευτέρα", "Τρίτη", "Τετάρτη", "Πέμπτη", "Παρασκευή", "Σάββατο", "Κυριακή"]
MONTH_STEMS = ["ιανουαρ", "φεβρουαρ", "μαρτ", "απριλ", "μαι", "ιουν", "ιουλ", "αυγουστ", "σεπτεμβρ", "οκτωβρ", "νοεμβρ", "δεκεμβρ"]
MONTH_GEN = ["Ιανουαρίου", "Φεβρουαρίου", "Μαρτίου", "Απριλίου", "Μαΐου", "Ιουνίου", "Ιουλίου", "Αυγούστου", "Σεπτεμβρίου", "Οκτωβρίου", "Νοεμβρίου", "Δεκεμβρίου"]
_W = "|".join(WD)
PRE = re.compile(rf"({_W})\s*,?\s*(\d{{1,2}})\s*(?:η|ης|ι)?\s+([α-ω]+)(?:\s+(\d{{4}}))?")
POST = re.compile(rf"(\d{{1,2}})\s*(?:η|ης)?\s+([α-ω]+)(?:\s+(\d{{4}}))?\s*[\(,]\s*({_W})")

def norm(t):
    t = "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn")
    return t.replace("ς", "σ")

def _month(w):
    for i, s in enumerate(MONTH_STEMS):
        if w.startswith(s): return i + 1
    return None

def check(text, today=None):
    """Return a list of Greek messages, one per weekday/date pair that does not match the calendar."""
    today = today or datetime.date.today(); t = norm(text); found = []
    for m in PRE.finditer(t): found.append((m.group(1), m.group(2), m.group(3), m.group(4)))
    for m in POST.finditer(t): found.append((m.group(4), m.group(1), m.group(2), m.group(3)))
    out, seen = [], set()
    for wd, day, mon, year in found:
        mi = _month(mon)
        if not mi: continue
        try:
            y = int(year) if year else today.year
            d = datetime.date(y, mi, int(day))
            if not year and d < today - datetime.timedelta(days=60): d = datetime.date(y + 1, mi, int(day))
        except ValueError: continue
        said, actual = WD.index(wd), d.weekday()
        if said != actual and d not in seen:
            seen.add(d)
            out.append(f"Η {d.day} {MONTH_GEN[mi-1]} {d.year} είναι {WD_GR[actual]}, όχι {WD_GR[said]}.")
    return out


_DM = re.compile(r"(\d{1,2})\s*(?:η|ης|ην)?\s+(?:του\s+)?([α-ω]+)(?:\s+(\d{4}))?")

def resolve(text, today=None):
    """Concrete dates mentioned in a question ("3 Ιανουαρίου" -> next 3 January), with the real weekday."""
    today = today or datetime.date.today(); t = norm(text); out, seen = [], set()
    for m in _DM.finditer(t):
        mi = _month(m.group(2))
        if not mi: continue
        try:
            y = int(m.group(3)) if m.group(3) else today.year
            d = datetime.date(y, mi, int(m.group(1)))
            if not m.group(3) and d < today - datetime.timedelta(days=60): d = datetime.date(y + 1, mi, int(m.group(1)))
        except ValueError: continue
        if d not in seen:
            seen.add(d); out.append(f"{d.day} {MONTH_GEN[mi-1]} {d.year} ({WD_GR[d.weekday()]}{', Σαββατοκύριακο: δεν γίνονται μαθήματα' if d.weekday() >= 5 else ''})")
    return out


_RANGE = re.compile(r"(\d{1,2})\s*(?:η|ης)?\s+([α-ω]+)(?:\s+(\d{4}))?\s+(?:εωσ|μεχρι)\s+(?:και\s+)?(\d{1,2})\s*(?:η|ης)?\s+([α-ω]+)(?:\s+(\d{4}))?")

def spans(text, ref):
    """Date ranges / single dates written in a note's text, as (start, end). Year defaults from the reference date (when the note was entered)."""
    t = norm(text); out = []
    def mk(d, mon, y, after=None):
        mi = _month(mon)
        if not mi: return None
        try:
            yy = int(y) if y else ref.year
            r = datetime.date(yy, mi, int(d))
            if not y and r < ref - datetime.timedelta(days=60): r = datetime.date(yy + 1, mi, int(d))
            return r
        except ValueError: return None
    used = []
    for m in _RANGE.finditer(t):
        a = mk(m.group(1), m.group(2), m.group(3)); b = mk(m.group(4), m.group(5), m.group(6))
        if a and b:
            if b < a and not m.group(6): b = datetime.date(b.year + 1, b.month, b.day)
            if a > b and not m.group(3): a = datetime.date(a.year - 1, a.month, a.day)
            out.append((a, b)); used.append(m.span())
    for m in _DM.finditer(t):
        if any(s <= m.start() < e for s, e in used): continue
        a = mk(m.group(1), m.group(2), m.group(3))
        if a: out.append((a, a))
    return out

def covered_by(d, notes):
    """notes: [(title, text, ref_date)]. Titles of notes whose dates include d."""
    return [t for t, text, ref in notes if any(a <= d <= b for a, b in spans(text, ref))]


def resolve_dates(text, today=None):
    """Same detection as resolve(), returning date objects."""
    today = today or datetime.date.today(); t = norm(text); out = []
    for m in _DM.finditer(t):
        mi = _month(m.group(2))
        if not mi: continue
        try:
            y = int(m.group(3)) if m.group(3) else today.year
            d = datetime.date(y, mi, int(m.group(1)))
            if not m.group(3) and d < today - datetime.timedelta(days=60): d = datetime.date(y + 1, mi, int(m.group(1)))
        except ValueError: continue
        if d not in out: out.append(d)
    return out
