"""Rule-based degree audit extraction; all classifications require review."""
import re
import pymupdf

CODE = re.compile(r'\b([A-Z]{2,7})\s*[- ]?\s*(\d{1,3}[A-Z]?)\b')
EXCLUDE = {'PAGE','TOTAL','GRADE','CREDIT','CREDITS','YEAR','TERM','FALL','SPRING','SUMMER','GPA','LEVEL','RULE','LINE','ITEM','SECTION','GROUP','NEEDS','NEED','TAKEN','COURSE','UNITS','UNIT','REQUIRED','EARNED'}
RULES = [
    ('Optional', r'choose from|select from|one of|elective choices|courses available|courses that may be used|courses to choose from'),
    ('Remaining', r'not satisfied|not completed|still needed|\bremaining\b|outstanding|not met|\bunsatisfied\b|\bnot fulfilled\b'),
    ('In progress', r'in[ -]progress|currently enrolled|registered|\bIP\b'),
    ('Completed', r'\bcompleted\b|\bsatisfied\b|\bpassed\b|\bfulfilled\b|courses taken'),
]

def extract_pdf(data):
    with pymupdf.open(stream=data, filetype='pdf') as doc:
        text = '\n'.join(p.get_text(sort=True) for p in doc)
    if not text.strip():
        raise ValueError('No selectable text; export a text-based What-If Report or OCR the PDF first.')
    return text

def parse(text, cat):
    state = 'Review'; rows = []
    # Match only uppercase course-like codes; headings and prose are not course records.
    for line in text.splitlines():
        line = line.strip()
        if not line: continue
        codes = list(dict.fromkeys(f'{dep} {num}' for dep,num in CODE.findall(line)
                                   if dep not in EXCLUDE))
        explicit = next((status for status,pattern in RULES if re.search(pattern,line,re.I)), None)
        if explicit: state = explicit
        status = explicit or state
        if len(codes)>1 and re.search(r'\bor\b',line,re.I): status='Optional'
        for code in codes:
            # A failure or withdrawal is never evidence of completion.
            current = status
            if re.search(r'\b(?:failed|withdrawn|withdrawal|not passed)\b',line,re.I): current='Review'
            rows.append({'Course':code,'Status':current,'Known':code in cat,'Evidence':line})
    return rows

def review_rows(rows, cat):
    """One editable record per course; conflicting mentions are unresolved."""
    grouped = {}
    for row in rows: grouped.setdefault(row['Course'], []).append(row)
    out = []
    for code, mentions in sorted(grouped.items()):
        statuses = {r['Status'] for r in mentions} - {'Review'}
        status = next(iter(statuses)) if len(statuses)==1 else 'Review'
        if any(r['Status']=='Review' for r in mentions): status='Review'
        out.append({'Course':code,'Status':status,'Catalog': 'Available' if code in cat else 'Missing',
                    'Evidence':' | '.join(dict.fromkeys(r['Evidence'] for r in mentions))})
    return out

def profile_from_review(rows, cat):
    result = {k:[] for k in ('completed','progress','remaining','optional')}
    mapping = {'Completed':'completed','In progress':'progress','Remaining':'remaining','Optional':'optional'}
    for row in rows:
        code,status = row['Course'],row['Status']
        if status=='Review': raise ValueError(f'Review the status of {code} or mark it Ignore.')
        if status=='Ignore': continue
        if status not in mapping: raise ValueError(f'Invalid status for {code}.')
        if status in ('Remaining','In progress') and code not in cat:
            raise ValueError(f'{code} is missing from the catalog. Add reviewed credits, prerequisites and offerings in Course Catalog first.')
        result[mapping[status]].append(code)
    return result
