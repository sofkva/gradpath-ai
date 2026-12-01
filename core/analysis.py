import re
from difflib import SequenceMatcher

from core.search import planWithFallback, termAt, courseLoad


# ---------- priorities (bottleneck finder) ----------

def dependents(cat, courses):
    # for each course: direct dependents, all downstream courses, longest chain
    courses = set(courses)
    kids = {c: [x for x in courses if c in cat[x]["prerequisites"]] for c in courses}
    below = dict()
    for c in courses:
        seen = set()
        stack = list(kids[c])
        while stack:
            x = stack.pop()
            if x not in seen:
                seen.add(x)
                stack.extend(kids[x])
        below[c] = seen
    memo = dict()

    def length(c):
        if c not in memo:
            memo[c] = 1 + max([length(k) for k in kids[c]] + [0])
        return memo[c]

    return kids, below, {c: length(c) for c in courses}


def bottleneckRows(cat, courses):
    # courses that block the most later courses come first
    kids, below, chain = dependents(cat, courses)
    rows = list()
    for c in courses:
        early = chain[c] >= 2 or len(below[c]) >= 2
        rows.append({"Course": c, "Name": cat[c]["name"], "Unlocks": len(below[c]), "Chain": chain[c],
                     "Offered": ", ".join(cat[c]["offered"]),
                     "Advice": "Take early" if early else "Flexible",
                     "Blocks": ", ".join(sorted(below[c]))})
    return sorted(rows, key=lambda r: (-r["Chain"], -r["Unlocks"], r["Course"]))


# ---------- explanations ----------

def finishLabel(r):
    if not r or r["status"] != "Solved":
        return "no plan"
    if not r["semesters"]:
        return "already done"
    s = r["semesters"][-1]
    return s["term"] + " " + str(s["year"])


def plannedIndex(r, course):
    # term number where a plan takes this course
    for s in r["semesters"]:
        if course in s["courses"] and course not in s["fixed"]:
            return s["index"]
    return None


def courseNotes(cat, code, q, kids, below):
    # why this course is in the plan
    notes = list()
    if code in q["fixed"]:
        notes.append("Already registered for this term.")
    elif code in q["required"]:
        notes.append("Needed for your degree.")
    elif kids.get(code):
        notes.append("Prerequisite for " + ", ".join(sorted(kids[code])) + ".")
    n = len(below.get(code, ()))
    if n:
        notes.append("Unlocks " + str(n) + " later course(s): " + ", ".join(sorted(below[code])) + ".")
    enabled = [t for t in cat[code]["offered"] if t in ("Fall", "Spring", "Summer")]
    if len(enabled) == 1:
        notes.append("Only offered in " + enabled[0] + ". Missing it costs a full year.")
    return notes


def earliestIndex(cat, code, completed, fixed, start, year, summer):
    # first term this course could be taken, if every prerequisite goes as early as possible
    memo = dict()

    def firstOffered(c, t):
        for i in range(t, t + 8):
            if termAt(start, year, i, summer)[0] in cat[c]["offered"]:
                return i
        return None

    def ready(c):
        if c not in memo:
            t = 0
            for p in cat[c]["prerequisites"]:
                if p in completed:
                    continue
                if p in fixed:
                    t = max(t, fixed[p] + 1)
                    continue
                f = firstOffered(p, ready(p))
                if f is None:
                    memo[c] = None
                    return None
                t = max(t, f + 1)
            memo[c] = t
        return memo[c]

    r = ready(code)
    return None if r is None else firstOffered(code, r)


# ---------- what-if and graduation delay ----------

def impactText(kind, course, base, revised, delay):
    verb = {"delay": "Delaying " + course + " by " + str(delay) + " term(s)",
            "fail": "Failing " + course,
            "drop": "Dropping " + course + " for " + str(delay) + " term(s)"}[kind]
    if revised["status"] != "Solved":
        return verb + " leaves no valid plan inside your latest finish. Raise the latest finish and try again."
    a, b = finishLabel(base), finishLabel(revised)
    extra = len(revised["semesters"]) - len(base["semesters"])
    if extra <= 0 and a == b:
        return verb + " does not change your finish. It stays " + a + "."
    return verb + " moves graduation from " + a + " to " + b + " (+" + str(extra) + " semester(s))."


def runScenario(q, kind, course, delay=1, base=None):
    if kind in ("fail", "drop") and course in q["completed"]:
        raise ValueError("This course has already been completed.")
    # redo the plan after a delay, a failed course, or a dropped course
    base = base or planWithFallback(**q)
    if base["status"] != "Solved":
        raise ValueError("Make a working base plan first.")
    r = dict(q)
    r["horizon"] = q["horizon"] + 4
    r["blocked"] = dict(q.get("blocked") or dict())
    r["fixed"] = dict(q["fixed"])
    r["completed"] = set(q["completed"])
    r["required"] = set(q["required"])
    where = plannedIndex(base, course)
    if kind == "delay":
        if where is None:
            raise ValueError(course + " is not a planned course.")
        r["blocked"][course] = where + delay
    else:
        # failed or dropped: the course is not done and can only be retaken later
        if course in r["fixed"]:
            idx = r["fixed"].pop(course)
        elif course in r["completed"]:
            r["completed"].discard(course)
            idx = -1
        elif where is not None:
            idx = where
        else:
            raise ValueError(course + " is not in your plan or in-progress list.")
        r["required"].add(course)
        r["blocked"][course] = max(0, idx + delay)
    if kind in ("fail", "drop"):
        r["cat"] = {
            c: dict(info)
            for c, info in q["cat"].items()
        }

        for c, info in r["cat"].items():
            if c not in r["fixed"]:
                info["offered"] = (
                    ["Fall", "Spring", "Summer"]
                    if r["summer"]
                    else ["Fall", "Spring"]
                )

        # Find the earliest feasible graduation.
        fast = dict(r)
        fast["mode"] = "fastest"
        fast["algorithm"] = "A*"
        fast["target"] = fast["limit"]

        earliest = planWithFallback(**fast)

        if earliest["status"] == "Solved":
            r["horizon"] = max(
                1, len(earliest["semesters"])
            )

            revised = planWithFallback(**r)

            if revised["status"] != "Solved":
                revised = earliest
        else:
            revised = planWithFallback(**r)
    else:
        revised = planWithFallback(**r)
    before = {c: s["term"] + " " + str(s["year"]) for s in base["semesters"] for c in s["courses"]}
    after = {c: s["term"] + " " + str(s["year"]) for s in revised["semesters"] for c in s["courses"]}
    changes = [{"Course": c, "Before": before.get(c, "-"), "After": after.get(c, "-")}
               for c in sorted(before.keys() | after.keys()) if before.get(c) != after.get(c)]
    extra = len(revised["semesters"]) - len(base["semesters"]) if revised["status"] == "Solved" else None
    return dict(kind=kind, course=course, base=base, revised=revised, extra=extra, changes=changes,
                text=impactText(kind, course, base, revised, delay))


def delayRisk(q, base):
    # what one term of delay does to each planned course
    rows = dict()
    for s in base["semesters"]:
        for c in s["courses"]:
            if c in s["fixed"] or c in rows:
                continue
            try:
                res = runScenario(q, "delay", c, 1, base)
                rows[c] = dict(extra=res["extra"], finish=finishLabel(res["revised"]))
            except ValueError:
                continue
    return rows


# ---------- picking courses for credit groups ----------

def pickRequired(groups, cat, completed):
    # a group lists courses to choose from; take all of them if they fit, else the easiest
    chosen = list()
    for g in groups:
        options = [c for c in g["choices"] if c not in completed and c not in chosen]
        credit = lambda c: cat[c]["credits"] if c in cat else 3
        if sum(credit(c) for c in options) <= g["needed"] + 0.01:
            chosen.extend(options)
            continue
        options.sort(key=lambda c: (cat[c]["difficulty"] if c in cat else 3, c))
        total = 0
        for c in options:
            if total >= g["needed"]:
                break
            chosen.append(c)
            total += credit(c)
    return chosen


def creditAdvice(credits):
    if credits < 12:
        return "Below 12 credits: not full-time. Check financial aid."
    if credits > 19:
        return "Above 19 credits: needs overload approval."
    return ""


# ---------- transfer credit ----------

STOP = {"introduction", "intro", "to", "of", "and", "the", "for", "in", "a", "an"}
ROMAN = {"i": "1", "ii": "2", "iii": "3", "iv": "4"}


def words(text):
    out = list()
    for w in re.findall(r"[a-z0-9]+", text.lower()):
        w = ROMAN.get(w, w)
        if w not in STOP:
            out.append(w)
    return out


def transferMatches(cat, title, credits=None):
    # rank university courses by how close the title is
    a = words(title)
    rows = list()
    for code, c in cat.items():
        if c.get("assumed"):
            continue
        b = words(c["name"])
        if not a or not b:
            continue
        overlap = len(set(a) & set(b)) / len(set(a))
        like = SequenceMatcher(None, " ".join(a), " ".join(b)).ratio()
        score = 0.6 * overlap + 0.4 * like
        note = ""
        if credits and credits < c["credits"] - 0.01:
            score *= 0.85
            note = "fewer credits than " + code
        rows.append({"Course": code, "Title": c["name"], "Match": round(score * 100), "Note": note})
    return sorted(rows, key=lambda r: -r["Match"])[:5]


def approvedTransfers(mappings):
    # only confirmed matches count
    return {m["equivalent"] for m in mappings if m["confirmed"]}


def pickScheduledRequired(groups, cat, completed,
                          fixed, start, year, summer,
                          limit, target, horizon, mode):

    from itertools import combinations
    from core.search import searchPlan

    candidates = [set()]
    completed = set(completed)

    for g in groups:
        needed = float(g["needed"])

        if needed <= 0:
            continue

        expanded = []

        for chosen in candidates:
            options = [
                c for c in dict.fromkeys(g["choices"])
                if c in cat
                and c not in completed
                and c not in chosen
                and c not in fixed
            ]

            def priority(c):
                try:
                    earliest = earliestIndex(
                        cat, c, completed, fixed,
                        start, year, summer
                    )
                except (KeyError, TypeError, RecursionError):
                    earliest = None

                return (
                    bool(cat[c].get("assumed")),
                    earliest if earliest is not None else 999,
                    cat[c]["difficulty"],
                    c
                )

            options.sort(key=priority)
            options = options[:15]

            selections = []

            for n in range(1, len(options) + 1):
                for combo in combinations(options, n):
                    credits = sum(
                        cat[c]["credits"] for c in combo
                    )

                    if credits >= needed - 0.01:
                        selections.append((
                            sum(bool(cat[c].get("assumed"))
                                for c in combo),
                            credits - needed,
                            sum(priority(c)[1] for c in combo),
                            combo
                        ))

                if len(selections) >= 80:
                    break

            selections.sort()

            for entry in selections[:20]:
                expanded.append(chosen | set(entry[-1]))

        if not expanded:
            return pickRequired(groups, cat, completed)

        candidates = expanded[:30]

    best = None
    bestScore = None

    for selected in candidates:
        try:
            result = searchPlan(
                cat=cat,
                required=selected,
                completed=completed,
                fixed=fixed,
                start=start,
                year=year,
                summer=summer,
                limit=limit,
                target=target,
                horizon=horizon,
                mode=mode,
                algorithm="A*",
                maxStates=3000
            )
        except (ValueError, KeyError, RecursionError):
            continue

        if result["status"] != "Solved":
            continue

        semesters = result["semesters"]

        loads = [
            s["credits"] for s in semesters
            if s["term"] != "Summer"
        ]

        shortage = sum(
            max(0, 12 - credits) ** 2
            for credits in loads
        )

        balance = sum(
            (credits - target) ** 2
            for credits in loads
        )

        assumed = sum(
            bool(cat[c].get("assumed"))
            for c in selected
        )

        score = (
            len(semesters),
            assumed,
            shortage,
            balance,
            result["cost"]
        )

        if bestScore is None or score < bestScore:
            bestScore = score
            best = selected

    if best is None:
        return pickRequired(groups, cat, completed)

    return sorted(best)


def runMultipleScenarios(q, kind, courses, delay=1, base=None):

    from core.search import searchPlan

    base = base or planWithFallback(**q)

    if base["status"] != "Solved":
        raise ValueError("Generate a valid semester plan first.")

    courses = list(dict.fromkeys(courses))

    if not courses:
        raise ValueError("Select at least one course.")

    r = dict(q)
    r["fixed"] = dict(q["fixed"])
    r["completed"] = set(q["completed"])
    r["required"] = set(q["required"])
    r["blocked"] = dict(q.get("blocked") or {})
    r["horizon"] = q["horizon"] + 4

    r["cat"] = {
        c: dict(info)
        for c, info in q["cat"].items()
    }

    originalTerms = {}

    for sem in base["semesters"]:
        for code in sem["courses"]:
            originalTerms[code] = sem["index"]

    for code in courses:

        if code in r["completed"]:
            raise ValueError(
                code + " has already been completed."
            )

        if code not in originalTerms:
            raise ValueError(
                code + " is not in your current or future plan."
            )

        idx = originalTerms[code]

        r["fixed"].pop(code, None)
        r["required"].add(code)

        r["blocked"][code] = max(
            r["blocked"].get(code, 0),
            idx + (1 if kind == "fail" else delay)
        )

    # Availability is provisional.
    for code, info in r["cat"].items():
        if code not in r["fixed"]:
            info["offered"] = (
                ["Fall", "Spring", "Summer"]
                if r["summer"]
                else ["Fall", "Spring"]
            )

    # Find the earliest feasible graduation first.
    fast = dict(r)
    fast["mode"] = "fastest"
    fast["algorithm"] = "A*"
    fast["target"] = fast["limit"]

    earliest = searchPlan(**fast)

    if earliest["status"] == "Solved":

        r["horizon"] = max(
            1, len(earliest["semesters"])
        )

        revised = searchPlan(**r)

        if revised["status"] != "Solved":
            revised = earliest

    else:
        revised = searchPlan(**r)

    before = {
        c: sem["term"] + " " + str(sem["year"])
        for sem in base["semesters"]
        for c in sem["courses"]
    }

    after = {
        c: sem["term"] + " " + str(sem["year"])
        for sem in revised["semesters"]
        for c in sem["courses"]
    }

    changes = [
        {
            "Course": c,
            "Before": before.get(c, "-"),
            "After": after.get(c, "-")
        }
        for c in sorted(before.keys() | after.keys())
        if before.get(c) != after.get(c)
    ]

    extra = None

    if revised["status"] == "Solved":
        extra = max(
            0,
            len(revised["semesters"])
            - len(base["semesters"])
        )

    return dict(
        kind=kind,
        courses=courses,
        base=base,
        revised=revised,
        extra=extra,
        changes=changes,
        originalTerms=originalTerms
    )
