from itertools import combinations
from core.search import search_plan, closure

CROSS_LISTED = [{'MATH 415','STAT 415'},{'CMPSC 455','MATH 455'}]

def recommend_groups(groups, settings):
    """Choose reviewed alternatives with prerequisites already satisfied.

    Bounded to four elective courses per group; accepts explicitly modeled offerings.
    """
    cat=settings['cat']; done=set(settings['completed']); chosen=set(settings['required'])-done
    used=set()
    for group in groups:
        need=group['needed']; options=set(group['choices'])-done-used
        options={c for c in options if not any(c in pair and pair & (done|used) for pair in CROSS_LISTED)}
        fixed=chosen & options
        eligible=[]
        for c in sorted(options-fixed):
            try:
                d=cat[c]
                if d.get('unverified') or not d['offered'] or not d['credits']:continue
                if closure(cat,[c],done)!={c}:continue
                eligible.append(c)
            except (KeyError,ValueError):continue
        best=None
        for n in range(0,min(4,len(eligible))+1):
            for extra in combinations(eligible,n):
                bundle=tuple(sorted(fixed|set(extra)))
                if any(len(set(bundle)&pair)>1 for pair in CROSS_LISTED):continue
                credits=sum(cat[c]['credits'] for c in bundle if c in cat)
                if credits<need or credits>need+3:continue
                try:r=search_plan(**(settings|{'required':chosen|set(bundle)}))
                except ValueError:continue
                if r['status']!='Solved':continue
                rank=(len(r['semesters']),credits-need,r['cost'],bundle)
                if best is None or rank<best[0]:best=(rank,bundle)
            if best and best[0][:2]==(1,0):break
        if best is None:raise ValueError(f"{group['name']}: {need:g} credits needed. No sufficient eligible combination was found. Check Bulletin import messages and unresolved prerequisites; enable provisional offerings if needed.")
        chosen.update(best[1]);used.update(best[1])
    return chosen
