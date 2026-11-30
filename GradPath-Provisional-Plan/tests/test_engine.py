import json
from pathlib import Path
def fixture_catalog(): return json.loads(Path(__file__).with_name("sample_catalog.json").read_text())
import pytest
from core.search import search_plan,closure,term_at
from core.catalog import priorities,load_catalog,transfer
from processing.report_parser import parse

def test_availability_and_wait():
    cat={'A':dict(credits=3,prerequisites=[],offered=['Spring'])}
    for a in ['BFS','UCS','A*']:
        r=search_plan(cat,['A'],algorithm=a,start='Fall');assert r['status']=='Solved';assert r['semesters'][0]['courses']==[];assert r['semesters'][1]['term']=='Spring'
def test_prerequisites_and_delay():
    cat={'A':dict(credits=3,prerequisites=[],offered=['Fall','Spring']),'B':dict(credits=3,prerequisites=['A'],offered=['Fall','Spring']),'C':dict(credits=3,prerequisites=[],offered=['Fall','Spring'])}
    for a in ['BFS','UCS','A*']:
        r=search_plan(cat,['B','C'],algorithm=a,blocked={'A':1},target=6,limit=6);assert r['status']=='Solved';assert 'A' not in r['semesters'][0]['courses'];assert 'C' in r['semesters'][0]['courses'];assert 'B' in r['semesters'][2]['courses']
def test_cost_agreement():
    c=fixture_catalog();kw=dict(cat=c,required=['CMPSC 465','STAT 200'],completed=['CMPSC 132','MATH 140'],limit=9,target=6)
    assert search_plan(**kw,algorithm='UCS')['cost']==search_plan(**kw,algorithm='A*')['cost']
def test_parse():
    c=fixture_catalog();r=parse('Completed\nCMPSC 131\nNot satisfied\nCMPSC 132\nIn progress\nMATH 140',c);assert [x['Status'] for x in r]==['Completed','Remaining','In progress']
def test_priority():
    c=fixture_catalog();r=priorities(c,closure(c,['CMPSC 441'],set()));assert r[0]['Unlocks']>=2;assert transfer(c,'Calculus I')[0]['Course']=='MATH 140'
def test_cycle():
    with pytest.raises(ValueError):closure({'A':{'prerequisites':['A']}},['A'],set())
def test_empty():assert search_plan({},[])['status']=='Solved'
def test_calendar():assert term_at('Fall',2027,1,True)==('Spring',2028)
