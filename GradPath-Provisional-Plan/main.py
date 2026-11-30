import hashlib,json
import pandas as pd
import streamlit as st
import pymupdf
from core.catalog import load_catalog,priorities,transfer
from core.search import search_plan,closure
from processing.report_parser import extract_pdf,parse,review_rows,profile_from_review
from processing.lionpath import extract_lionpath
from core.electives import recommend_groups
from core.provisional import planning_catalog
from processing.bulletin import fetch_department, fetch_program, import_codes, PROGRAM

st.set_page_config(page_title='GradPath AI',page_icon='🎓',layout='wide')
st.markdown('''<style>
[data-testid="stMain"] .block-container{max-width:1350px}
[data-testid="stMainBlockContainer"], [data-testid="stMain"] .block-container{padding-top:6rem !important;}
.hero{background:linear-gradient(115deg,#102c4b,#28658a);color:white;padding:28px;border-radius:15px;margin-bottom:22px}.hero h1,.hero p{color:white!important;margin:0 0 8px}
[data-testid="stMetric"]{background:white;border:1px solid #dce5ef;border-radius:12px;padding:16px}
</style>''',unsafe_allow_html=True)
S=st.session_state
for k,v in dict(cat=load_catalog(),profile=None,plan=None,comparison=None,scenario=None,parsed=[],signature=None).items():
    if k not in S:S[k]=v
cat=S.cat
PAGES=['Dashboard','Academic Profile','Semester Planner','Course Catalog','Course Priorities','AI Search Lab','What-If Analysis','Results & Comparison']
st.sidebar.title('🎓 GradPath AI');st.sidebar.caption('CMPSC 441 • Academic planning')
page=st.sidebar.radio('Navigation',PAGES,key='nav')
st.sidebar.divider();st.sidebar.subheader('Planning preferences')
summer=st.sidebar.checkbox('Include summer',key='summer')
start=st.sidebar.selectbox('Starting term',['Fall','Spring']+(['Summer'] if summer else []))
year=st.sidebar.number_input('Starting year',2026,2050,2027)
limit=st.sidebar.slider('Maximum credits',6,24,18)
target=st.sidebar.slider('Preferred credits',1,limit,min(15,limit))
algorithm=st.sidebar.selectbox('Search strategy',['A*','BFS','UCS'])
assume=st.sidebar.checkbox('Assume current courses pass',True)
provisional=st.sidebar.checkbox('Allow provisional term offerings',True,help='Unknown offerings are modeled in enabled terms; confirm in LionPATH before registration.')
weighted=st.sidebar.checkbox('Balance credit loads (weighted cost)',True)
if limit>19:st.sidebar.warning('Overload may require approval; verify with your adviser.')
p=S.profile
signature=hashlib.sha256(json.dumps([p,cat,start,year,summer,limit,target,algorithm,assume,weighted,provisional],sort_keys=True).encode()).hexdigest()
if signature!=S.signature:S.plan=S.comparison=S.scenario=None;S.signature=signature

def params(profile=None):
    p = profile if profile is not None else S.profile
    if not p:raise ValueError('Save an academic profile first.')
    done=set(p['completed']);req=set(p['remaining'])|set(p['progress'])
    if assume:done.update(p['progress'])
    return dict(cat=planning_catalog(cat,done,summer,provisional),required=req,completed=done,target=target,limit=limit,start=start,year=int(year),summer=summer,algorithm=algorithm,weighted=weighted)
def run(**changes):
    q=params()|changes
    q['cat']=planning_catalog(cat,q['completed'],q['summer'],provisional)
    return search_plan(**q)
def finish(r):
    if r['status']!='Solved':return 'Not solved'
    if not r['semesters']:return 'No remaining selected courses'
    s=r['semesters'][-1];return f"{s['term']} {s['year']}"
def table(r):return pd.DataFrame([{'Semester':f"{s['term']} {s['year']}",'Course':c,'Title':cat[c]['name'],'Credits':cat[c]['credits']} for s in r['semesters'] for c in s['courses']],columns=['Semester','Course','Title','Credits'])
def show(r):
    if r['status']!='Solved':st.error(r['status']);return
    if any(not cat[c].get('availability_verified',False) for sem in r['semesters'] for c in sem['courses']):st.warning('PROVISIONAL PLAN: Semester offerings are not verified for all recommended courses. Confirm actual Abington availability in LionPATH before registration.')
    if r['pruned']:st.warning('Candidate pruning was used; global optimality is not guaranteed.')
    st.subheader(f'Estimated finish: {finish(r)}')
    a,b,c=st.columns(3);a.metric('Terms',len(r['semesters']));b.metric('States expanded',r['expanded']);c.metric('Schedule cost',r['cost'])
    for sem in r['semesters']:
        with st.expander(f"{sem['term']} {sem['year']}  •  {sem['credits']} credits",expanded=True):
            if not sem['courses']:st.info('Waiting term — no courses scheduled.')
            for code in sem['courses']:
                d=cat[code];st.markdown(f"**{code} — {d['name']}** · {d['credits']} credits")
                st.caption('Bulletin prerequisites: '+(d.get('bulletin_rules') or ', '.join(d['prerequisites']) or 'none listed')+' | '+('Verified offerings' if d.get('availability_verified') else 'Offering assumption — confirm in LionPATH'))
            if sem['term']!='Summer' and sem['credits']<12:st.warning('Below standard full-time load; verify financial aid implications.')
            if sem['credits']>19:st.warning('Confirm overload approval.')
    st.caption(f"{r['algorithm']} · {r['runtime']:.5f}s · peak frontier {r['peak']}")
def pdf_export(r):
    doc=pymupdf.open();page=doc.new_page();y=55
    lines=['GradPath AI — Selected coursework plan','Bulletin course data; offerings may be assumed. Not an official degree audit.',f'Estimated finish: {finish(r)}']
    for sem in r['semesters']:
        lines += ['',f"{sem['term']} {sem['year']} | {sem['credits']} credits"]+[f"{c} | {cat[c]['credits']} credits" for c in sem['courses']]
    for line in lines:
        if y>780:page=doc.new_page();y=55
        page.insert_text((48,y),line,fontsize=11);y+=18
    data=doc.tobytes();doc.close();return data
def exports(r):
    if r['status']=='Solved':
        a,b=st.columns(2);a.download_button('Download CSV',table(r).to_csv(index=False),'gradpath.csv','text/csv');b.download_button('Download PDF',pdf_export(r),'gradpath.pdf','application/pdf')
def comparison_frame(results):return pd.DataFrame([{'Algorithm':r['algorithm'],'Status':r['status'],'Terms':len(r['semesters']) if r['status']=='Solved' else None,'Finish':finish(r),'Weighted schedule cost' if weighted else 'Schedule cost':r['cost'],'States':r['expanded'],'Peak frontier':r['peak'],'Runtime (s)':round(r['runtime'],6),'Pruned':r['pruned']} for r in results])
st.caption('Planning estimates • Official Bulletin course data; offering assumptions require review • Not official registration advice')
try:
    if page=='Dashboard':
        st.markdown('<div class="hero"><h1>Welcome to GradPath AI</h1><p>Plan your courses. Explore your future. Understand the AI behind your schedule.</p></div>',unsafe_allow_html=True)
        if not p:
            st.info('Upload your What-If Report in Academic Profile, or import the Abington program in Course Catalog.')
        else:
            st.write(f"**{p['major']}** · {p['standing']} · GPA {p['gpa']:.2f}")
            q=params();needed=closure(q['cat'],q['required'],set(q['completed']));a,b,c,d=st.columns(4);a.metric('Earned credits',p['earned']);b.metric('Planned courses',len(needed));c.metric('Planned credits',sum(cat[x]['credits'] for x in needed));d.metric('Estimated finish',finish(S.plan) if S.plan else 'Not generated')
            st.progress(min(1,p['earned']/p['total']),text=f"{p['earned']} of {p['total']} declared degree credits earned")
            if st.button('Generate graduation plan',type='primary'):S.plan=run();st.rerun()
            if S.plan and S.plan['status']=='Solved' and S.plan['semesters']:
                st.subheader('Upcoming semester');st.dataframe(pd.DataFrame([{'Course':x,'Name':cat[x]['name'],'Credits':cat[x]['credits']} for x in S.plan['semesters'][0]['courses']]),hide_index=True)
            ranking=priorities(cat,needed)
            if ranking:st.info(f"Priority: {ranking[0]['Course']} unlocks {ranking[0]['Unlocks']} remaining courses in the modeled graph.")
    elif page=='Academic Profile':
        st.title('Academic Profile');st.write('Upload your Penn State What-If Report to generate a personalized recommended course plan.')
        upload=st.file_uploader('Upload What-If Report (PDF)',type=['pdf'])
        if upload:
            report_id=hashlib.sha256(upload.getvalue()).hexdigest()
            if S.get('report_id')!=report_id:
                audit=extract_lionpath(upload.getvalue())
                raw_rows, S.audit_meta = audit if audit else (parse(extract_pdf(upload.getvalue()),cat),{})
                with st.spinner('Retrieving official Bulletin courses mentioned in your report...'):
                    S.cat,S.import_errors=import_codes({r['Course'] for r in raw_rows},cat)
                S.report_review=review_rows(raw_rows,S.cat)
                S.report_id=report_id;S.report_name=upload.name
                S.profile=None;S.plan=S.comparison=S.scenario=None
                st.rerun()
        if S.get('import_errors'):
            with st.expander('Bulletin import messages'):st.write(S.import_errors)
        if S.get('report_id'):
            st.caption('Report: '+S.get('report_name','Uploaded PDF'))
            rows=S.get('report_review',[])
            if not rows:
                st.warning('No course codes were detected. Use the manual entry section below, or upload a text-based report.')
            else:
                for row in rows:row['Catalog']='Available' if row['Course'] in cat else 'Missing'
                st.write('**Review extracted courses** — change incorrect statuses or mark false matches Ignore. For detected credit-based elective groups, the planner can choose reviewed eligible alternatives automatically.')
                st.caption('LionPATH course history takes precedence over repeated audit mentions. Complex degree requirements still need review.')
                edited=st.data_editor(pd.DataFrame(rows),hide_index=True,disabled=['Course','Catalog','Evidence'],key='review_'+S.report_id+str(len(cat)),column_config={'Status':st.column_config.SelectboxColumn('Status',options=['Completed','In progress','Remaining','Optional','Review','Ignore'],required=True)})
                new_rows=edited.to_dict('records')
                if new_rows!=S.report_review:
                    S.profile=None;S.plan=S.comparison=S.scenario=None
                S.report_review=new_rows
                missing=[r['Course'] for r in S.report_review if r['Status'] in ('Remaining','In progress') and r['Course'] not in cat]
                if missing:st.warning('These courses were not retrieved; check their codes or import their departments: '+', '.join(missing))
                st.info('The planner can use provisional offering terms automatically. Complex or unresolved prerequisites still require review in Course Catalog.')
                st.caption('Completed courses absent from the catalog are retained as prior credit. Unknown unfinished courses require reviewed catalog details; no prerequisites or availability are invented.')
        profile=S.profile or S.get('audit_meta',{}); codes=sorted(cat)
        if S.get('audit_meta'):
            meta=S.audit_meta
            st.write(f"Audit credits applied: {meta.get('applied','Unknown')} | Outstanding: {meta.get('needed','Unknown')}")
            for g in meta.get('groups',[]):st.info(f"{g['name']}: {g['needed']:g} credits needed; {len(g['choices'])} listed alternatives. The planner selects eligible choices using Bulletin rules and provisional offering terms when enabled.")
        from_report=bool(S.get('report_id') and S.get('report_review'))
        with st.form('profile_'+str(S.get('report_id','manual'))):
            values={}
            if not from_report:
                for key,label in [('completed','Completed courses'),('progress','In-progress courses'),('remaining','Remaining required courses'),('optional','Optional choices (not automatically required)')]:
                    values[key]=st.multiselect(label,codes,default=[x for x in profile.get(key,[]) if x in cat])
            else:
                values['additional']=st.multiselect('Additional required courses not detected in the PDF',codes,default=profile.get('additional',[]))
            a,b=st.columns(2);values['major']=a.text_input('Major',profile.get('major','Computer Science'));values['standing']=b.selectbox('Academic standing',['Freshman','Sophomore','Junior','Senior','Other'],index=['Freshman','Sophomore','Junior','Senior','Other'].index(profile.get('standing','Junior')));values['gpa']=a.number_input('GPA (confirm)',0.,4.,float(profile.get('gpa',0.0)),.01);values['total']=int(b.number_input('Degree credit requirement',1,300,int(profile.get('total',120))));values['earned']=int(a.number_input('Total earned credits (confirm from report)',0,300,int(profile.get('earned',0))))
            confirmed=st.checkbox('I reviewed the report, course statuses, elective choices, and catalog assumptions.')
            if st.form_submit_button('Generate recommended course plan',type='primary'):
                if not confirmed:raise ValueError('Confirm the academic information before planning.')
                if from_report:
                    values.update(profile_from_review(S.report_review,cat));values['remaining']=sorted(set(values['remaining'])|set(values['additional']));values['source']=S.get('report_name','Uploaded PDF')
                else:values['source']='Manual profile'
                all_selected=sum([values[k] for k in ['completed','progress','remaining','optional']],[])
                if len(set(all_selected))!=len(all_selected):raise ValueError('Course statuses must not overlap.')
                if from_report and S.get('audit_meta',{}).get('groups'):
                    groups=S.audit_meta['groups']
                    allowed=set(values['optional'])|set(values['remaining'])
                    groups=[g|{'choices':[c for c in g['choices'] if c in allowed]} for g in groups]
                    if any(not g['choices'] for g in groups):raise ValueError('An unmet requirement has no explicit course list; confirm it manually before planning.')
                    selected=recommend_groups(groups,params(values))
                    values['remaining']=sorted(set(values['remaining'])|selected-set(values['progress']))
                    values['optional']=sorted(set(values['optional'])-set(values['remaining']))
                if not values['remaining'] and not values['progress']:raise ValueError('No unfinished courses selected. Review the remaining requirements in your report.')
                S.profile=values;S.comparison=S.scenario=None
                S.signature=hashlib.sha256(json.dumps([values,cat,start,year,summer,limit,target,algorithm,assume,weighted,provisional],sort_keys=True).encode()).hexdigest()
                S.plan=search_plan(**params(values))
                if S.plan['status']=='Solved':st.success('Recommended plan generated from your confirmed academic profile.')
        if S.plan:
            st.subheader('Recommended course plan');show(S.plan);exports(S.plan)
            if S.profile and S.profile.get('optional'):st.info('Unselected optional courses are not included. Confirm all elective and credit requirements separately.')
            st.caption('Estimated completion of selected coursework, not certification of degree completion.')
    elif page=='Semester Planner':
        st.title('Semester Planner');st.write('Search valid semester combinations using your current preferences.')
        if S.profile:st.caption('Academic data source: '+S.profile.get('source','Demonstration or manual profile'))
        else:st.info('Upload a What-If Report in Academic Profile, review it, and generate a recommended plan.')
        if st.button('Generate graduation plan',type='primary'):S.plan=run()
        if S.plan:show(S.plan);exports(S.plan)
        else:st.info('Save a profile and generate a plan.')
    elif page=='Course Catalog':
        st.title('Course Catalog');st.info('Official university course descriptions. Abington program links do not establish actual campus semester availability.')
        q=st.text_input('Search courses').lower();st.dataframe(pd.DataFrame([{'Course':c,'Name':v['name'],'Credits':v['credits'],'Prerequisites':', '.join(v['prerequisites']),'Terms':', '.join(v['offered']),'Source':v['source']} for c,v in cat.items() if q in (c+' '+v['name']).lower()]),hide_index=True)
        st.subheader('Import Penn State Bulletin courses')
        st.caption('Abington Computer Science program: '+PROGRAM)
        if st.button('Import Abington Computer Science program',type='primary'):
            with st.spinner('Retrieving program and course pages...'):
                S.cat,S.import_errors=import_codes(fetch_program(),cat)
            st.rerun()
        dep=st.text_input('Department abbreviation','cmpsc')
        if st.button('Import department'):
            S.cat=cat|fetch_department(dep);st.rerun()
        if S.get('import_errors'):st.warning('Some records could not be retrieved.');st.write(S.import_errors)
        if cat:
            st.subheader('Review imported course rules and offerings')
            st.caption('The Bulletin does not establish Abington term offerings. Confirm these separately in LionPATH; planning assumptions must be explicitly selected.')
            code=st.selectbox('Course to review',sorted(cat));d=cat[code]
            st.write(d.get('bulletin_rules') or 'No prerequisite rule extracted; verify the source.')
            st.write('Bulletin credits: '+str(d.get('credit_text','')))
            st.write(d['source'])
            if d.get('description'):st.write(d['description'])
            name=st.text_input('Course title',d['name'],key='name_'+code)
            credits=st.number_input('Credits',0.0,24.0,float(d['credits']),0.5,key='credits_'+code)
            pr=st.multiselect('Required prior courses (all must be completed)',sorted((set(cat)|set(d['prerequisites']))-{code}),default=d['prerequisites'],key='pre_'+code)
            off=st.multiselect('Offering terms', ['Fall','Spring','Summer'],default=d['offered'],key='off_'+code)
            verified=st.checkbox('Offerings verified against actual Abington schedule',key='verified_'+code)
            confirm=st.checkbox('I reviewed the official prerequisite rules and selected appropriate modeled offerings',key='confirm_'+code)
            if st.button('Save reviewed course'):
                if not(name and credits and off and confirm):st.error('Complete the fields and confirm the rules.')
                else:
                    S.cat=cat|{code:d|dict(name=name,credits=credits,prerequisites=pr,offered=off,unverified=False,availability_verified=verified)};st.rerun()
            st.divider()
            assumed=st.multiselect('Assumed offerings for all courses with no recorded terms',['Fall','Spring','Summer'],default=['Fall','Spring'])
            if st.button('Apply explicit offering assumptions'):
                if not assumed:st.error('Select at least one assumed term.')
                else:
                    S.cat={c:(v|dict(offered=assumed,availability_verified=False) if not v['offered'] else v) for c,v in cat.items()};st.rerun()
            st.caption('Complex prerequisite rules remain blocked until reviewed individually.')
            if st.button('Import missing prerequisite records'):
                S.cat,S.import_errors=import_codes({pre for v in cat.values() for pre in v['prerequisites']},cat);st.rerun()
        if st.button('Save catalog locally'):
            from core.catalog import PATH
            PATH.write_text(json.dumps(cat,indent=2),encoding='utf-8');st.success('Catalog saved to data/courses.json.')
        st.download_button('Export current catalog',json.dumps(cat,indent=2),'courses.json','application/json')
        st.subheader('Transfer credit exploration');title=st.text_input('External course title');
        if title:st.dataframe(pd.DataFrame(transfer(cat,title)),hide_index=True);st.caption('Text similarity only — not an approved equivalency.')
    elif page=='Course Priorities':
        st.title('Course Priorities');q=params() if p else dict(cat=cat,required=[],completed=set());needed=closure(q['cat'],q['required'],set(q['completed']));ranking=priorities(cat,needed);st.dataframe(pd.DataFrame(ranking),hide_index=True)
        visible=st.multiselect('Courses in dependency graph',sorted(cat),default=sorted(needed)[:15]);graph=['digraph {','rankdir=LR;','node [shape=box style=rounded];']
        for c in visible:
            graph.append(json.dumps(c)+';')
            for pre in cat[c]['prerequisites']:
                if pre in visible:graph.append(json.dumps(pre)+' -> '+json.dumps(c)+';')
        st.graphviz_chart('\n'.join(graph+['}']));st.caption('Arrows point from prerequisite to dependent. Chain length and indirect dependents guide ranking.')
    elif page=='AI Search Lab':
        st.title('AI Search Lab');a,b,c=st.columns(3);a.info('BFS — FIFO queue, minimum term depth');b.info('UCS — priority queue ordered by accumulated cost');c.info('A* — accumulated cost + admissible lower bound');st.latex('f(n)=g(n)+h(n)');st.caption('Weighted cost = 1 + 0.05 × absolute deviation from preferred credits; disable weighting for equal-cost comparisons.')
        if st.button('Run all three algorithms',type='primary'):S.comparison=[run(algorithm=x) for x in ['BFS','UCS','A*']]
        if S.comparison:
            df=comparison_frame(S.comparison);st.dataframe(df,hide_index=True);st.bar_chart(df.set_index('Algorithm')['States']);st.bar_chart(df.set_index('Algorithm')['Runtime (s)'])
            selected=st.selectbox('Inspect search trace',['BFS','UCS','A*']);r=next(x for x in S.comparison if x['algorithm']==selected);trace=pd.DataFrame(r['trace']);st.dataframe(trace,hide_index=True);st.caption('First 300 expanded states; BFS g is depth. UCS/A* g is accumulated objective cost.');show(r)
    elif page=='What-If Analysis':
        st.title('What-If Analysis');q=params();scenario=st.selectbox('Scenario',['Delay a course','Drop or fail an in-progress course','Change credit target','Toggle summer'])
        changes={};course=None
        if scenario=='Delay a course':
            choices=sorted(closure(q['cat'],q['required'],set(q['completed'])));course=st.selectbox('Course',choices) if choices else None;delay=st.slider('Delay by enabled terms',1,4,1)
        elif scenario=='Drop or fail an in-progress course':course=st.selectbox('Course',p['progress']) if p['progress'] else None
        elif scenario=='Change credit target':changes['target']=st.slider('New preferred credits',1,limit,target)
        else:changes['summer']=not summer;changes['start']='Fall' if start=='Summer' and summer else start
        if st.button('Recalculate scenario',type='primary'):
            baseline=run()
            if baseline['status']!='Solved':raise ValueError('Generate a feasible baseline first.')
            if scenario=='Delay a course':
                if not course:raise ValueError('No remaining course to delay.')
                i=next(i for i,s in enumerate(baseline['semesters']) if course in s['courses']);changes['blocked']={course:i+delay}
            if scenario.startswith('Drop'):
                if not course:raise ValueError('No in-progress course selected.')
                changes['completed']=set(q['completed'])-{course};changes['required']=set(q['required'])|{course}
            S.scenario=(scenario,baseline,run(**changes))
        if S.scenario:
            label,base,rev=S.scenario;st.caption(label);a,b=st.columns(2);a.metric('Original finish',finish(base));b.metric('Revised finish',finish(rev));
            if rev['status']=='Solved':
                before={c:f"{s['term']} {s['year']}" for s in base['semesters'] for c in s['courses']};after={c:f"{s['term']} {s['year']}" for s in rev['semesters'] for c in s['courses']};st.dataframe(pd.DataFrame([{'Course':c,'Before':before.get(c,'Not planned'),'After':after.get(c,'Not planned')} for c in sorted(before.keys()|after.keys()) if before.get(c)!=after.get(c)]),hide_index=True)
            show(rev)
    else:
        st.title('Results & Comparison')
        if S.plan:show(S.plan);exports(S.plan)
        if S.comparison:
            df=comparison_frame(S.comparison);st.dataframe(df,hide_index=True);st.download_button('Export algorithm metrics',df.to_csv(index=False),'comparison.csv','text/csv');
            for r in S.comparison:
                with st.expander(r['algorithm']+' schedule'):st.dataframe(table(r),hide_index=True)
        if S.scenario:st.write(f'Scenario: {S.scenario[0]} — {finish(S.scenario[1])} → {finish(S.scenario[2])}')
        if not (S.plan or S.comparison or S.scenario):st.info('Run the planner or AI Search Lab to populate results.')
except (ValueError,RuntimeError) as e:st.error(str(e))
except Exception as e:st.error(f'Unable to complete this action: {e}')
st.divider();st.caption('GradPath AI • CMPSC 441 • Verify all degree requirements with your academic adviser.')
