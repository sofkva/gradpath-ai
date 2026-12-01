import hashlib
import json

import pandas as pd
import streamlit as st

from core.analysis import (pickScheduledRequired, approvedTransfers, bottleneckRows, courseNotes, creditAdvice, delayRisk,
                           dependents, finishLabel, pickRequired, runScenario, transferMatches)
from core.audit import loadDemo, readAudit
from core.catalog import fromTable, loadCatalog, saveCatalog, toTable, withPlaceholders
from core.nlp import HELP, answerQuestion
from core.search import (ALGORITHMS, MODES, courseLoad, neededCourses, planWithFallback, searchPlan,
                         termAt, termIndex, termList)

st.set_page_config(page_title="GradPath AI", page_icon="🎓", layout="wide")






# ---------- Refined website design ----------
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=Lora:wght@500;600;700&display=swap');

html, body, [class*="css"], .stApp {
    font-family: 'Inter', sans-serif !important;
    background: #F3F7FB !important;
    color: #233142 !important;
}

h1, h2, h3 {
    font-family: 'Lora', serif !important;
    color: #24364A !important;
    letter-spacing: -0.4px;
}

h4, h5, h6 {
    font-family: 'Inter', sans-serif !important;
    color: #24364A !important;
}

[data-testid="stAppViewContainer"] {
    background: #F3F7FB !important;
}

[data-testid="stHeader"] {
    background: #F3F7FB !important;
}

.block-container {
    max-width: 1450px;
    padding-top: 2rem !important;
    padding-bottom: 2rem !important;
}

[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #314A67 0%, #3E5A79 100%) !important;
    border-right: none !important;
}

[data-testid="stSidebar"] .block-container {
    padding-top: 1rem !important;   /* moves logo/title higher */
    padding-bottom: 1.25rem !important;
}

[data-testid="stSidebar"] * {
    color: #F7FAFD !important;
}

[data-testid="stSidebar"] hr {
    border-color: rgba(255,255,255,0.18) !important;
}

[data-testid="stSidebar"] [data-baseweb="select"] > div,
[data-testid="stSidebar"] .stNumberInput input,
[data-testid="stSidebar"] .stTextInput input {
    background: rgba(255,255,255,0.14) !important;
    border: 1px solid rgba(255,255,255,0.20) !important;
    border-radius: 12px !important;
    color: #FFFFFF !important;
}

[data-testid="stSidebar"] .stCheckbox {
    margin-top: 0.2rem !important;
}

[data-testid="stSidebar"] h1 {
    margin-top: 0 !important;
    margin-bottom: 0.35rem !important;
    font-family: 'Lora', serif !important;
    font-size: 2rem !important;
    color: #FFFFFF !important;
}

[data-testid="stSidebar"] p {
    color: rgba(247,250,253,0.88) !important;
}

.gradpath-hero {
    background: linear-gradient(135deg, #DCE7F3 0%, #D9EEF0 100%) !important;
    border: 1px solid #CAD8E6 !important;
    border-radius: 24px !important;
    padding: 34px 34px !important;
    margin-bottom: 1.2rem !important;
    box-shadow: 0 8px 24px rgba(35,49,66,0.06);
}

.gradpath-hero h1 {
    margin: 8px 0 10px 0 !important;
    font-size: 2.9rem !important;
    color: #24364A !important;
}

.gradpath-hero p {
    color: #42576E !important;
    font-size: 1rem !important;
}

.gradpath-eyebrow {
    font-family: 'Inter', sans-serif !important;
    font-size: 0.72rem !important;
    font-weight: 800 !important;
    letter-spacing: 1.9px !important;
    color: #5E7896 !important;
    text-transform: uppercase !important;
}

[data-baseweb="tab-list"] {
    background: #E7EEF6 !important;
    border-radius: 14px !important;
    padding: 6px !important;
    gap: 8px !important;
}

[data-baseweb="tab"] {
    border-radius: 10px !important;
    color: #42576E !important;
    font-weight: 600 !important;
    padding: 10px 16px !important;
}

[data-baseweb="tab"][aria-selected="true"] {
    background: #5F7FA3 !important;
    color: #FFFFFF !important;
}

[data-baseweb="tab"][aria-selected="true"] p {
    color: #FFFFFF !important;
}

[data-baseweb="tab-highlight"],
[data-baseweb="tab-border"] {
    display: none !important;
}

.stButton > button,
.stDownloadButton > button {
    border-radius: 12px !important;
    border: 1px solid #C8D6E4 !important;
    background: #FFFFFF !important;
    color: #233142 !important;
    font-weight: 600 !important;
    transition: 0.2s ease !important;
}

.stButton > button[kind="primary"] {
    background: #5F7FA3 !important;
    color: white !important;
    border: none !important;
}

.stButton > button:hover,
.stDownloadButton > button:hover {
    box-shadow: 0 6px 18px rgba(44,67,92,0.12) !important;
    border-color: #5F7FA3 !important;
}

[data-testid="stMetric"] {
    background: #FFFFFF !important;
    border: 1px solid #D8E2ED !important;
    border-radius: 18px !important;
    padding: 18px !important;
    box-shadow: 0 8px 20px rgba(35,49,66,0.05) !important;
}

[data-testid="stMetricLabel"] {
    color: #5C6D7E !important;
    font-weight: 600 !important;
}

[data-testid="stMetricValue"] {
    color: #24364A !important;
    font-weight: 800 !important;
}

[data-testid="stHorizontalBlock"] > div:nth-child(1) [data-testid="stMetric"] {
    background: #EAF2FB !important;
}
[data-testid="stHorizontalBlock"] > div:nth-child(2) [data-testid="stMetric"] {
    background: #EAF7F6 !important;
}
[data-testid="stHorizontalBlock"] > div:nth-child(3) [data-testid="stMetric"] {
    background: #EEF1FA !important;
}
[data-testid="stHorizontalBlock"] > div:nth-child(4) [data-testid="stMetric"] {
    background: #F1F6EC !important;
}

[data-testid="stFileUploaderDropzone"] {
    background: #EDF3FA !important;
    border: 2px dashed #B6C9DD !important;
    border-radius: 16px !important;
}

[data-testid="stExpander"] {
    background: #FFFFFF !important;
    border: 1px solid #D9E4EF !important;
    border-radius: 16px !important;
    overflow: hidden !important;
    box-shadow: 0 6px 18px rgba(35,49,66,0.04) !important;
}

[data-testid="stExpander"] summary {
    background: #EAF1F8 !important;
    color: #2E445B !important;
    font-weight: 700 !important;
    border-radius: 12px !important;
}

[data-testid="stDataFrame"] {
    border: 1px solid #D8E2ED !important;
    border-radius: 14px !important;
    overflow: hidden !important;
    background: white !important;
}

[data-baseweb="select"] > div,
.stTextInput input,
.stNumberInput input {
    border-radius: 12px !important;
    border: 1px solid #CAD7E4 !important;
    background: #FFFFFF !important;
}

[data-testid="stAlert"] {
    border-radius: 14px !important;
}

[data-baseweb="tag"] {
    background: #DCE8F5 !important;
    color: #2F4B66 !important;
}

hr {
    border-color: #D7E0EA !important;
}
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div class="gradpath-hero">
    <div class="gradpath-eyebrow">Academic Planning Platform</div>
    <h1>Your journey to graduation.</h1>
    <p>Build a clear academic path, explore scenarios, and plan with confidence.</p>
</div>
""", unsafe_allow_html=True)
# ---------- End refined website design ----------

# 1. session state
S = st.session_state
defaults = dict(cat=None, profile=None, pid=0, required=list(), transfers=list(), plan=None,
                compare=None, whatif=None, impacts=None, sig=None)
for k, v in defaults.items():
    if k not in S:
        S[k] = v
if S.cat is None:
    S.cat = loadCatalog()

# 2. sidebar settings
st.sidebar.title("🎓 GradPath AI")
st.sidebar.caption("CMPSC 441 · AI course planner")
p = S.profile
mode = st.sidebar.selectbox(
    "Planning mode", MODES, index=1,
    format_func=lambda m: m.title(),
    help="Choose your preferred scheduling strategy."
)

algorithm = st.sidebar.selectbox(
    "Search algorithm", ALGORITHMS, index=2
)

st.sidebar.divider()

summer = st.sidebar.checkbox("Include summer terms", False)
startOptions = termList(summer)
wantStart = p["startTerm"] if p else "Fall"
start = st.sidebar.selectbox(
    "Starting term", startOptions,
    index=startOptions.index(wantStart)
    if wantStart in startOptions else 0
)
year = int(st.sidebar.number_input(
    "Starting year", 2026, 2050,
    p["startYear"] if p else 2027
))
horizon = st.sidebar.slider(
    "Latest finish (terms from start)", 2, 12, 8
)

if mode.lower() == "fastest":
    limit = 24
    target = 24
elif mode.lower() == "balanced":
    limit = 19
    target = 15
else:
    limit = 15
    target = 12


def label(r):
    return finishLabel(r)


def planParams():
    # everything the search needs, built from the profile and the sidebar
    p = S.profile
    if not p:
        raise ValueError("Load a student profile first (Profile tab).")
    done = set(p["completed"]) | approvedTransfers(S.transfers)
    fixed = dict()
    credits = dict()
    for code, info in p["inProgress"].items():
        credits[code] = info["credits"]
        i = termIndex(start, year, info["term"], info["year"], summer)
        if i is None or i < 0:
            done.add(code)
        else:
            fixed[code] = i
    wanted = set(S.required)
    cat = withPlaceholders(S.cat, wanted | set(p["inProgress"]), credits)
    return dict(cat=cat, required=wanted - done - set(fixed), completed=done, fixed=fixed, mode=mode,
                algorithm=algorithm, target=target, limit=limit, start=start, year=year, summer=summer,
                blocked=dict(), horizon=horizon)


def getParams():
    try:
        return planParams()
    except ValueError as e:
        st.info(str(e))
        return None


def semesterTable(r, cat):
    return pd.DataFrame([{"Semester": s["term"] + " " + str(s["year"]), "Course": c, "Name": cat[c]["name"],
                          "Credits": cat[c]["credits"], "Registered": c in s["fixed"]}
                         for s in r["semesters"] for c in s["courses"]],
                        columns=["Semester", "Course", "Name", "Credits", "Registered"])


def showPlan(r, q):
    cat = q["cat"]
    if r["status"] != "Solved":
        st.error("No plan: " + r["status"] + ". Try a higher credit limit, a later finish, or summer terms.")
        return
    if r["note"]:
        st.warning(r["note"])
    if r["pruned"]:
        st.info("Some terms had many choices, so only the 9 most important courses were tried there. "
                "The plan may not be perfectly optimal.")
    planned = {c for s in r["semesters"] for c in s["courses"]}
    kids, below, chain = dependents(cat, planned)
    newCourses = [c for s in r["semesters"] for c in s["courses"] if c not in s["fixed"]]
    a, b, c, d = st.columns(4)
    a.metric("Estimated finish", label(r))
    b.metric("Semesters", len(r["semesters"]))
    c.metric("Courses still to schedule", len(newCourses))
    d.metric("Plan cost (" + r["mode"] + ")", r["cost"])
    low = set(S.profile["lowGrades"])
    for s in r["semesters"]:
        with st.expander(s["term"] + " " + str(s["year"]) + " · " + format(s["credits"], "g") + " credits", expanded=True):
            if not s["courses"]:
                st.info("Waiting term. Nothing can be taken here (prerequisites or offering).")
            for code in s["courses"]:
                tag = " (already registered)" if code in s["fixed"] else ""
                st.markdown("**" + code + " · " + cat[code]["name"] + "**" + tag + " · "
                            + format(cat[code]["credits"], "g") + " cr · difficulty " + str(cat[code]["difficulty"]) + "/5")
                notes = courseNotes(cat, code, q, kids, below)
                if cat[code].get("assumed"):
                    notes.append("Not in the course file, so credits and prerequisites are guesses.")
                impact = (S.impacts or dict()).get(code)
                if impact:
                    if impact["extra"] > 0:
                        notes.append("If delayed one term: graduation moves to " + impact["finish"] + " (+" + str(impact["extra"]) + ").")
                    else:
                        notes.append("Delaying one term does not change your finish.")
                weak = [x for x in cat[code]["prerequisites"] if x in low]
                if weak and code not in s["fixed"]:
                    notes.append("Your grade in " + ", ".join(weak) + " is low. Check if a C or higher is required.")
                st.caption(" ".join(notes))
            warning = creditAdvice(s["credits"]) if s["term"] != "Summer" else ""
            if s["credits"] > 19:
                extra = s["credits"] - 19
                st.warning(
                    "The standard semester credit limit is 19. "
                    "Consult your academic advisor about taking "
                    "additional credits and potential tuition charges."
                )
            elif 0 < s["credits"] < 12 and s["term"] != "Summer":
                st.warning(
                    "Enrollment below 12 credits is considered "
                    "part-time and may affect scholarship eligibility, "
                    "financial aid, and tuition costs. "
                    "Consult your academic advisor."
                )
            elif warning:
                st.warning(warning)
    st.download_button("Download plan (CSV)", semesterTable(r, cat).to_csv(index=False), "gradpath_plan.csv", "text/csv")
    st.caption("Offered terms and prerequisites come from data/courses.json (team assumptions). "
               "Confirm in LionPATH before registering. This is not an official degree audit.")


# 3. tabs
tabProfile, tabPlan, tabPriority, tabWhat, tabAsk, tabCompare = st.tabs(
    ["Profile", "Plan", "Courses", "What-If", "Ask", "Compare"])

# ---------- profile ----------
with tabProfile:
    st.header("Student profile")
    source = st.radio("Where does your academic data come from?",
                      ["Upload LionPATH What-if report", "Demo student"], horizontal=True)
    if source == "Upload LionPATH What-if report":
        upload = st.file_uploader("What-if report (PDF)", type=["pdf"])
        if upload:
            key = hashlib.sha256(upload.getvalue()).hexdigest()
            if S.get("reportKey") != key:
                try:
                    S.profile = readAudit(upload.getvalue())
                    S.reportKey = key
                    S.pid += 1
                    st.rerun()
                except ValueError as e:
                    st.error(str(e))
    elif source == "Demo student":
        if st.button("Load demo student"):
            S.profile = loadDemo()
            S.pid += 1
            st.rerun()

    p = S.profile
    if p:
        a, b, c, d = st.columns(4)
        a.metric("Source", "Demo" if "demo" in p["source"].lower() else "LionPATH" if "lionpath" in p["source"].lower() else "Manual")
        b.metric("GPA", p["gpa"] if p["gpa"] else "-")
        c.metric("Finished courses", len(p["completed"]))
        d.metric("In progress", len(p["inProgress"]))
        if p["inProgress"]:
            st.caption("In progress: " + ", ".join(
                code + " (" + info["term"] + " " + str(info["year"]) + ")" for code, info in p["inProgress"].items()))
        if p["lowGrades"]:
            st.warning("Low grade (D) in: " + ", ".join(p["lowGrades"]) + ". Some courses need a C or higher in their prerequisites.")

        st.subheader("What you still need")
        optionName = st.selectbox("Degree option", list(p["options"]), key="opt" + str(S.pid))
        option = p["options"][optionName]
        if option["groups"]:
            st.dataframe(pd.DataFrame([{"Requirement": g["name"], "Credits needed": g["needed"],
                                        "Choose from": ", ".join(g["choices"]) or "no list in the report"}
                                       for g in option["groups"]]), hide_index=True)
        else:
            st.success("The report shows no unmet course requirements for this option. Add courses below if you still need any.")
        guessCat = withPlaceholders(S.cat, [c for g in option["groups"] for c in g["choices"]])
        fixedCourses = {}
        for code, info in p["inProgress"].items():
            idx = termIndex(
                start, year, info["term"],
                info["year"], summer
            )
            if idx is not None and idx >= 0:
                fixedCourses[code] = idx

        planningCat = withPlaceholders(
            guessCat,
            set(p["inProgress"]),
            {c: v["credits"] for c, v in p["inProgress"].items()}
        )

        doneCourses = set(p["completed"]) | (
            set(p["inProgress"]) - set(fixedCourses)
        )

        selectionKey = hashlib.sha256(json.dumps(
            [p, planningCat, optionName, mode,
             start, year, summer, limit, target, horizon],
            sort_keys=True, default=str
        ).encode()).hexdigest()

        if S.get("selectionKey") != selectionKey:
            if mode in ("balanced", "fastest"):
                S.optimizedRequired = pickScheduledRequired(
                    option["groups"], planningCat,
                    doneCourses, fixedCourses,
                    start, year, summer,
                    limit, target, horizon, mode
                )
            else:
                S.optimizedRequired = pickRequired(
                    option["groups"], guessCat, doneCourses
                )
            S.selectionKey = selectionKey

        auto = S.optimizedRequired
        choices = sorted((set(S.cat) | set(auto)) - set(p["completed"]))
        S.required = st.multiselect("Courses to plan (edit if the report got it wrong)", choices, default=auto,
                                    key="req" + selectionKey)
        total = sum(guessCat[c]["credits"] if c in guessCat else 3 for c in S.required)
        if option["totalNeeded"]:
            st.caption("Degree credits still needed per the report: " + format(option["totalNeeded"], "g")
                       + " · credits in the selected courses: " + format(total, "g")
                       + (". Any gap would need free electives." if total < option["totalNeeded"] - 0.01 else "."))

        st.subheader("General Education Recommendations")
        st.caption("Penn State Abington · Official course resources")

        categories = {
            "GA - Arts": "arts",
            "GH - Humanities": "humanities",
            "GN - Natural Sciences": "natural-sciences",
            "GS - Social and Behavioral Sciences":
                "social-behavioral-sciences",
            "GHW - Health and Wellness": "health-wellness",
            "GQ - Quantification": "quantification",
            "GWS - Writing and Speaking": "writing-speaking",
            "Inter-Domain": "inter-domain"
        }

        category = st.selectbox(
            "General Education requirement",
            list(categories)
        )

        base = (
            "https://bulletins.psu.edu/undergraduate/"
            "general-education/course-lists/"
        )

        st.link_button(
            "View approved General Education courses",
            base + categories[category] + "/"
        )

        st.link_button(
            "Check Abington course availability",
            "https://lionpath.psu.edu/"
        )

        st.link_button(
            "Abington Summer Course Offerings",
            "https://www.abington.psu.edu/academics/summer-courses/summer-learning"
        )

        st.info(
            "Select Abington as your campus in LionPATH "
            "and verify course availability for your intended "
            "semester. Choose courses that satisfy your "
            "remaining degree requirements."
        )

    else:
        st.info("Upload your What-if report, or load the demo student, to start.")

# clear old results when any input changes
sig = hashlib.sha256(json.dumps([S.profile, S.cat, S.required, S.transfers, start, year, summer, limit,
                                 target, horizon, mode, algorithm], sort_keys=True, default=str).encode()).hexdigest()
if sig != S.sig:
    S.plan = S.compare = S.whatif = S.impacts = None
    S.sig = sig

# ---------- plan ----------
with tabPlan:
    st.header("Semester plan")
    st.write("Mode: **" + mode + "** · algorithm: **" + algorithm + "**. Change them in the sidebar.")
    if st.button("Generate plan", type="primary"):
        q = getParams()
        if q:
            try:
                S.plan = planWithFallback(**q)
                S.impacts = None
            except ValueError as e:
                st.error(str(e))
    if S.plan:
        q = getParams()
        if q:
            showPlan(S.plan, q)
    elif S.profile:
        st.info("Press Generate plan.")

# ---------- priorities ----------
with tabPriority:
    st.header("Courses")
    st.subheader("Recommended Course Priorities")
    q = getParams()
    if q:
        try:
            courses = neededCourses(q["cat"], q["required"], q["completed"] | set(q["fixed"])) | set(q["fixed"])
            rows = bottleneckRows(q["cat"], courses)
        except ValueError as e:
            rows = list()
            st.error(str(e))
        if rows:
            st.write("A course ranks higher when it starts a longer chain or blocks more later courses.")
            st.dataframe(pd.DataFrame(rows).drop(columns=["Offered"], errors="ignore"), hide_index=True)
            top = rows[0]
            if top["Unlocks"]:
                st.info(top["Course"] + " unlocks " + str(top["Unlocks"]) + " later course(s): " + top["Blocks"] + ".")
            else:
                st.info("None of your remaining courses unlock others. Watch courses offered only once a year.")
            st.subheader("Prerequisite graph")
            cat = q["cat"]
            nodes = set(courses)
            for c in courses:
                nodes |= {x for x in cat[c]["prerequisites"] if x in q["completed"]}
            dot = ["digraph {", "rankdir=LR;", 'node [shape=box style="rounded,filled" fontname="Helvetica"];']
            for c in sorted(nodes):
                color = "#fff3bf" if c in q["fixed"] else "#cfe8ff" if c in courses else "#e6e6e6"
                dot.append(json.dumps(c) + ' [fillcolor="' + color + '"];')
                for pre in cat[c]["prerequisites"]:
                    if pre in nodes:
                        dot.append(json.dumps(pre) + " -> " + json.dumps(c) + ";")
            st.graphviz_chart("\n".join(dot + ["}"]))
            st.caption("Blue: still to take. Yellow: registered this plan. Grey: finished. Arrows go from prerequisite to course.")
        else:
            st.info("No courses left to rank.")

# ---------- what-if ----------
with tabWhat:

    from core.analysis import runMultipleScenarios

    st.header("What-If Analysis")
    st.caption(
        "Explore how failing or dropping courses "
        "could affect your academic progress."
    )

    q = getParams()

    if q:
        try:
            base = S.plan or planWithFallback(**q)
        except ValueError as e:
            base = None
            st.error(str(e))

        if base and base["status"] == "Solved":

            scenario = st.radio(
                "Scenario",
                [
                    "Fail one or more courses",
                    "Drop one or more courses"
                ],
                horizontal=True
            )

            kind = (
                "fail"
                if scenario.startswith("Fail")
                else "drop"
            )

            available = sorted({
                c
                for sem in base["semesters"]
                for c in sem["courses"]
                if c not in q["completed"]
                and c not in S.profile["completed"]
            })

            selected = st.multiselect(
                "Select current or upcoming courses",
                available,
                format_func=lambda c: (
                    c + " - " + q["cat"][c]["name"]
                ),
                key="multi_whatif_" + kind
            )

            st.caption(
                "Previously completed courses are excluded."
            )

            delay = 1

            if kind == "drop":
                delay = st.slider(
                    "Terms before retaking", 1, 3, 1
                )

            signature = (
                kind,
                tuple(sorted(selected)),
                delay
            )

            if S.get("multiScenarioKey") != signature:
                S.whatif = None
                S.multiScenarioKey = signature

            if st.button(
                "Predict graduation impact",
                type="primary",
                disabled=not selected
            ):
                try:
                    S.whatif = runMultipleScenarios(
                        q, kind, selected, delay, base
                    )
                except ValueError as e:
                    S.whatif = None
                    st.error(str(e))

            res = S.whatif

            if res:

                st.divider()
                st.subheader("Academic Impact")

                st.write(
                    "Selected courses: "
                    + ", ".join(res["courses"])
                )

                if kind == "fail":

                    st.warning(
                        "Failing these courses will negatively "
                        "affect your cumulative GPA and may "
                        "delay graduation."
                    )

                    current = S.profile.get("gpa")

                    failedCredits = sum(
                        q["cat"][c]["credits"]
                        for c in res["courses"]
                    )

                    estimatedUnits = sum(
                        v["credits"]
                        for v in
                        S.profile["completed"].values()
                        if v.get("grade") in {
                            "A+", "A", "A-", "B+", "B",
                            "B-", "C+", "C", "C-",
                            "D+", "D", "F"
                        }
                    )

                    st.subheader("Estimated GPA Impact")

                    units = st.number_input(
                        "Current cumulative GPA credits",
                        min_value=0.0,
                        value=float(estimatedUnits),
                        step=1.0,
                        help=(
                            "Enter the GPA Units from your "
                            "transcript for greater accuracy."
                        )
                    )

                    if current is not None and units > 0:

                        projected = (
                            current * units
                        ) / (units + failedCredits)

                        g1, g2, g3 = st.columns(3)

                        g1.metric(
                            "Current GPA",
                            f"{current:.2f}"
                        )

                        g2.metric(
                            "Projected GPA",
                            f"{projected:.2f}"
                        )

                        g3.metric(
                            "GPA change",
                            f"{projected-current:+.2f}"
                        )

                        st.caption(
                            f"Estimated impact of failing "
                            f"{len(res['courses'])} course(s), "
                            f"totaling {failedCredits:g} credits. "
                            "Assumes an F in each selected course."
                        )

                    else:
                        st.info(
                            "A current GPA and GPA credit total "
                            "are needed for this calculation."
                        )

                else:
                    st.warning(
                        "Dropping these courses may affect "
                        "full-time enrollment, financial aid, "
                        "scholarships and graduation."
                    )

                revised = res["revised"]

                st.divider()
                st.subheader("Graduation Impact")

                c1, c2, c3 = st.columns(3)

                c1.metric(
                    "Original finish",
                    finishLabel(res["base"])
                )

                c2.metric(
                    "New finish",
                    finishLabel(revised)
                )

                c3.metric(
                    "Extra terms",
                    res["extra"]
                    if res["extra"] is not None
                    else "N/A"
                )

                if revised["status"] == "Solved":

                    if res["extra"] == 0:
                        st.success(
                            "No additional semester required."
                        )

                    if res["changes"]:
                        st.subheader("Schedule Changes")
                        st.dataframe(
                            pd.DataFrame(res["changes"]),
                            hide_index=True
                        )

                    st.divider()
                    st.subheader(
                        "Your Revised Semester Schedule"
                    )

                    for sem in revised["semesters"]:

                        rows = []
                        attempted = 0

                        for code in sem["courses"]:

                            status = "Planned"

                            if code in res["courses"]:
                                status = "Retake"
                            elif code in sem["fixed"]:
                                status = "Already registered"

                            rows.append({
                                "Course": code,
                                "Name": q["cat"][code]["name"],
                                "Credits": q["cat"][code]["credits"],
                                "Status": status
                            })

                        for code in res["courses"]:

                            if res["originalTerms"][code] == sem["index"]:

                                credits = q["cat"][code]["credits"]

                                if kind == "fail":
                                    attempted += credits

                                rows.append({
                                    "Course": code,
                                    "Name": q["cat"][code]["name"],
                                    "Credits": credits,
                                    "Status": (
                                        "Failed - no earned credit"
                                        if kind == "fail"
                                        else "Dropped"
                                    )
                                })

                        enrolled = sem["credits"] + attempted

                        title = (
                            sem["term"] + " "
                            + str(sem["year"]) + " - "
                            + format(enrolled, "g")
                            + " enrolled credits"
                        )

                        with st.expander(
                            title, expanded=True
                        ):

                            st.dataframe(
                                pd.DataFrame(rows),
                                hide_index=True
                            )

                            st.caption(
                                "Projected earned credits: "
                                + format(sem["credits"], "g")
                            )

                            if (
                                sem["term"] != "Summer"
                                and enrolled < 12
                            ):
                                st.warning(
                                    "Enrollment below 12 credits "
                                    "may affect scholarship "
                                    "eligibility, financial aid "
                                    "and tuition costs. "
                                    "Consult your academic advisor."
                                )

                            if enrolled > 19:
                                st.warning(
                                    "The standard semester credit "
                                    "limit is 19. Consult your "
                                    "academic advisor about "
                                    "additional credits and "
                                    "potential tuition charges."
                                )

                else:
                    st.warning(
                        "No valid revised schedule was found. "
                        "Review prerequisites and planning settings."
                    )

                st.caption(
                    "Schedules are provisional. Confirm course "
                    "availability and registration eligibility "
                    "in LionPATH."
                )


with tabAsk:
    st.header("Ask a question")
    st.caption(HELP)
    question = st.text_input("Your question")
    q = getParams()
    if q and question:
        cat = q["cat"]
        try:
            kidsAll, belowAll, chainAll = dependents(cat, set(cat))
            courses = neededCourses(cat, q["required"], q["completed"] | set(q["fixed"])) | set(q["fixed"])
            rows = bottleneckRows(cat, courses)
        except (ValueError, RecursionError) as e:
            belowAll, rows = dict(), list()

        def scenario(kind, code):
            try:
                return runScenario(q, kind, code, 1)["text"]
            except ValueError as e:
                return str(e)

        ctx = dict(cat=cat, q=q, below=belowAll, lowGrades=S.profile["lowGrades"], priorities=rows,
                   plan=lambda: S.plan or planWithFallback(**q), scenario=scenario)
        ctx["profile"] = S.profile
        selectedOption = st.session_state.get(
            "opt" + str(S.pid)
        )
        options = S.profile["options"]
        selected = options.get(
            selectedOption,
            next(iter(options.values()), {})
        )
        ctx["groups"] = selected.get("groups", [])

        with st.spinner("Checking academic information..."):
            st.markdown(answerQuestion(question, ctx))

# ---------- compare ----------
with tabCompare:
    st.header("BFS vs UCS vs A*")
    st.write("BFS finds the fewest semesters. UCS finds the cheapest plan for the chosen mode. "
             "A* finds the same cheapest plan but uses an estimate to look at fewer states.")
    q = getParams()
    if q and st.button("Run all three", type="primary"):
        try:
            S.compare = [searchPlan(**{**q, "algorithm": a}) for a in ALGORITHMS]
        except ValueError as e:
            st.error(str(e))
    if S.compare and q:
        cat = q["cat"]
        rows = list()
        for r in S.compare:
            solved = r["status"] == "Solved"
            rows.append({"Algorithm": r["algorithm"], "Status": r["status"],
                         "Semesters": len(r["semesters"]) if solved else None, "Finish": label(r),
                         "Plan cost": r["cost"],
                         "Heaviest term load": round(max([sum(courseLoad(cat, c) for c in s["courses"]) for s in r["semesters"]] + [0]), 2) if solved else None,
                         "States expanded": r["expanded"], "Peak frontier": r["peak"],
                         "Runtime (ms)": round(r["runtime"] * 1000, 2)})
        df = pd.DataFrame(rows)
        st.dataframe(df, hide_index=True)
        st.subheader("Algorithm Performance")

        left, right = st.columns(2)

        with left:
            st.markdown("**Search Efficiency**")
            st.caption("Number of scheduling states explored.")

            st.bar_chart(
                df,
                x="Algorithm",
                y="States expanded",
                x_label="Search algorithm",
                y_label="States explored",
                color="#60A5FA"
            )

            st.caption(
                "Lower values indicate fewer scheduling "
                "possibilities examined."
            )

        with right:
            st.markdown("**Execution Time**")
            st.caption("Time required to generate a schedule.")

            st.bar_chart(
                df,
                x="Algorithm",
                y="Runtime (ms)",
                x_label="Search algorithm",
                y_label="Runtime (milliseconds)",
                color="#34D399"
            )

            st.caption(
                "Lower values indicate faster processing. "
                "Runtime may vary between runs."
            )
        st.download_button("Download results (CSV)", df.to_csv(index=False), "comparison.csv", "text/csv")
        st.divider()
        st.subheader("Performance Summary")

        solved = [
            r for r in S.compare
            if r["status"] == "Solved"
        ]

        if solved:
            schedules = {
                tuple(
                    (sem["term"], sem["year"],
                     tuple(sorted(sem["courses"])))
                    for sem in r["semesters"]
                )
                for r in solved
            }

            if len(solved) == len(S.compare) and len(schedules) == 1:
                st.info(
                    "All three algorithms generated the same "
                    "academic schedule. Their differences are "
                    "in computational performance."
                )
            elif len(schedules) > 1:
                st.info(
                    "The algorithms generated different schedules. "
                    "Compare graduation dates and plan costs."
                )

            fastest = min(solved, key=lambda r: r["runtime"])
            efficient = min(solved, key=lambda r: r["expanded"])

            st.write(
                "**Fastest processing:** "
                + fastest["algorithm"]
                + f" ({fastest['runtime'] * 1000:.2f} ms)"
            )

            st.write(
                "**Fewest states explored:** "
                + efficient["algorithm"]
                + f" ({efficient['expanded']} states)"
            )

            st.caption(
                "Performance depends on the student's course "
                "requirements and planning complexity."
            )
        else:
            st.warning("No algorithm found a valid schedule.")


# ---------- catalog ----------
with tabPriority:
    st.divider()
    st.subheader("Course Catalog")
    st.write("Manage course information, prerequisites, credits and difficulty.")
    edited = st.data_editor(pd.DataFrame(toTable(S.cat)), num_rows="dynamic", hide_index=True, key="catalogEditor", column_config={"Offered": None})
    left, right = st.columns(2)
    if left.button("Apply changes"):
        S.cat = fromTable(edited.to_dict("records"))
        st.rerun()
    if right.button("Save to data/courses.json"):
        saveCatalog(S.cat)
        st.success("Saved.")
    st.caption("Confirm course availability in LionPATH before registering.")


st.divider()
st.caption("GradPath AI · CMPSC 441 · planning estimates only. Verify requirements with your academic adviser.")


st.markdown("""
<style>

section[data-testid="stSidebar"]
[data-baseweb="select"] *,
section[data-testid="stSidebar"]
[data-baseweb="input"] *,
section[data-testid="stSidebar"]
[data-testid="stNumberInput"] *,
section[data-testid="stSidebar"] input {
    color: #24364A !important;
    -webkit-text-fill-color: #24364A !important;
}

section[data-testid="stSidebar"]
[data-baseweb="select"] > div {
    background-color: #FFFFFF !important;
}

div[data-testid="stMetricValue"] {
    font-size: 24px !important;
}

div[data-testid="stMetricValue"] * {
    font-size: 24px !important;
    white-space: normal !important;
    text-overflow: clip !important;
    overflow: visible !important;
}

</style>
""", unsafe_allow_html=True)
