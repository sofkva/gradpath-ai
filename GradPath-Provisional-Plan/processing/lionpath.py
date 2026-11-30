"""Parse LionPATH's column-oriented audit and separate history from choices."""
import re
import pymupdf

HISTORY = re.compile(r'^[ 	]*([A-Z]{2,7})\s+(\d{1,3}[A-Z]?)\s+.*?(\d+\.\d{2})\s+(FA|SP|SU)\s+(\d{4})\s+(?:(A[+-]?|B[+-]?|C[+-]?|D[+-]?|F|LD|W|DF|P|S|U|TR|TE)\s+)?(EN|IP|TR|TE)\s*$',re.M)
CODE = re.compile(r'\b([A-Z]{2,7})\s+(\d{1,3}[A-Z]?)\b')

def extract_lionpath(data):
    with pymupdf.open(stream=data,filetype='pdf') as doc:
        full='\n'.join(p.get_text(sort=True) for p in doc)
        if 'Course History' not in full or 'What-if Report' not in full: return None
        columns=[]
        for p in doc:
            w,h=p.rect.width,p.rect.height
            columns.extend(p.get_text(clip=pymupdf.Rect(a,48,b,h-30),sort=True) for a,b in [(0,w/2),(w/2,w)])
    text='\n'.join(columns)
    history=text.split('Course History',1)[1]
    records={}
    for m in HISTORY.finditer(history):
        dept,num,credits,term,year,grade,kind=m.groups(); code=f'{dept} {num}'
        status='In progress' if kind=='IP' else 'Completed' if kind in ('TR','TE') or grade in ('A+','A','A-','B+','B','B-','C+','C','C-','D+','D','D-','P','S') else 'Ignore'
        row=dict(Course=code,Status=status,Evidence=f'{term} {year} | {credits} credits | {grade or kind}',credits=float(credits),term=term,year=int(year))
        previous=records.get(code)
        if previous is None or (row['year'],['SP','SU','FA'].index(term)) >= (previous['year'],['SP','SU','FA'].index(previous['term'])):records[code]=row
    if not records:return None
    # Lists are alternatives, not individual required courses. Restrict to
    # explicit unsatisfied requirement blocks, stopping at the next heading.
    groups=[]
    for m in re.finditer(r'(?m)^\s*([^\n]+)\n\s*Not Satisfied[^\n]*\n',text):
        name=m.group(1).strip(); tail=text[m.end():]
        units=re.search(r'Units:\s*([\d.]+) required,\s*([\d.]+) used,\s*([\d.]+) needed',tail[:700]);
        if not units:continue
        listing=re.search(r'Course List:\s*(.*?)(?=\n\s*\n|\Z)',tail[units.end():],re.S)
        choices=sorted(set(' '.join(x) for x in CODE.findall(listing.group(1)))) if listing else []
        groups.append(dict(name=name,needed=float(units.group(3)),choices=choices))
        for code in choices:
            if code not in records:records[code]=dict(Course=code,Status='Optional',Evidence=f'Alternative for {name}')
    totals=re.findall(r'Units:\s*([\d.]+) required,\s*([\d.]+) used,\s*([\d.]+) needed',text)
    total=max(totals,key=lambda x:float(x[0])) if totals else None
    gpa=re.search(r'Cum GPA:\s*([\d.]+)',full)
    level=re.search(r'Level:\s*(\d+)',full)
    completed=sum(r.get('credits',0) for r in records.values() if r['Status']=='Completed')
    meta={'earned':completed,'groups':groups}
    if gpa:meta['gpa']=float(gpa.group(1))
    if level:meta['standing']='Senior' if int(level.group(1))>=7 else 'Junior' if int(level.group(1))>=5 else 'Sophomore' if int(level.group(1))>=3 else 'Freshman'
    if total:meta.update(total=int(float(total[0])),applied=float(total[1]),needed=float(total[2]))
    return list(records.values()),meta
