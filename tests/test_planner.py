import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.catalog import loadCatalog, withPlaceholders
from core.search import searchPlan, planWithFallback, termAt, termIndex, MODES, ALGORITHMS
from core.analysis import (bottleneckRows, runScenario, delayRisk, pickRequired, transferMatches,
                           approvedTransfers, earliestIndex, finishLabel, dependents)
from core.audit import readAudit, loadDemo
from core.nlp import answerQuestion, findCourses

cat = loadCatalog()

# 1. terms and term numbers
print("term 1:", termAt("Fall", 2027, 1, False), "| with summer:", termAt("Spring", 2027, 1, True))
assert termAt("Fall", 2027, 1, False) == ("Spring", 2028)
assert termAt("Spring", 2027, 1, True) == ("Summer", 2027)
assert termIndex("Spring", 2027, "Fall", 2026, False) == -1

# 2. small catalog: all three algorithms must give a valid plan and the same cost
small = {
    "A": dict(name="A", credits=3, prerequisites=list(), offered=["Fall", "Spring"], difficulty=3),
    "B": dict(name="B", credits=3, prerequisites=["A"], offered=["Fall", "Spring"], difficulty=4),
    "C": dict(name="C", credits=3, prerequisites=["B"], offered=["Spring"], difficulty=5),
    "D": dict(name="D", credits=3, prerequisites=list(), offered=["Fall"], difficulty=2),
}
for mode in MODES:
    costs = dict()
    for algo in ALGORITHMS:
        r = searchPlan(small, ["C", "D"], mode=mode, algorithm=algo, start="Fall", year=2027, target=6, limit=9)
        assert r["status"] == "Solved"
        taken = [c for s in r["semesters"] for c in s["courses"]]
        assert sorted(taken) == ["A", "B", "C", "D"]
        assert r["semesters"][-1]["term"] == "Spring"
        costs[algo] = r["cost"]
    print(mode, "costs:", costs)
    assert abs(costs["UCS"] - costs["A*"]) < 1e-6
    if mode == "fastest":
        assert costs["BFS"] == costs["UCS"]

# 3. prerequisites come before the course that needs them
r = searchPlan(small, ["C"], start="Fall", year=2027, target=6, limit=9)
when = {c: s["index"] for s in r["semesters"] for c in s["courses"]}
print("order:", when)
assert when["A"] < when["B"] < when["C"]

# 4. offered terms: C is spring only
assert r["semesters"][when["C"]]["term"] == "Spring"

# 5. delay and unlock ranking
rows = bottleneckRows(small, ["A", "B", "C", "D"])
print("top bottleneck:", rows[0]["Course"], rows[0]["Unlocks"])
assert rows[0]["Course"] == "A" and rows[0]["Unlocks"] == 2

# 6. reading the real sample report
pdf = Path("/mnt/user-data/uploads/SAA_STD_DS__3_.pdf")
profile = readAudit(pdf.read_bytes()) if pdf.exists() else loadDemo()
print("completed:", len(profile["completed"]), "| in progress:", len(profile["inProgress"]), "| gpa:", profile["gpa"])
assert "CMPSC 131" in profile["completed"] and "CMPSC 441" in profile["inProgress"]
assert "STAT 318" in profile["lowGrades"]
groups = profile["options"]["Data Science Option"]["groups"]
need = pickRequired(groups, cat, set(profile["completed"]))
print("still needed:", need)
assert sorted(need) == ["CMPSC 445", "DS 220", "STAT 462"]


# 7. build plan settings the same way the app does
def settings(**changes):
    done = set(profile["completed"])
    fixed = dict()
    for code, info in profile["inProgress"].items():
        i = termIndex("Spring", 2027, info["term"], info["year"], False)
        if i < 0:
            done.add(code)
        else:
            fixed[code] = i
    credits = {c: v["credits"] for c, v in profile["inProgress"].items()}
    q = dict(cat=withPlaceholders(cat, set(need) | set(profile["inProgress"]), credits), required=set(need), completed=done,
             fixed=fixed, mode="fastest", algorithm="A*", target=15, limit=18, start="Spring", year=2027,
             summer=False, blocked=dict(), horizon=8)
    q.update(changes)
    return q


q = settings()
base = planWithFallback(**q)
for s in base["semesters"]:
    print(s["term"], s["year"], s["credits"], s["courses"])
assert base["status"] == "Solved"
assert finishLabel(base) == "Fall 2027"
assert all(c in base["semesters"][0]["courses"] for c in ["CMPSC 438", "CMPSC 460", "CMPSC 488", "A-I 100"])

# 8. a higher credit limit lets the student finish a term earlier
fast = planWithFallback(**settings(limit=21))
print("limit 21 finishes:", finishLabel(fast))
assert finishLabel(fast) == "Spring 2027"

# 9. what-if: failing an in-progress fall course, delaying a planned course
fail = runScenario(q, "fail", "CMPSC 441", 1, base)
print(fail["text"])
assert fail["revised"]["status"] == "Solved"
assert fail["extra"] >= 1
delay = runScenario(q, "delay", "STAT 462", 1, base)
print(delay["text"])
assert delay["extra"] >= 1
risk = delayRisk(q, base)
print("delay risk:", {c: v["extra"] for c, v in risk.items()})

# 10. earliest term for a course that is not ready yet
print("earliest CMPSC 445:", earliestIndex(q["cat"], "CMPSC 445", q["completed"], q["fixed"], "Spring", 2027, False))

# 11. compare algorithms on the real student
for mode in MODES:
    out = list()
    for algo in ALGORITHMS:
        r = planWithFallback(**settings(mode=mode, algorithm=algo))
        out.append((algo, r["status"], len(r["semesters"]), r["cost"], r["expanded"]))
    print(mode, out)
    assert out[1][3] == out[2][3]

# 12. questions
kids, below, chain = dependents(cat, set(cat))
ctx = dict(cat=q["cat"], q=q, below=below, lowGrades=profile["lowGrades"], plan=lambda: base,
           scenario=lambda kind, code: runScenario(q, kind, code, 1, base)["text"],
           priorities=bottleneckRows(q["cat"], ["CMPSC 445", "DS 220", "STAT 462"]))
for question in ["Can I take CMPSC 445 next semester?", "When is STAT 462 offered?",
                 "What are the prerequisites for CMPSC 445?", "What does CMPSC 441 unlock?",
                 "What if I fail CMPSC 463?", "When will I graduate?", "What should I take next semester?",
                 "Can I take cmpsc445 in the fall?", "what should i take first"]:
    print("Q:", question, "\nA:", answerQuestion(question, ctx))
assert findCourses("can i take cmpsc445", cat) == ["CMPSC 445"]
assert answerQuestion("Can I take CMPSC 445 next semester?", ctx).startswith("Yes")

# 13. transfer credit
top = transferMatches(cat, "Calculus I")[0]
print("transfer:", top)
assert top["Course"] == "MATH 140"
assert transferMatches(cat, "Calculus II")[0]["Course"] == "MATH 141"
mappings = [dict(equivalent="MATH 141", confirmed=False), dict(equivalent="CMPSC 131", confirmed=True)]
assert approvedTransfers(mappings) == {"CMPSC 131"}
print("all checks passed")
