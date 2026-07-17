from app.domain import Change
from app.guards import escape_latex, summary_change_percent, validate_changes
def test_summary_guard_math(): assert summary_change_percent("one two three four five", "one two three four six") == 20.0
def test_latex_escape(): assert escape_latex("50% & #") == "50\\% \\& \\#"
def test_skill_list_with_every_skill_in_source_is_compliant():
    change=Change(id="C1",kind="skill",after="Python, FastAPI, PostgreSQL",evidence_ids=["E1"])
    assert validate_changes([change],{"E1"},source_text="Built REST APIs in Python and FastAPI at Acme Corp, using PostgreSQL.")==[]
def test_skill_list_with_one_missing_skill_is_flagged():
    change=Change(id="C1",kind="skill",after="Python, Kubernetes",evidence_ids=["E1"])
    assert validate_changes([change],{"E1"},source_text="Built REST APIs in Python at Acme Corp.")==["C1: skill is not in source inventory"]
