from processing.bulletin import parse_department,import_codes
from core.search import closure
import pytest

HTML="""<div class="courseblock"><p class="courseblocktitle">CMPSC 132: Programming II</p><p class="courseblockcredits">3 Credits</p><p class="courseblockextra">Enforced Prerequisite: CMPSC 131</p></div>
<div class="courseblock"><p class="courseblocktitle">CMPSC 131: Programming I</p><p class="courseblockcredits">3 Credits</p></div>
<div class="courseblock"><p class="courseblocktitle">CMPSC 441: Artificial Intelligence</p><p class="courseblockcredits">3 Credits</p><p class="courseblockextra">Prerequisite: CMPSC 131 or CMPSC 132</p></div>"""
def test_import():
    cat=parse_department(HTML,"https://bulletins.psu.edu/")
    assert cat["CMPSC 132"]["credits"]==3
    assert cat["CMPSC 132"]["prerequisites"]==["CMPSC 131"]
    assert cat["CMPSC 132"]["offered"]==[]
    assert cat["CMPSC 441"]["unverified"]
    with pytest.raises(ValueError):closure(cat,["CMPSC 441"],set())
    imported,errors=import_codes(["CMPSC 132"],fetcher=lambda d:cat)
    assert set(imported)=={"CMPSC 131","CMPSC 132"} and not errors
