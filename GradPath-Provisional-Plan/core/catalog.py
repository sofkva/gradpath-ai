import json,re
from pathlib import Path
from difflib import SequenceMatcher
PATH=Path(__file__).resolve().parents[1]/'data/courses.json'
def load_catalog():return json.loads(PATH.read_text())
def priorities(cat, needed):
    needed=set(needed)
    def descendants(c):
        seen=set();stack=[c]
        while stack:
            x=stack.pop()
            for y in needed:
                if x in cat[y]['prerequisites'] and y not in seen:seen.add(y);stack.append(y)
        return seen
    def depth(c,seen=frozenset()):
        if c in seen:return 0
        return 1+max((depth(y,seen|{c}) for y in needed if c in cat[y]['prerequisites']),default=0)
    return sorted([{'Course':c,'Unlocks':len(descendants(c)),'Chain length':depth(c),'Dependent courses':', '.join(sorted(descendants(c)))} for c in needed],key=lambda r:(-r['Chain length'],-r['Unlocks'],r['Course']))
def transfer(cat,title):
    q=title.lower().strip()
    return sorted([{'Course':c,'Title':v['name'],'Similarity':round(SequenceMatcher(None,q,v['name'].lower()).ratio(),3)} for c,v in cat.items()],key=lambda r:-r['Similarity'])[:5] if q else []
