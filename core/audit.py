import json
import re
from pathlib import Path

import pymupdf

TERM_NAMES = {"FA": "Fall", "SP": "Spring", "SU": "Summer"}
PASSING = {"A+", "A", "A-", "B+", "B", "B-", "C+", "C", "C-", "D+", "D", "P", "S", "TR", "TE"}
LOW = {"D", "D+"}
DEMO = Path(__file__).resolve().parents[1] / "data" / "demo_profile.json"

# one line of the course history table
HISTORY = re.compile(
    r"(?P<code>[A-Z]{1,7}(?:-[A-Z]{1,3})?\s+\d{1,3}[A-Z]?)\s+(?P<title>.{1,60}?)\s+"
    r"(?P<credits>\d+\.\d{2})\s+(?P<term>FA|SP|SU)\s+(?P<year>\d{4})"
    r"(?:\s+(?P<grade>A[+-]?|B[+-]?|C[+-]?|D[+-]?|F|LD|W|DF|P|S|U|TR|TE))?\s+(?P<kind>EN|IP|TR|TE)\b")
UNITS = re.compile(r"Units:\s*([\d.]+) required,\s*([\d.]+) used,\s*([\d.]+) needed")
CODES = re.compile(r"[A-Z]{1,7}(?:-[A-Z]{1,3})?\s+\d{1,3}[A-Z]?")
LIST = re.compile(r"Course List:\s*((?:[A-Z]{1,7}(?:-[A-Z]{1,3})?\s+\d{1,3}[A-Z]?\s*[,;]?\s*(?:or\s+|and\s+)?)+)")
OPTION = re.compile(r"(?m)^\s*([A-Z][A-Za-z ]+ Option) - (CMPAB_[\w-]+)\s*$")


def readText(data):
    # the report has two columns per page, so read left then right
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        parts = list()
        for p in doc:
            w, h = p.rect.width, p.rect.height
            for a, b in [(0, w / 2), (w / 2, w)]:
                parts.append(p.get_text(clip=pymupdf.Rect(a, 50, b, h - 32), sort=True))
    return "\n".join(parts)


def readHeader(data):
    # gpa and level sit in the page header, which readText cuts off
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        top = doc[0].get_text()
    gpa = re.search(r"Cum GPA:\s*([\d.]+)", top)
    level = re.search(r"Level:\s*([^\n]+)", top)
    return (float(gpa.group(1)) if gpa else None), (level.group(1).strip() if level else "")


def readHistory(text):
    # course history section, flattened so wrapped titles still match
    if "Course History" not in text:
        raise ValueError("This does not look like a LionPATH What-if report (no Course History found).")
    flat = re.sub(r"\s+", " ", text.split("Course History", 1)[1])
    attempts = dict()
    for m in HISTORY.finditer(flat):
        code = re.sub(r"\s+", " ", m.group("code"))
        attempts.setdefault(code, list()).append(dict(
            credits=float(m.group("credits")), term=TERM_NAMES[m.group("term")], year=int(m.group("year")),
            grade=m.group("grade") or m.group("kind"), kind=m.group("kind")))
    return attempts


def readGaps(text):
    # requirement blocks marked Not Satisfied, with the courses to pick from
    heads = [(m.start(), m.group(1), m.group(2)) for m in OPTION.finditer(text)]
    gaps = list()
    for m in re.finditer(r"Not Satisfied", text):
        tail = text[m.end():]
        end = re.search(r"\n\s*(?:Not )?Satisfied", tail)
        block = tail[:end.start()] if end else tail[:1500]
        u = UNITS.search(block)
        if not u or float(u.group(3)) <= 0:
            continue
        before = [ln.strip() for ln in text[:m.start()].splitlines() if ln.strip()]
        listing = LIST.search(block)
        choices = list()
        if listing:
            choices = list(dict.fromkeys(re.sub(r"\s+", " ", c) for c in CODES.findall(listing.group(1))))
        owner = [h for h in heads if h[0] < m.start()]
        gaps.append(dict(name=before[-1] if before else "Requirement", needed=float(u.group(3)),
                         choices=choices, option=owner[-1][2] if owner else "All"))
    return gaps, heads


def readTotals(text, heads):
    # credits still missing for the whole degree, per option
    totals = dict()
    for k, (pos, name, code) in enumerate(heads):
        stop = heads[k + 1][0] if k + 1 < len(heads) else len(text)
        found = [float(n) for r, used, n in UNITS.findall(text[pos:stop]) if float(r) >= 100]
        totals[name] = found[-1] if found else None
    return totals


def readAudit(data):
    text = readText(data)
    attempts = readHistory(text)
    completed = dict()
    inProgress = dict()
    lowGrades = list()
    for code, rows in attempts.items():
        passed = [r for r in rows if r["grade"] in PASSING]
        if passed:
            last = passed[-1]
            completed[code] = dict(credits=last["credits"], grade=last["grade"],
                                   term=last["term"] + " " + str(last["year"]))
            if last["grade"] in LOW:
                lowGrades.append(code)
        elif any(r["kind"] == "IP" for r in rows):
            r = [r for r in rows if r["kind"] == "IP"][-1]
            inProgress[code] = dict(credits=r["credits"], term=r["term"], year=r["year"])
    gaps, heads = readGaps(text)
    totals = readTotals(text, heads)
    options = dict()
    for pos, name, code in heads:
        options[name] = dict(code=code, groups=[g for g in gaps if g["option"] in (code, "All")],
                             totalNeeded=totals.get(name))
    if not options:
        options["Degree"] = dict(code="", groups=gaps, totalNeeded=None)
    gpa, level = readHeader(data)
    req = re.search(r"Req Term\s+Undergraduate Career\s+(Spring|Summer|Fall)\s+(\d{4})", text)
    return dict(source="LionPATH What-if report", gpa=gpa,
                level=level, completed=completed,
                inProgress=inProgress, lowGrades=sorted(lowGrades), options=options,
                startTerm=req.group(1) if req else "Fall", startYear=int(req.group(2)) if req else 2027)


def loadDemo():
    return json.loads(DEMO.read_text(encoding="utf-8"))
