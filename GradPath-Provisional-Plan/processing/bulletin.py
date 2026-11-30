"""Official Bulletin retrieval. No student report is transmitted."""
import re, requests
from bs4 import BeautifulSoup
from processing.report_parser import CODE
from urllib.parse import urljoin, urlparse

ROOT="https://bulletins.psu.edu/"
PROGRAM=ROOT+"undergraduate/colleges/abington/computer-science-bs/"
COURSES=ROOT+"university-course-descriptions/undergraduate/"
TERMS=["Fall","Spring","Summer"]

def get_html(url):
    if urlparse(url).hostname not in ("bulletins.psu.edu","undergraduate.bulletins.psu.edu"):
        raise ValueError("Use an official Penn State Bulletin URL.")
    r=requests.get(url,timeout=20,headers={"User-Agent":"GradPath AI educational catalog importer"})
    r.raise_for_status()
    return r.text

def parse_department(html,url):
    soup=BeautifulSoup(html,"html.parser")
    rows={}
    for block in soup.select(".courseblock"):
        title=block.select_one(".courseblocktitle")
        if not title: continue
        raw=" ".join(title.stripped_strings)
        m=CODE.search(raw)
        if not m: continue
        code=" ".join(m.groups())
        name=raw[m.end():].strip(" :–—")
        credit_node=block.select_one(".courseblockcredits")
        credit_text=credit_node.get_text(" ",strip=True) if credit_node else ""
        if not credit_text:
            match=re.search(r"\b(\d+(?:\.\d+)?(?:\s*[-–]\s*\d+(?:\.\d+)?)?)\s*Credits?\b",block.get_text(" ",strip=True),re.I)
            credit_text=match.group(0) if match else ""
        cm=re.search(r"\d+(?:\.\d+)?",credit_text)
        if not cm:
            cm=re.search(r"\((\d+(?:\.\d+)?)\)\s*$",name)
            if cm:credit_text=cm.group(1)
        credits=float(cm.group(1) if cm.lastindex else cm.group(0)) if cm else 0.0
        credits=int(credits) if credits.is_integer() else credits
        name=re.sub(r"\s*\(\d+(?:\.\d+)?(?:-\d+)?\)\s*$","",name)
        name=re.sub(r"\s+\d+(?:\s*[-–]\s*\d+)?\s*Credits?.*$","",name,flags=re.I)
        name=re.sub(r"^"+re.escape(code)+r"\s*:?\s*","",name)
        extras=[]
        for el in block.select(".courseblockextra, .courseblockprereq, p, div.courseblockextra"):
            t=el.get_text(" ",strip=True)
            if re.match(r"(?:(?:enforced|recommended|prerequisite at enrollment)\s+)*(?:prerequisites?|concurrent|co-?requisites?|recommended preparation)",t,re.I):
                if t not in extras:extras.append(t)
        rules=" | ".join(extras)
        # A bare, simple required course list is safe to model; all other
        # expressions need human review rather than flattening AND/OR.
        prereqs=[]
        simple=False
        if rules:
            m2=re.fullmatch(r"(?:Enforced\s+)?Prerequisites?(?:\s+at\s+Enrollment)?\s*:\s*(.+)",rules,re.I)
            if m2:
                body=m2.group(1).strip().rstrip(".")
                prereqs=list(dict.fromkeys(" ".join(x) for x in CODE.findall(body)))
                residual=CODE.sub("",body)
                simple=bool(prereqs) and not re.sub(r"\band\b|[\s,]","",residual,flags=re.I)
        variable=bool(re.search(r"[-–]|maximum|or",credit_text,re.I))
        desc=block.select_one(".courseblockdesc")
        rows[code]=dict(name=name,description=desc.get_text(" ",strip=True) if desc else "",credits=credits,prerequisites=prereqs if simple else [],
                        offered=[],source=url,bulletin_rules=rules,credit_text=credit_text,
                        unverified=bool((rules and not simple) or variable or not credits or not name),
                        availability_verified=False)
    if not rows:raise ValueError("No course blocks found; Bulletin HTML may have changed.")
    return rows

def fetch_department(department):
    if not re.fullmatch(r"[A-Za-z]{2,7}",department):raise ValueError("Invalid department.")
    url=COURSES+department.lower()+"/"
    return parse_department(get_html(url),url)

def fetch_program(url=PROGRAM):
    soup=BeautifulSoup(get_html(url),"html.parser")
    codes=set()
    for a in soup.select("a"):
        text=a.get_text(" ",strip=True)
        m=CODE.fullmatch(text)
        if m:codes.add(" ".join(m.groups()))
    if not codes:raise ValueError("No linked courses found on program page.")
    return sorted(codes)

def import_codes(codes, existing=None, fetcher=fetch_department, follow_prerequisites=True):
    result=dict(existing or {})
    pending=set(codes)-result.keys()
    pages={}; errors=[]
    while pending:
        code=pending.pop()
        if code in result:continue
        dept=code.split()[0]
        if dept not in pages:
            try:pages[dept]=fetcher(dept)
            except Exception as e:pages[dept]={};errors.append(f"{dept}: {e}")
        row=pages[dept].get(code)
        if row is None:errors.append(f"Course not found: {code}");continue
        result[code]=row
        if follow_prerequisites:pending.update(set(row["prerequisites"])-result.keys())
    return result,errors
