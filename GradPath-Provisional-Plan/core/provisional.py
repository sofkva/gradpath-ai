"""Provisional planning without claiming that unknown offerings are verified."""
import re
from processing.report_parser import CODE


def resolve_rule(rule, done):
    """Evaluate simple AND/OR expressions only; refuse ambiguous or other rules."""
    m = re.fullmatch(r'(?:Enforced\s+)?Prerequisites?(?:\s+at\s+Enrollment)?\s*:\s*(.+)', rule, re.I)
    if not m:
        return None
    body = m.group(1).strip().rstrip('.')
    # Only homogeneous AND or OR lists are supported; no ambiguous precedence.
    parts = re.split(r'\s+(and|or)\s+|\s*(,)\s*', body, flags=re.I)
    codes = []
    ops = set()
    for i in range(0, len(parts), 3):
        match = CODE.fullmatch(parts[i].strip())
        if not match:
            return None
        codes.append(' '.join(match.groups()))
        if i+1 < len(parts):
            ops.add((parts[i+1] or parts[i+2]).lower().replace(',', 'and'))
    if ops == {'or'}:
        found = sorted(set(codes) & set(done))
        return [found[0]] if found else None
    if ops <= {'and'}:
        return codes
    return None


def planning_catalog(cat, done, summer=False, allow_assumptions=True):
    result = {}
    for code, original in cat.items():
        row = dict(original)
        if allow_assumptions and not row.get('offered'):
            row.update(offered=['Fall','Spring'] + (['Summer'] if summer else []), availability_verified=False, assumed_offerings=True)
        if row.get('unverified') and row.get('credits') and row.get('name') and not re.search(r'[-–]|maximum|or', row.get('credit_text',''), re.I):
            resolved = resolve_rule(row.get('bulletin_rules',''), done)
            if resolved is not None:
                row.update(prerequisites=resolved, unverified=False, auto_resolved=True)
        result[code] = row
    return result
