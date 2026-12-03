"""Tests for the bilingual query interpretation layer."""
import pytest

from app.services import language


@pytest.fixture(autouse=True)
def _clean_cache():
    language.reset_cache()
    yield
    language.reset_cache()


def test_english_passes_through_untouched():
    result = language.interpret("I have a dry cough and a mild fever")
    assert result.language == "en"
    assert result.english == "I have a dry cough and a mild fever"
    assert result.method == "passthrough"
    assert result.translated is False


def test_malay_symptom_is_translated_and_pronoun_dropped():
    result = language.interpret("saya sakit perut")
    assert result.language == "ms"
    assert result.english == "abdominal pain"
    assert "saya" not in result.english
    assert result.symptoms == ("abdominal pain",)
    assert result.method == "lexicon"


def test_multiple_symptoms_preserve_topic_order():
    result = language.interpret("sakit dada dan sesak nafas")
    assert result.symptoms == ("chest pain", "shortness of breath")
    assert result.english == "chest pain shortness of breath"


def test_duration_words_become_digits():
    result = language.interpret("demam dan batuk selama tiga hari")
    assert "3 days" in result.english
    assert result.symptoms == ("fever", "cough")


def test_negation_is_preserved_and_scoped_at_contrast():
    result = language.interpret("saya tiada demam tapi batuk")
    assert "fever" in result.negated
    assert "cough" in result.symptoms
    assert "fever" not in result.symptoms


def test_cannot_breathe_is_a_symptom_not_a_negation():
    result = language.interpret("saya tidak boleh bernafas")
    assert result.symptoms == ("difficulty breathing",)
    assert result.negated == ()


def test_unknown_malay_falls_back_to_the_original_text():
    result = language.interpret("berapa harga rumah di Kota Bharu")
    assert result.language == "ms"
    assert result.symptoms == ()
    assert result.english.strip()


def test_non_latin_script_is_flagged_for_translation():
    assert language.detect_language("మీరు ఎలా ఉన్నారు") == "other"


def test_interpretation_is_cached():
    first = language.interpret("saya sakit perut")
    second = language.interpret("saya sakit perut")
    assert first is second


def test_query_with_only_spaces_is_rejected():
    from pydantic import ValidationError
    from app.schemas.models import ChatRequest

    with pytest.raises(ValidationError):
        ChatRequest(query="    ")


def test_control_characters_are_stripped():
    from app.schemas.models import ChatRequest

    assert ChatRequest(query="fe\u0000ver").query == "fever"
    assert ChatRequest(query="  fever \n cough  ").query == "fever cough"
