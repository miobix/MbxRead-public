import pytest

from server.tokenizer import tokenize

# (input eojeol, expected lemma)
CONJUGATION_CASES = [
    ("입고", "입다"),
    ("입었어요", "입다"),
    ("했어요", "하다"),
    ("공부했어요", "공부하다"),
    ("학교에", "학교"),
    ("갔다", "가다"),
    ("예뻐요", "예쁘다"),
    ("사람들이", "사람"),
    ("학생이에요", "학생"),
]


# A word wrapped in brackets/quotes (or trailed by punctuation) must still yield a
# token — a leading symbol morpheme used to swallow the whole eojeol, so clicking it
# opened nothing and a saved term never highlighted. The stripped surface covers just
# the word, not the surrounding punctuation.
LEADING_SYMBOL_CASES = [
    ("〈자연계의", "자연계", "자연계의"),
    ("<자연계의", "자연계", "자연계의"),
    ('"학교에', "학교", "학교에"),
    ("(사람들이)", "사람", "사람들이"),
    ("…진짜", "진짜", "진짜"),
    ("좋았다!", "좋다", "좋았다"),
]

# Noun-derivational suffixes (XSN) glue onto the head noun as one compound lemma,
# except the plural 들 which stays dropped (사람들이 -> 사람).
COMPOUND_NOUN_CASES = [
    ("자연계의", "자연계"),
    ("가능성", "가능성"),
    ("사람들이", "사람"),
]


# (sentence, eojeol, expected lemma): UNIT_8_AUDIT item 10, checked in context.
SENTENCE_CASES = [
    ("문제가 해결됐어요.", "해결됐어요", "해결되다"),
    ("일이 시작됐다.", "시작됐다", "시작되다"),
    ("아이를 교육시켰다.", "교육시켰다", "교육시키다"),
    ("친구를 걱정시켰어.", "걱정시켰어", "걱정시키다"),
    ("사랑받는 사람이 되고 싶어.", "사랑받는", "사랑받다"),
    ("그는 거절당했다.", "거절당했다", "거절당하다"),
    ("자연스럽게 말했다.", "자연스럽게", "자연스럽다"),
    ("평화로운 마을이다.", "평화로운", "평화롭다"),
    ("정말 남자답다.", "남자답다", "남자답다"),
    ("노래를 잘해요.", "잘해요", "잘하다"),
    ("가지 못했다.", "못했다", "못하다"),
    ("새 옷을 샀다.", "새", "새"),
    ("모든 사람이 알아.", "모든", "모든"),
    ("한번 해 볼게.", "한번", "한번"),
    ("지금 3시예요.", "3시예요", "시"),
    ("10년 동안 살았다.", "10년", "년"),
    ("하나씩 천천히 해.", "하나씩", "하나"),
    ("시간쯤 걸려요.", "시간쯤", "시간"),
    # Deliberately unchanged: humble 드리다 keeps the noun, compounds are not joined.
    ("선생님께 부탁드렸어요.", "부탁드렸어요", "부탁"),
    ("자세히 설명드릴게요.", "설명드릴게요", "설명"),
    ("오늘 기자회견이 열렸다.", "기자회견이", "기자"),
    ("그쯤 해 둬.", "그쯤", "그쯤"),
    # kiwi can split these into determiner + bound noun.
    ("세대", "세대", "세대"),
    ("저점에서 샀다.", "저점에서", "저점"),
    ("그걸로 해.", "그걸로", "거"),
    ("이걸로는 안 돼.", "이걸로는", "거"),
]


@pytest.mark.parametrize("text,word,expected_lemma", SENTENCE_CASES)
def test_lemma_in_sentence(text, word, expected_lemma):
    start = text.index(word)
    lemmas = [t.lemma for t in tokenize(text) if start <= t.s < start + len(word)]
    assert lemmas == [expected_lemma], f"{word!r} -> {lemmas}, expected {expected_lemma!r}"


@pytest.mark.parametrize("text,expected_lemma", CONJUGATION_CASES)
def test_conjugation_lemma(text, expected_lemma):
    tokens = tokenize(text)
    lemmas = [t.lemma for t in tokens]
    assert expected_lemma in lemmas, f"{text!r} -> {lemmas}, expected {expected_lemma!r}"


@pytest.mark.parametrize("text,expected_lemma", COMPOUND_NOUN_CASES)
def test_compound_noun_lemma(text, expected_lemma):
    lemmas = [t.lemma for t in tokenize(text)]
    assert lemmas == [expected_lemma], f"{text!r} -> {lemmas}, expected [{expected_lemma!r}]"


@pytest.mark.parametrize("text,expected_lemma,expected_surface", LEADING_SYMBOL_CASES)
def test_leading_symbol_yields_token(text, expected_lemma, expected_surface):
    tokens = tokenize(text)
    assert len(tokens) == 1, f"{text!r} -> {[t.surface for t in tokens]}"
    tok = tokens[0]
    assert tok.lemma == expected_lemma, f"{text!r} -> {tok.lemma!r}"
    assert tok.surface == expected_surface, f"{text!r} -> {tok.surface!r}"
    assert text[tok.s : tok.e] == tok.surface


@pytest.mark.parametrize("text,_", CONJUGATION_CASES)
def test_offsets_round_trip(text, _):
    tokens = tokenize(text)
    for t in tokens:
        assert text[t.s : t.e] == t.surface


def test_multi_sentence_text_offsets_round_trip():
    text = "그는 옷을 입고 나갔다. 날씨가 좋아서 기분이 좋았다! 학교에 가야 할까?"
    tokens = tokenize(text)
    assert tokens
    for t in tokens:
        assert text[t.s : t.e] == t.surface
    lemmas = {t.lemma for t in tokens}
    assert "입다" in lemmas
    assert "학교" in lemmas


def test_mixed_latin_digits_punctuation_does_not_crash():
    text = "hello world 123, 오늘은 2026년 7월 21일이에요! ㅋㅋㅋ 진짜 좋아요~~"
    tokens = tokenize(text)
    for t in tokens:
        assert text[t.s : t.e] == t.surface


def test_particle_only_text_does_not_crash():
    text = "을 를 는 이 가"
    tokens = tokenize(text)
    for t in tokens:
        assert text[t.s : t.e] == t.surface


def test_empty_string_returns_no_tokens():
    assert tokenize("") == []


def test_whitespace_only_returns_no_tokens():
    assert tokenize("   \n\t  ") == []
