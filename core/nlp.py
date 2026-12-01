import re

from core.search import termAt
from core.analysis import earliestIndex, finishLabel

# intents in order, first match wins
INTENTS = [
    ("fail", r"\b(fail|failed|failing|drop|dropped|withdraw|delay|postpone|skip|push back|put off|retake)\b"),
    ("canTake", r"\b(can i take|could i take|am i able|eligible|allowed to take|can i register|can i enroll|ready for|can i do)\b"),
    ("graduate", r"\b(graduate|graduation|when will i finish|how long|when am i done)\b"),
    ("prereq", r"\b(prereq|prerequisite|prerequisites|need before|before i take|required before)\b"),
    ("unlocks", r"\b(unlock|unlocks|lead to|open up|opens|depends on|blocks|what comes after)\b"),
    ("offered", r"\b(offered|available|what term|which term|which semester|when is|when does)\b"),
    ("hard", r"\b(hard|difficult|difficulty|workload|easy|how many credits|credits is)\b"),
    ("priority", r"\b(first|early|priority|bottleneck|important)\b"),
    ("remaining", r"\b(left|remaining|still need|what do i need|what should i take|take next|next semester)\b"),
]
HELP = ("Try: *Can I take CMPSC 445 next semester?*, *When is STAT 462 offered?*, "
        "*What are the prerequisites for CMPSC 445?*, *What does CMPSC 441 unlock?*, "
        "*What if I fail CMPSC 463?*, *When will I graduate?*, *What should I take first?*")


def findCourses(question, cat):
    # course codes like "cmpsc 445" or "cmpsc445", or course names
    q = question.lower()
    found = list()
    for m in re.finditer(r"\b([a-z]{1,7}(?:-[a-z]{1,3})?)\s*-?\s*(\d{1,3}[a-z]?)\b", q):
        code = (m.group(1) + " " + m.group(2)).upper()
        if code in cat and code not in found:
            found.append(code)
    for code, c in cat.items():
        if c["name"].lower() in q and code not in found:
            found.append(code)
    return found


def findIntent(question):
    q = question.lower()
    for name, pattern in INTENTS:
        if re.search(pattern, q):
            return name
    return None


def wantedTerm(question):
    m = re.search(r"\b(fall|spring|summer)\b", question.lower())
    return m.group(1).title() if m else None


def label(q, i):
    t, y = termAt(q["start"], q["year"], i, q["summer"])
    return t + " " + str(y)


def termNumber(q, name):
    # the next planning term with this name
    for i in range(6):
        if termAt(q["start"], q["year"], i, q["summer"])[0] == name:
            return i
    return None


def canTake(code, question, ctx):
    cat, q = ctx["cat"], ctx["q"]
    c = cat[code]
    name = wantedTerm(question)
    i = 0 if name is None else termNumber(q, name)
    if i is None:
        return "That term is not in your plan. Summer terms are not included in generated plans."
    if code in q["completed"]:
        return "You already finished " + code + "."
    if code in q["fixed"]:
        return code + " is already on your schedule for " + label(q, q["fixed"][code]) + "."
    problems = list()
    for p in c["prerequisites"]:
        if p in q["completed"] or (p in q["fixed"] and q["fixed"][p] < i):
            continue
        if p in q["fixed"]:
            problems.append(p + " is still in progress in " + label(q, q["fixed"][p]))
        else:
            problems.append("you have not finished " + p)
    term = termAt(q["start"], q["year"], i, q["summer"])[0]
    if term not in c["offered"]:
        problems.append(code + " is not offered in " + term + " (offered " + ", ".join(c["offered"]) + ")")
    if not problems:
        text = "Yes. You meet the prerequisites and " + code + " is offered in " + label(q, i) + "."
        weak = [p for p in c["prerequisites"] if p in ctx["lowGrades"]]
        if weak:
            text += " Careful: your grade in " + ", ".join(weak) + " is low. Some courses need a C or higher."
        return text
    text = "Not yet, because " + "; ".join(problems) + "."
    e = earliestIndex(cat, code, q["completed"], q["fixed"], q["start"], q["year"], q["summer"])
    if e is not None:
        text += " Earliest you can take it: " + label(q, e) + "."
    return text


def answerQuestion(question, ctx):
    # ctx has: cat, q (plan settings), below (course -> downstream courses), lowGrades, plan(), scenario()
    cat, q = ctx["cat"], ctx["q"]
    intent = findIntent(question)

    if intent not in ("fail", "unlocks", "graduate"):
        advisory = academicAdvisor(question, ctx)
        if advisory is not None:
            return advisory
    courses = findCourses(question, cat)
    if intent is None:
        return "I did not get that. " + HELP
    needsCourse = {"fail", "canTake", "prereq", "unlocks", "offered", "hard"}
    if intent in needsCourse and not courses:
        return "Which course? Use a code like CMPSC 445."
    code = courses[0] if courses else None

    if intent == "canTake":
        return canTake(code, question, ctx)

    if intent == "prereq":
        pre = cat[code]["prerequisites"]
        if not pre:
            return code + " has no prerequisites in the catalog."
        marks = [p + (" (done)" if p in q["completed"] else " (in progress)" if p in q["fixed"] else " (not done)")
                 for p in pre]
        return code + " needs: " + ", ".join(marks) + "."

    if intent == "unlocks":
        below = ctx["below"].get(code, set())
        if not below:
            return "Nothing in the catalog depends on " + code + "."
        return code + " unlocks " + str(len(below)) + " course(s): " + ", ".join(sorted(below)) + "."

    if intent == "offered":
        c = cat[code]
        text = code + " is offered in " + ", ".join(c["offered"]) + "."
        for i in range(6):
            if termAt(q["start"], q["year"], i, q["summer"])[0] in c["offered"]:
                text += " Next time: " + label(q, i) + "."
                break
        return text

    if intent == "hard":
        c = cat[code]
        return (code + " is " + str(c["credits"]) + " credits, difficulty " + str(c["difficulty"]) + " out of 5.")

    if intent == "fail":
        kind = "fail" if re.search(r"fail|retake", question.lower()) else "drop" if re.search(r"drop|withdraw", question.lower()) else "delay"
        return ctx["scenario"](kind, code)

    plan = ctx["plan"]()
    if intent == "graduate":
        if plan["status"] != "Solved":
            return "No plan fits your settings: " + plan["status"] + "."
        return "Your plan finishes in " + finishLabel(plan) + " (" + str(len(plan["semesters"])) + " semester(s))."

    if intent == "remaining":
        if plan["status"] != "Solved" or not plan["semesters"]:
            return "Nothing left to plan."
        first = plan["semesters"][0]
        new = [c for c in first["courses"] if c not in first["fixed"]]
        text = "Next term (" + first["term"] + " " + str(first["year"]) + "): " + (", ".join(new) or "no new courses") + "."
        if first["fixed"]:
            text += " Already registered: " + ", ".join(first["fixed"]) + "."
        return text

    # priority
    rows = ctx["priorities"]
    if not rows:
        return "No courses left to rank."
    top = [r for r in rows if r["Unlocks"] > 0][:3]
    if top:
        return "Take these early: " + "; ".join(r["Course"] + " (unlocks " + str(r["Unlocks"]) + ")" for r in top) + "."
    # nothing blocks anything, so the risk is courses with one offering per year
    once = [r["Course"] + " (" + r["Offered"] + " only)" for r in rows if "," not in r["Offered"]]
    if once:
        return "None of your remaining courses unlock others. Watch the ones offered once a year: " + ", ".join(once) + "."
    return "None of your remaining courses unlock others, so order is flexible."


# ---------- Academic Advisor ----------

from functools import lru_cache
import requests
from bs4 import BeautifulSoup

BULLETIN = (
    "https://bulletins.psu.edu/"
    "university-course-descriptions/undergraduate/"
)

GEN_ED = (
    "https://bulletins.psu.edu/undergraduate/"
    "general-education/course-lists/"
)

LIONPATH = "https://public.lionpath.psu.edu/"


@lru_cache(maxsize=128)
def officialCourses(subject):
    url = BULLETIN + subject.lower() + "/"

    try:
        response = requests.get(
            url,
            timeout=12,
            headers={"User-Agent": "GradPath Academic Planner"}
        )
        response.raise_for_status()

        soup = BeautifulSoup(response.text, "html.parser")
        courses = {}

        for block in soup.select(".courseblock"):
            title = block.select_one(".courseblocktitle")

            if title is None:
                continue

            text = title.get_text(" ", strip=True)

            match = re.search(
                r"\b([A-Z]{2,8}\s+\d{1,3}[A-Z]?)\b",
                text
            )

            if not match:
                continue

            code = " ".join(match.group(1).split())

            courses[code] = {
                "title": text,
                "details": block.get_text("\n", strip=True),
                "url": url
            }

        return courses

    except requests.RequestException:
        return None


def academicAdvisor(question, ctx):

    cat = ctx["cat"]
    q = ctx["q"]
    profile = ctx.get("profile", {})
    groups = ctx.get("groups", [])

    text = question.lower()

    remaining = [
        g for g in groups
        if float(g.get("needed", 0)) > 0
    ]

    def alternatives(exclude=None):
        output = []

        for g in remaining:
            for code in g.get("choices", []):
                if code == exclude:
                    continue
                if code in q["completed"] or code in q["fixed"]:
                    continue
                if code not in cat or cat[code].get("assumed"):
                    continue

                output.append(
                    code + " - " + cat[code]["name"]
                )

        return list(dict.fromkeys(output))[:5]

    if re.search(
        r"full.time|12 credits|gen ed|general education",
        text
    ) and not re.search(r"[a-z]{2,8}\s*\d{2,3}", text):

        lines = ["### Academic recommendations"]

        if remaining:
            lines.append("Your outstanding requirements:")

            for g in remaining:
                lines.append(
                    "- " + g["name"] + ": "
                    + str(g["needed"]) + " credits"
                )

        choices = alternatives()

        if choices:
            lines.append("**Potential courses to consider:**")
            lines.extend("- " + c for c in choices)

        lines.append(
            "Prioritize courses that satisfy outstanding "
            "degree requirements rather than unnecessary electives."
        )

        lines.append(
            "Confirm Abington availability and prerequisites "
            "before registering."
        )

        lines.append(
            "[Official General Education courses]("
            + GEN_ED + ")"
        )

        lines.append(
            "[Check Abington in LionPATH]("
            + LIONPATH + ")"
        )

        return "\n\n".join(lines)

    match = re.search(
        r"\b([a-z]{2,8})\s*-?\s*(\d{1,3}[a-z]?)\b",
        text
    )

    if not match:
        subject_match = re.search(
            r"(?:take|about|offered|available)\s+([a-z]{2,8})\b",
            text
        )

        if subject_match:
            subject = subject_match.group(1).upper()
            results = officialCourses(subject)

            if results:
                lines = [
                    "### " + subject + " courses",
                    "Please specify a course number."
                ]

                lines.extend(
                    "- " + v["title"]
                    for v in list(results.values())[:15]
                )

                lines.append(
                    "These are Penn State Bulletin courses. "
                    "Abington semester availability must be verified."
                )

                return "\n\n".join(lines)

        return None

    code = (
        match.group(1) + " " + match.group(2)
    ).upper()

    official = officialCourses(match.group(1))

    record = official.get(code) if official else None
    local = cat.get(code)

    if not record and not local:
        return (
            "I could not verify " + code
            + " in the available course information. "
            "Check the official Bulletin or LionPATH."
        )

    lines = ["### " + code]

    if record:
        lines.append("**Official course information**")
        lines.append(record["title"])
        lines.append(record["details"])

        lines.append(
            "[Official course description]("
            + record["url"] + ")"
        )

    elif local:
        lines.append(local["name"])
        lines.append(
            "Official Bulletin information could not be verified."
        )

    lines.append("### Your academic eligibility")

    if code in q["completed"]:
        lines.append(
            "You have already completed this course. "
            "Repeating it may not provide additional degree credit."
        )

    elif code in q["fixed"]:
        lines.append(
            "You are already registered for this course."
        )

    elif local and not local.get("assumed"):
        missing = [
            pre for pre in local["prerequisites"]
            if pre not in q["completed"]
        ]

        if missing:
            lines.append(
                "Outstanding or in-progress prerequisites: "
                + ", ".join(missing)
            )
        else:
            lines.append(
                "No outstanding prerequisites were found "
                "in the local catalog. Verify official conditions."
            )

        lines.append(
            "Estimated offered terms: "
            + ", ".join(local["offered"])
        )

    else:
        lines.append(
            "Prerequisite eligibility cannot be automatically "
            "confirmed. Review the official course description."
        )


    lines.append("### Personalized recommendation")

    details = record["details"] if record else ""

    categories = {
        "GA": "Arts",
        "GH": "Humanities",
        "GN": "Natural Sciences",
        "GS": "Social and Behavioral Sciences",
        "GHW": "Health and Wellness",
        "GQ": "Quantification",
        "GWS": "Writing and Speaking"
    }

    tags = set(re.findall(
        r"General Education:[^\n]*\((GA|GH|GN|GS|GHW|GQ|GWS)\)",
        details
    ))

    matches = []

    for g in remaining:
        name = g["name"].lower()

        categoryMatch = any(
            categories[tag].lower() in name
            or re.search(
                r"\b" + tag.lower() + r"\b",
                name
            )
            for tag in tags
        )

        if code in g.get("choices", []):
            matches.append(g)
        elif categoryMatch and not g.get("choices"):
            matches.append(g)

    if code in q["completed"]:
        lines.append(
            "**Not recommended.** You have already "
            "completed " + code + ". There is no need "
            "to retake this course unless required "
            "for grade improvement or another special reason."
        )

    elif code in q["fixed"]:
        lines.append(
            "**Already registered.** This course is "
            "already included in your academic schedule."
        )

    elif matches:
        lines.append(
            "**Recommended for consideration.** "
            "This course may contribute toward your "
            "outstanding degree requirements."
        )

        for g in matches:
            lines.append(
                "- " + g["name"] + ": "
                + str(g["needed"]) + " credits remaining."
            )

        lines.append(
            "Take this course if you meet the prerequisites "
            "and it is available at Penn State Abington."
        )

    elif code in q["required"]:
        lines.append(
            "**Included in your graduation plan.** "
            "Prioritize this course after confirming "
            "eligibility and availability."
        )

    else:
        lines.append(
            "**Not currently necessary for graduation.** "
            "This course does not match an outstanding "
            "requirement identified in your What-If report."
        )

        if tags:
            for tag in sorted(tags):
                lines.append(
                    "No outstanding " + categories[tag]
                    + " requirement was identified "
                    "in the parsed report."
                )

        try:
            plan = ctx["plan"]()
        except (ValueError, KeyError):
            plan = None

        if plan and plan["status"] == "Solved":
            for sem in plan["semesters"]:

                if sem["term"] == "Summer":
                    continue

                credits = sem["credits"]

                if 0 < credits < 12:
                    gap = 12 - credits

                    lines.append(
                        "**Full-time enrollment option:** "
                        "Your " + sem["term"] + " "
                        + str(sem["year"])
                        + " schedule contains "
                        + format(credits, "g")
                        + " credits. You need "
                        + format(gap, "g")
                        + " additional credits to reach "
                        "full-time enrollment."
                    )

                    lines.append(
                        "You may consider this course as "
                        "an optional elective, provided it "
                        "is available and you are eligible. "
                        "Confirm whether it counts toward "
                        "your degree and financial aid."
                    )

        choices = alternatives(code)

        if choices:
            lines.append(
                "**Prioritize these degree-related "
                "alternatives first:**"
            )
            lines.extend("- " + c for c in choices)

    lines.append(
        "Recommendations are based on your uploaded "
        "What-If report and available course information."
    )

    lines.append("### Penn State Abington availability")

    lines.append(
        "Campus availability is not confirmed by the Bulletin. "
        "Select Abington and your intended semester in LionPATH "
        "before registering."
    )

    lines.append(
        "[Verify course availability](" + LIONPATH + ")"
    )

    return "\n\n".join(lines)
