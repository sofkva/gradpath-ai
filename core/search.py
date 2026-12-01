from collections import deque
from heapq import heappush, heappop
from itertools import combinations, count
from math import ceil, inf
from time import perf_counter

MODES = ["fastest", "balanced", "lowest workload"]
ALGORITHMS = ["BFS", "UCS", "A*"]


def termList(summer):
    # terms we plan in, in calendar order
    return ["Spring", "Summer", "Fall"] if summer else ["Spring", "Fall"]


def termAt(start, year, i, summer):
    # name and year of the i-th term after the start
    terms = termList(summer)
    j = terms.index(start) + i
    return terms[j % len(terms)], year + j // len(terms)


def termIndex(start, year, term, termYear, summer):
    # how many terms after the start this term is (negative = before)
    terms = termList(summer)
    if term not in terms:
        return None
    return (termYear - year) * len(terms) + terms.index(term) - terms.index(start)


def neededCourses(cat, required, skip):
    # every course we must still take, prerequisites included
    needed = set()
    active = set()

    def visit(c):
        if c in skip or c in needed:
            return
        if c in active:
            raise ValueError("prerequisite loop at " + c)
        if c not in cat:
            raise ValueError("course not in catalog: " + c)
        active.add(c)
        for p in cat[c]["prerequisites"]:
            visit(p)
        active.remove(c)
        needed.add(c)

    for c in required:
        visit(c)
    return needed


def courseLoad(cat, c):
    # workload of one course: difficulty scaled by credits
    return cat[c]["difficulty"] * cat[c]["credits"] / 3


def termCost(cat, courses, mode, target):
    # cost of one semester, depends on the planning mode
    if mode == "fastest":
        return 1.0
    credits = sum(cat[c]["credits"] for c in courses)
    if mode == "balanced":
        # no more than two hard courses in one term
        hard = sum(1 for c in courses if cat[c]["difficulty"] >= 4)
        # Prioritize graduation speed and full-time enrollment.
        underload = max(0, 12 - credits)
        imbalance = (credits - target) ** 2

        return (
            1000
            + 10 * underload ** 2
            + 0.5 * imbalance
            + 0.6 * max(0, hard - 2)
        )
    # lowest workload: heavy terms cost a lot (squared), so work spreads out
    load = sum(courseLoad(cat, c) for c in courses)
    return 0.5 + load ** 2 / 10


def estimate(cat, left, fixed, i, limit, mode, horizon):
    # A* guess of the cost still to pay, never too high
    if not left:
        return 0.0
    memo = dict()

    def depth(c):
        if c not in memo:
            if c in fixed:
                memo[c] = fixed[c] - i + 1
            else:
                memo[c] = 1 + max([depth(p) for p in cat[c]["prerequisites"] if p in left] + [0])
        return memo[c]

    # fewest terms left: longest prerequisite chain or the credit pile
    chain = max(depth(c) for c in left)
    pile = ceil(sum(cat[c]["credits"] for c in left) / limit)
    fewest = max(chain, pile)
    if i + fewest > horizon:
        return inf
    if mode == "balanced":
        return 1000.0 * fewest

    if mode != "lowest workload":
        return float(fewest)
    # best case for workload: spread the load evenly over n terms
    total = sum(courseLoad(cat, c) for c in left)
    return min(n * 0.5 + total ** 2 / (10 * n) for n in range(fewest, horizon - i + 1))


def checkInputs(cat, needed, limit, summer):
    enabled = set(termList(summer))
    for c in needed:
        if cat[c]["credits"] > limit:
            raise ValueError(c + " has more credits than your term limit")
        if not set(cat[c]["offered"]) & enabled:
            raise ValueError(c + " is not offered in the terms you turned on")


def searchPlan(cat, required, completed=(), fixed=None, mode="balanced", algorithm="A*",
               target=15, limit=18, start="Spring", year=2027, summer=False,
               blocked=None, horizon=8, maxStates=6000):
    if not 1 <= target <= limit <= 24:
        raise ValueError("Choose 1 <= preferred credits <= maximum credits <= 24.")
    if algorithm not in ALGORITHMS:
        raise ValueError("Unknown algorithm")
    if start not in termList(summer):
        raise ValueError("Turn on summer terms to start in summer.")
    clock = perf_counter()
    fixed = dict(fixed or dict())
    blocked = blocked or dict()
    done0 = frozenset(completed)

    # courses to schedule: needed ones plus already registered ones
    needed = neededCourses(cat, required, done0 | set(fixed))
    checkInputs(cat, needed, limit, summer)
    everything = needed | set(fixed)
    unlocks = {c: sum(1 for x in everything if c in cat[x]["prerequisites"]) for c in everything}

    initial = (done0, 0)
    best = {initial: 0}
    parent = dict()
    serial = count()
    expanded = 0
    peak = 1
    pruned = False
    trace = list()

    seenGuess = dict()

    def guess(done, i):
        # remember estimates, the same state is reached many ways
        if algorithm != "A*":
            return 0.0
        if (done, i) not in seenGuess:
            seenGuess[(done, i)] = estimate(cat, everything - done, fixed, i, limit, mode, horizon)
        return seenGuess[(done, i)]

    if algorithm == "BFS":
        frontier = deque([initial])
    else:
        frontier = [(guess(done0, 0), 0, next(serial), initial)]

    def build(state, status):
        # walk back through the parents to get the plan
        plan = list()
        s = state
        while s != initial:
            s, sem = parent[s]
            plan.append(sem)
        plan.reverse()
        cost = sum(termCost(cat, sem["courses"], mode, target) for sem in plan)
        return dict(algorithm=algorithm, mode=mode, status=status, semesters=plan,
                    cost=round(cost, 3), expanded=expanded, peak=peak,
                    runtime=perf_counter() - clock, pruned=pruned, trace=trace, note="")

    while frontier and expanded < maxStates:
        if algorithm == "BFS":
            state = frontier.popleft()
            g = best[state]
        else:
            f, g, _, state = heappop(frontier)
            if g > best[state] + 1e-9:
                continue
        done, i = state
        left = everything - done
        if not left:
            return build(state, "Solved")
        if i >= horizon:
            continue
        expanded += 1
        term, yr = termAt(start, year, i, summer)
        if len(trace) < 200:
            trace.append({"Step": expanded, "Term": term + " " + str(yr), "Done": len(done & everything),
                          "Left": len(left), "g": round(g, 3), "Frontier": len(frontier)})

        # courses already registered for this term must be in it
        forced = sorted(c for c in fixed if fixed[c] == i and c not in done)
        forcedCredits = sum(cat[c]["credits"] for c in forced)
        room = limit - forcedCredits

        # courses we could add: prerequisites done, offered now, not blocked
        eligible = [c for c in left if c not in fixed and set(cat[c]["prerequisites"]) <= done
                    and term in cat[c]["offered"] and i >= blocked.get(c, 0)]
        eligible.sort(key=lambda c: (-unlocks[c], c))
        if len(eligible) > 9:
            pruned = True
            eligible = eligible[:9]

        # every combination of eligible courses that fits the credit limit
        bundles = list()
        for n in range(len(eligible) + 1):
            for bundle in combinations(eligible, n):
                credits = sum(cat[c]["credits"] for c in bundle)
                if credits <= room:
                    bundles.append((bundle, credits))

        # fastest mode: adding a course never hurts, so keep only full terms
        if mode == "fastest":
            bundles = [b for b in bundles
                       if not any(c not in b[0] and cat[c]["credits"] <= room - b[1] for c in eligible)]
        if mode == "balanced":
            bundles.sort(key=lambda b: (
                termCost(cat, forced + list(b[0]), mode, target),
                b[0]
            ))
        else:
            bundles.sort(key=lambda b: (
                abs(b[1] + forcedCredits - target), b[0]
            ))

        # too many choices: keep the 40 most promising for this mode
        if len(bundles) > 40:
            pruned = True
            if mode == "lowest workload":
                bundles.sort(key=lambda b: (termCost(cat, forced + list(b[0]), mode, target), b[0]))
            bundles = bundles[:40]

        for bundle, credits in bundles:
            courses = forced + list(bundle)
            child = (done | frozenset(courses), i + 1)
            step = 1 if algorithm == "BFS" else termCost(cat, courses, mode, target)
            ng = g + step
            if ng >= best.get(child, inf) - 1e-9:
                continue
            h = guess(child[0], child[1])
            if h == inf:
                continue
            best[child] = ng
            sem = dict(term=term, year=yr, index=i, courses=courses, fixed=forced,
                       credits=credits + forcedCredits)
            parent[child] = (state, sem)
            if algorithm == "BFS":
                frontier.append(child)
            else:
                heappush(frontier, (ng + h, ng, next(serial), child))
        peak = max(peak, len(frontier))

    status = "Search limit reached" if frontier else "No plan within your latest finish"
    return dict(algorithm=algorithm, mode=mode, status=status, semesters=list(), cost=None,
                expanded=expanded, peak=peak, runtime=perf_counter() - clock, pruned=pruned,
                trace=trace, note="")


def greedyPlan(cat, required, completed=(), fixed=None, mode="balanced", algorithm="A*",
               target=15, limit=18, start="Spring", year=2027, summer=False,
               blocked=None, horizon=8, **ignored):
    # backup plan: each term take the courses that unlock the most
    clock = perf_counter()
    fixed = dict(fixed or dict())
    blocked = blocked or dict()
    done = set(completed)
    needed = neededCourses(cat, required, done | set(fixed))
    checkInputs(cat, needed, limit, summer)
    everything = needed | set(fixed)
    unlocks = {c: sum(1 for x in everything if c in cat[x]["prerequisites"]) for c in everything}
    plan = list()
    idle = 0
    i = 0
    while everything - done and i < 30 and idle < 4:
        term, yr = termAt(start, year, i, summer)
        forced = sorted(c for c in fixed if fixed[c] == i and c not in done)
        credits = sum(cat[c]["credits"] for c in forced)
        eligible = [c for c in everything - done if c not in fixed and set(cat[c]["prerequisites"]) <= done
                    and term in cat[c]["offered"] and i >= blocked.get(c, 0)]
        eligible.sort(key=lambda c: (-unlocks[c], c))
        courses = list(forced)

        # fill up to the preferred credits, always take one if nothing fits
        for c in eligible:
            cr = cat[c]["credits"]
            if credits + cr <= target or (not courses and credits + cr <= limit):
                courses.append(c)
                credits += cr
        idle = idle + 1 if not courses and not any(v > i for v in fixed.values()) else 0
        plan.append(dict(term=term, year=yr, index=i, courses=courses, fixed=forced, credits=credits))
        done |= set(courses)
        i += 1
    if everything - done:
        return dict(algorithm="Greedy", mode=mode, status="No plan within your latest finish", semesters=list(),
                    cost=None, expanded=0, peak=0, runtime=perf_counter() - clock, pruned=False, trace=list(), note="")
    cost = sum(termCost(cat, s["courses"], mode, target) for s in plan)
    return dict(algorithm="Greedy", mode=mode, status="Solved", semesters=plan, cost=round(cost, 3),
                expanded=0, peak=0, runtime=perf_counter() - clock, pruned=False, trace=list(),
                note="Search limit reached, so this plan came from a greedy backup. It may not be the best one.")


def planWithFallback(**kw):
    # search first, greedy backup if the search ran out of room
    r = searchPlan(**kw)
    if r["status"] == "Search limit reached":
        g = greedyPlan(**kw)
        if g["status"] == "Solved":
            return g
    return r
