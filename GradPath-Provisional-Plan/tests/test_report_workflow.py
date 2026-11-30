import json
from pathlib import Path
def fixture_catalog(): return json.loads(Path(__file__).with_name("sample_catalog.json").read_text())
import pymupdf
import pytest
from core.catalog import load_catalog
from core.search import search_plan
from processing.report_parser import extract_pdf, parse, review_rows, profile_from_review


def test_pdf_to_recommended_schedule():
    catalog=fixture_catalog()
    doc=pymupdf.open(); page=doc.new_page()
    page.insert_text((50,50),'Completed\nCMPSC 131\nMATH 140\nIn progress\nCMPSC 132\nRemaining requirements\nCMPSC 221\nMATH 141\nChoose from\nSTAT 200',fontsize=11)
    data=doc.tobytes();doc.close()
    profile=profile_from_review(review_rows(parse(extract_pdf(data),catalog),catalog),catalog)
    assert set(profile['completed'])=={'CMPSC 131','MATH 140'}
    assert profile['progress']==['CMPSC 132']
    assert set(profile['remaining'])=={'CMPSC 221','MATH 141'}
    for algorithm in ['BFS','UCS','A*']:
        result=search_plan(catalog,profile['remaining'],set(profile['completed']+profile['progress']),algorithm=algorithm)
        assert result['status']=='Solved'
        planned={c for term in result['semesters'] for c in term['courses']}
        assert planned=={'CMPSC 221','MATH 141'}


def test_unknown_and_conflict_require_review():
    catalog=fixture_catalog()
    rows=review_rows(parse('Completed\nCMPSC 131\nRemaining\nCMPSC 131\nZZZZ 333',catalog),catalog)
    with pytest.raises(ValueError,match='Review the status'):profile_from_review(rows,catalog)
    rows[0]['Status']='Completed'
    with pytest.raises(ValueError,match='missing from the catalog'):profile_from_review(rows,catalog)


def test_alternative_courses_not_automatically_required():
    catalog=fixture_catalog()
    rows=review_rows(parse('Remaining\nSTAT 200 or MATH 141',catalog),catalog)
    assert not profile_from_review(rows,catalog)['remaining']
