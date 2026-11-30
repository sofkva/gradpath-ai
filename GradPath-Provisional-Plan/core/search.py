from collections import deque
from heapq import heappush, heappop
from itertools import combinations, count
from math import ceil
from time import perf_counter

def term_at(start, year, i, summer):
    terms=['Spring','Summer','Fall'] if summer else ['Spring','Fall']
    j=terms.index(start)+i
    return terms[j%len(terms)],year+j//len(terms)

def closure(cat, required, done):
    needed=set(); active=set()
    def visit(c):
        if c in done or c in needed:return
        if c in active:raise ValueError('Prerequisite cycle: '+c)
        if c not in cat:raise ValueError('Missing catalog course: '+c)
        if cat[c].get('unverified'):raise ValueError('Review prerequisite rules for '+c)
        active.add(c)
        for p in cat[c]['prerequisites']:visit(p)
        active.remove(c);needed.add(c)
    for c in required:visit(c)
    return needed

def search_plan(cat, required, completed=(), target=15, limit=18, start='Fall', year=2027, summer=False, algorithm='A*', blocked=None, max_states=15000, horizon=18, weighted=True):
    if not 1<=target<=limit<=24:raise ValueError('Choose 1 ≤ target ≤ maximum ≤ 24.')
    if algorithm not in ('BFS','UCS','A*'):raise ValueError('Unknown algorithm')
    if start=='Summer' and not summer:raise ValueError('Enable summer to start in summer.')
    t=perf_counter(); done=frozenset(completed); needed=closure(cat,required,done); blocked=blocked or {}; serial=count(); initial=(done,0); best={initial:0}; parent={}; trace=[]; expanded=0; peak=1; pruned=False
    for c in needed:
        if cat[c]['credits']>limit:raise ValueError(c+' exceeds maximum credits')
        if not cat[c]['offered']:raise ValueError('Set verified or explicitly assumed offering terms for '+c+' in Course Catalog.')
        if not set(cat[c]['offered']) & set(['Fall','Spring','Summer'] if summer else ['Fall','Spring']):raise ValueError(c+' is not offered in enabled terms')
    def h(left):
        memo={}
        def depth(c):
            if c not in memo:memo[c]=1+max((depth(p) for p in cat[c]['prerequisites'] if p in left),default=0)
            return memo[c]
        return max(ceil(sum(cat[c]['credits'] for c in left)/limit),max((depth(c) for c in left),default=0))
    def cost(credits):return 1+0.05*abs(credits-target) if weighted else 1
    frontier=deque([initial]) if algorithm=='BFS' else [(h(needed) if algorithm=='A*' else 0,0,next(serial),initial)]
    def result(state=None, status='No solution within horizon'):
        plan=[]
        if state is not None:
            while state!=initial:
                state,sem=parent[state];plan.append(sem)
            plan.reverse()
        return dict(algorithm=algorithm,semesters=plan,cost=round(sum(cost(s['credits']) for s in plan),4) if status=='Solved' else None,expanded=expanded,peak=peak,runtime=perf_counter()-t,status=status,trace=trace,pruned=pruned)
    while frontier and expanded<max_states:
        if algorithm=='BFS':state=frontier.popleft();g=best[state]
        else:
            _,g,_,state=heappop(frontier)
            if g>best[state]+1e-9:continue
        done,i=state; left=needed-done
        if not left:return result(state,'Solved')
        if i>=horizon:continue
        expanded+=1; term,yr=term_at(start,year,i,summer)
        if len(trace)<300:trace.append({'State':expanded,'Term':f'{term} {yr}','Completed':', '.join(sorted(done & needed)),'Remaining':len(left),'g':round(g,3),'h':h(left) if algorithm=='A*' else 0,'Frontier':len(frontier)})
        eligible=sorted(c for c in left if set(cat[c]['prerequisites'])<=done and term in cat[c]['offered'] and i>=blocked.get(c,0))
        # Exhaustive for small frontiers; bounded candidate generation for large ones.
        if len(eligible)>12:pruned=True; eligible=sorted(eligible,key=lambda c:(-sum(c in cat[x]['prerequisites'] for x in left),c))[:12]
        bundles=[]
        for n in range(len(eligible)+1):
            for bundle in combinations(eligible,n):
                credits=sum(cat[c]['credits'] for c in bundle)
                if credits<=limit:bundles.append((bundle,credits))
        bundles.sort(key=lambda x:(abs(x[1]-target),-x[1],x[0]))
        for bundle,credits in bundles:
            child=(done|frozenset(bundle),i+1); ng=g+(1 if algorithm=='BFS' else cost(credits))
            if ng>=best.get(child,float('inf'))-1e-9:continue
            best[child]=ng;parent[child]=(state,dict(term=term,year=yr,courses=list(bundle),credits=credits))
            if algorithm=='BFS':frontier.append(child)
            else:heappush(frontier,(ng+(h(needed-child[0]) if algorithm=='A*' else 0),ng,next(serial),child))
        peak=max(peak,len(frontier))
    return result(status='Search limit reached' if frontier else 'No solution within horizon')
