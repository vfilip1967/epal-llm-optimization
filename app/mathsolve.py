"""Equations of degree 1 and 2 are computed by code; other maths-solving requests are declined (the model gets them wrong)."""
import re, math, unicodedata
from fractions import Fraction as F

DECLINE = ("Δεν λύνω γενικές μαθηματικές ασκήσεις, γιατί μπορεί να κάνω λάθος στους υπολογισμούς. Μπορώ όμως:\n"
           "- να λύσω εξίσωση 1ου ή 2ου βαθμού, π.χ. «λύσε 3x^2+2x-4=0»\n"
           "- να δείξω τη λύση από το επίσημο βιβλίο Άλγεβρας Α΄ Λυκείου, π.χ. «άσκηση 3 της 3.1»")

def _norm(q):
    s = q.lower().replace("²", "^2").replace("**", "^").replace("−", "-").replace("–", "-")
    s = "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c))
    return s.replace("χ", "x")

def _fmt(v):
    return str(v.numerator) if v.denominator == 1 else f"{v.numerator}/{v.denominator}"

def _dec(v):
    return f"{v:.4f}".rstrip("0").rstrip(".").replace(".", ",")

def _side(s):
    """'3x^2+2x+4' -> {2:3, 1:2, 0:4}; None if it holds anything else."""
    out, pos = {0: F(0), 1: F(0), 2: F(0)}, 0
    term = re.compile(r"([+-]?)(\d+(?:[.,]\d+)?)?(x(?:\^([12]))?)?")
    while pos < len(s):
        m = term.match(s, pos)
        if m.end() == pos or not (m.group(2) or m.group(3)) or (pos and not m.group(1)): return None
        c = F(m.group(2).replace(",", ".")) if m.group(2) else F(1)
        out[int(m.group(4) or 1) if m.group(3) else 0] += -c if m.group(1) == "-" else c
        pos = m.end()
    return out if s else None

def _poly(a, b, c):
    s = ""
    for v, x in ((a, "x²"), (b, "x"), (c, "")):
        if not v: continue
        mag = "" if (abs(v) == 1 and x) else _fmt(abs(v))
        s += ((" − " if v < 0 else " + ") if s else ("−" if v < 0 else "")) + mag + x
    return (s or "0") + " = 0"

def _par(v):
    return f"({_fmt(v)})" if v < 0 or v.denominator != 1 else _fmt(v)

def _solve(a, b, c):
    if not a:
        if not b: return f"{_poly(a, b, c)}\n" + ("Ισχύει για κάθε x (ταυτότητα)." if not c else "Είναι αδύνατη: δεν έχει λύση.")
        x = -c / b
        return f"Εξίσωση 1ου βαθμού: {_poly(a, b, c)}\nx = {_fmt(x)}" + ("" if x.denominator == 1 else f" ≈ {_dec(float(x))}")
    d = b * b - 4 * a * c
    t = (f"Εξίσωση 2ου βαθμού: {_poly(a, b, c)}\nα = {_fmt(a)}, β = {_fmt(b)}, γ = {_fmt(c)}\n"
         f"Δ = β² − 4αγ = {_par(b)}² − 4·{_par(a)}·{_par(c)} = {_fmt(d)}\n")
    if d < 0: return t + "Επειδή Δ < 0, η εξίσωση ΔΕΝ έχει πραγματικές λύσεις."
    if d == 0: return t + f"Επειδή Δ = 0, έχει μία διπλή λύση: x = −β/(2α) = {_fmt(-b / (2 * a))}"
    rn, rd = math.isqrt(d.numerator), math.isqrt(d.denominator)
    if rn * rn == d.numerator and rd * rd == d.denominator:
        r = F(rn, rd)
        return t + f"Επειδή Δ > 0, έχει δύο λύσεις x = (−β ± √Δ)/(2α):\nx₁ = {_fmt((-b + r) / (2 * a))}\nx₂ = {_fmt((-b - r) / (2 * a))}"
    r = math.sqrt(d)
    return t + (f"Επειδή Δ > 0, έχει δύο λύσεις x = (−β ± √Δ)/(2α) = ({_fmt(-b)} ± √{_par(d)})/{_par(2 * a)}\n"
                f"x₁ ≈ {_dec((-float(b) + r) / float(2 * a))}\nx₂ ≈ {_dec((-float(b) - r) / float(2 * a))}")

def solve_or_decline(q):
    """Text to answer with, or None if the question is not a request to calculate something."""
    s = _norm(q)
    ask = re.search(r"λυσ|λυση|λυσει|λυνετ|ριζ|βρες|υπολογισ|ποσο κανει|solve", s)
    compact = re.sub(r"(?<=[\dx)])\s*[*·×]\s*(?=x)", "", s)
    compact = re.sub(r"\s*([+\-=^<>≤≥])\s*", r"\1", compact)
    for run in re.findall(r"[0-9x^.,+\-=]{3,}", compact):
        run = run.strip(".,")
        if "x" not in run or not (run.count("=") == 1 or (ask and "x^2" in run)): continue
        left, _, right = run.partition("=")
        l, r = _side(left), _side(right or "0")
        # the whole expression must have been understood: no brackets, fractions or other letters glued to it
        if l and r and not re.search(r"[)(/<>≤≥√]|(?<![α-ω])[a-wyz]\s*=|[a-wy-zψ]\^", compact):
            return _solve(l[2] - r[2], l[1] - r[1], l[0] - r[0])
        return DECLINE
    if re.search(r"(?<![a-z])[xyψ](?![a-z])[^α-ω]{0,20}[=<>≤≥]|[=<>≤≥][^α-ω]{0,20}(?<![a-z])[xyψ](?![a-z])|√", compact): return DECLINE
    if ask and re.search(r"ανισωσ|εξισωσ|ολοκληρωμα|παραγωγ|τριγωνομετρ|\d\s*[*×÷^]\s*\d|ποσο κανει\s*\d", s): return DECLINE
    return None
