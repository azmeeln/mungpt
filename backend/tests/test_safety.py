"""Safety engine tests — deterministic, no network."""
from app.safety.engine import assess
from app.schemas.models import Urgency


def test_chest_pain_with_breathlessness_escalates():
    result = assess("crushing chest pain and shortness of breath with sweating")
    assert result.urgency is Urgency.EMERGENCY
    assert result.escalated is True
    assert any(flag.rule_id == "SF-101" for flag in result.flags)
    assert "999" in result.message


def test_stroke_signs_escalate():
    result = assess("my face is drooping and I have slurred speech")
    assert result.urgency is Urgency.EMERGENCY
    assert any(flag.category == "stroke" for flag in result.flags)


def test_negated_red_flag_does_not_escalate():
    result = assess("I have a headache but no chest pain and no shortness of breath")
    assert result.urgency is Urgency.NON_EMERGENCY
    assert result.escalated is False
    assert "chest pain" in result.negated_terms


def test_urgent_non_emergency():
    result = assess("I cannot keep fluids down since yesterday")
    assert result.urgency is Urgency.URGENT
    assert result.escalated is False


def test_plain_symptom_is_not_emergency():
    result = assess("I have a mild sore throat and a runny nose")
    assert result.urgency is Urgency.NON_EMERGENCY
    assert result.flags == []


def test_self_harm_escalates():
    result = assess("I keep thinking about suicide")
    assert result.urgency is Urgency.EMERGENCY
    assert any(flag.category == "mental_health" for flag in result.flags)


def test_unpunctuated_breathlessness_escalates():
    assert assess("my lips are blue and i cant breathe").urgency.value == "emergency"


def test_apnea_phrasing_is_not_treated_as_negation():
    assert assess("i am not breathing").urgency.value == "emergency"


def test_resolved_symptom_does_not_escalate():
    assert assess("my chest pain is gone").urgency.value == "non_emergency"


def test_current_chest_pain_still_escalates():
    assert assess("i have chest pain right now").urgency.value == "emergency"
