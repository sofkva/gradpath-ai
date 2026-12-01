import json
from pathlib import Path

PATH = Path(__file__).resolve().parents[1] / "data" / "courses.json"
TERMS = ["Fall", "Spring", "Summer"]


def loadCatalog(path=PATH):
    # read the course file
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    cat = dict()
    for code, c in data.items():
        cat[code] = dict(name=c["name"], credits=c["credits"],
                         prerequisites=list(c.get("prerequisites", list())),
                         offered=list(c.get("offered", ["Fall", "Spring"])),
                         difficulty=c.get("difficulty", 3),
                         source=c.get("source", "team data - verify"))
    return cat


def saveCatalog(cat, path=PATH):
    # only keep real courses, not guessed ones
    keep = {c: v for c, v in cat.items() if not v.get("assumed")}
    Path(path).write_text(json.dumps(keep, indent=2), encoding="utf-8")


def guessCourse(code, credits=3):
    # stand-in for a course the catalog does not know
    return dict(name=code + " (not in catalog)", credits=credits, prerequisites=list(),
                offered=["Fall", "Spring"], difficulty=3, source="assumed", assumed=True)


def withPlaceholders(cat, codes, credits=None):
    # copy of the catalog plus a guess for every unknown course
    credits = credits or dict()
    result = {c: dict(v) for c, v in cat.items()}
    for code in codes:
        if code not in result:
            result[code] = guessCourse(code, credits.get(code, 3))
    for code in list(result):
        for p in result[code]["prerequisites"]:
            if p not in result:
                result[p] = guessCourse(p)
    return result


def toTable(cat):
    # rows for the editable table
    return [dict(Course=c, Name=v["name"], Credits=v["credits"], Difficulty=v["difficulty"],
                 Offered=", ".join(v["offered"]), Prerequisites=", ".join(v["prerequisites"]))
            for c, v in sorted(cat.items()) if not v.get("assumed")]


def fromTable(rows):
    # turn edited rows back into a catalog
    cat = dict()
    for r in rows:
        code = str(r.get("Course") or "").strip().upper()
        if not code:
            continue
        offered = [t.strip().title() for t in str(r.get("Offered") or "").split(",") if t.strip().title() in TERMS]
        prereqs = [p.strip().upper() for p in str(r.get("Prerequisites") or "").split(",") if p.strip()]
        credits = float(r.get("Credits") or 3)
        cat[code] = dict(name=str(r.get("Name") or code), credits=int(credits) if credits.is_integer() else credits,
                         prerequisites=prereqs, offered=offered or ["Fall", "Spring"],
                         difficulty=int(r.get("Difficulty") or 3), source="edited in app")
    return cat
