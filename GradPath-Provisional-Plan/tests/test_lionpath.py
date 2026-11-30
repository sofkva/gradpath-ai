from core.electives import recommend_groups
from processing.lionpath import HISTORY

def test_history_grade_and_credit():
    m=HISTORY.search('  ACCTG 211 Fin Mgl Acc Dec Mk 4.00 SP 2025 A EN\n')
    assert m.groups()==('ACCTG','211','4.00','SP','2025','A','EN')

def test_elective_choice_respects_crosslisting():
    cat={c:{'credits':3,'prerequisites':[],'offered':['Spring']} for c in ['MATH 415','STAT 415','CMPSC 313']}
    settings=dict(cat=cat,required=[],completed=[],start='Spring',year=2027)
    chosen=recommend_groups([dict(name='Additional courses',needed=6,choices=list(cat))],settings)
    assert len(chosen)==2 and 'CMPSC 313' in chosen
    assert not {'MATH 415','STAT 415'}<=chosen


def test_provisional_elective_recommendation():
    from core.provisional import planning_catalog
    from core.search import search_plan
    cat={c:dict(name=c,credits=3,prerequisites=[],offered=[],unverified=False) for c in ['CMPSC 313','CMPSC 412']}
    cat['CMPSC 412'].update(unverified=True,bulletin_rules='Prerequisite: CMPSC 131 or CMPSC 132',credit_text='3 Credits')
    modeled=planning_catalog(cat,{'CMPSC 132'})
    settings=dict(cat=modeled,required=[],completed=['CMPSC 132'],start='Spring',year=2027)
    chosen=recommend_groups([dict(name='Additional Comp Sci/Math/Stat',needed=6,choices=list(cat))],settings)
    result=search_plan(**(settings|dict(required=chosen)))
    assert result['status']=='Solved' and result['semesters'][0]['credits']==6
    assert not cat['CMPSC 313']['offered'] and not modeled['CMPSC 313']['availability_verified']
    assert modeled['CMPSC 412']['prerequisites']==['CMPSC 132']


def test_complex_rules_not_bypassed():
    from core.provisional import planning_catalog
    cat={'CMPSC 412':dict(name='Example',credits=3,prerequisites=[],offered=[],unverified=True,bulletin_rules='Prerequisite: permission of instructor',credit_text='3 Credits')}
    assert planning_catalog(cat,set())['CMPSC 412']['unverified']
