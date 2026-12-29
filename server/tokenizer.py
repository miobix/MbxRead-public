"""kiwipiepy wrapper: text -> eojeol tokens with a heuristic dictionary-form lemma.

Eojeols are runs of non-whitespace in the original text. Each eojeol's morphemes
(from kiwi.tokenize) are inspected to pick a single "primary" morpheme, which
determines the emitted lemma. See docs/ARCHITECTURE.md / SPEC.md section 6 for the
rule order. Wrong guesses are expected and acceptable — the UI lets the user correct
the lemma before saving; a crash or a missing offset is the only real bug.
"""
import re
from dataclasses import dataclass

from kiwipiepy import Kiwi

_kiwi = Kiwi()

_HADA_NOUN_TAGS = {"NNG", "NNP", "XR"}
# Humble 드리다 only adds politeness, so the noun stays the lemma (설명드려요 -> 설명).
_HUMBLE = "드리"
# 당하다 is tagged as a plain verb, not a suffix.
_NOUN_VERBS = {"당하"}
_VERB_PREFIXES = ("VV", "VA", "VX")
_STANDALONE_TAGS = {"NNG", "NNP", "NNB", "NR", "NP", "MAG", "MAJ", "IC"}
_NOUN_TAGS = {"NNG", "NNP", "NNB", "NR", "NP"}

# Symbol tags stripped off an eojeol's ends (SSO/SSC are newer kiwi's split of SS).
_SYMBOL_TAGS = {"SF", "SP", "SS", "SSO", "SSC", "SE", "SO", "SW"}

# 들/씩/쯤 are not part of the word (사람들 → 사람); other XSN suffixes form a
# compound lemma (자연계의 → 자연계).
_XSN_NOT_MERGED = {"들", "씩", "쯤"}
_WHOLE = {"그쯤", "이쯤", "저쯤"}
# Words kiwi can misread as determiner + counter.
_NOT_SPLIT = {("세", "대"), ("저", "점")}

_EOJEOL_RE = re.compile(r"\S+")


@dataclass(frozen=True)
class Token:
    surface: str
    s: int
    e: int
    lemma: str
    pos: str


def tokenize(text: str) -> list[Token]:
    morphs = _kiwi.tokenize(text)
    tokens: list[Token] = []

    morph_idx = 0
    n_morphs = len(morphs)

    for eojeol in _EOJEOL_RE.finditer(text):
        estart, eend = eojeol.start(), eojeol.end()

        while morph_idx < n_morphs and morphs[morph_idx].start < estart:
            morph_idx += 1
        eo_morphs = []
        while morph_idx < n_morphs and morphs[morph_idx].start < eend:
            eo_morphs.append(morphs[morph_idx])
            morph_idx += 1

        if not eo_morphs:
            continue

        # Otherwise a leading 〈 or " becomes the first morpheme and the word gets no
        # token at all. Internal symbols (이야기?라고) stay.
        lo, hi = 0, len(eo_morphs)
        while lo < hi and eo_morphs[lo].tag in _SYMBOL_TAGS:
            lo += 1
        while hi > lo and eo_morphs[hi - 1].tag in _SYMBOL_TAGS:
            hi -= 1
        core = eo_morphs[lo:hi]
        if not core:
            continue

        lemma, pos = _resolve_lemma(core)
        if lemma is None:
            continue

        cstart, cend = core[0].start, core[-1].end
        tokens.append(
            Token(surface=text[cstart:cend], s=cstart, e=cend, lemma=lemma, pos=pos)
        )

    return tokens


def _resolve_lemma(eo_morphs: list) -> tuple[str | None, str | None]:
    first = eo_morphs[0]
    second = eo_morphs[1] if len(eo_morphs) > 1 else None

    if first.tag == "MM" and second is not None and (first.form, second.form) in _NOT_SPLIT:
        return first.form + second.form, "NNG"

    # A counter after digits (3시 -> 시), a noun after a determiner (이사람 -> 사람).
    if second is not None and (
        (first.tag == "SN" and second.tag == "NNB")
        or (first.tag == "MM" and second.tag in _NOUN_TAGS)
    ):
        if (first.form, second.form) == ("한", "번"):
            return "한번", "MAG"
        # 그걸로/이걸로: 걸 is 것 + 을, saved as 거.
        if first.tag == "MM" and second.form == "걸":
            return "거", "NNB"
        return _resolve_lemma(eo_morphs[1:])

    # Rule 1: noun + verb/adjective suffix (해결됐어요 -> 해결되다, 평화로운 -> 평화롭다);
    # 잘/못 + 하 is one verb. Tags carry -R/-I variants, hence startswith.
    if second is not None and second.form != _HUMBLE:
        is_suffix = second.tag.startswith(("XSV", "XSA"))
        if (
            (first.tag in _HADA_NOUN_TAGS and is_suffix)
            or (first.form in {"잘", "못"} and first.tag == "MAG" and is_suffix)
            or (first.tag in _NOUN_TAGS and second.form in _NOUN_VERBS)
        ):
            pos = "VA" if second.tag.startswith("XSA") else "VV"
            return first.form + second.form + "다", pos

    # Rule 2: verb/adjective stem (입고 -> 입다, 갔다 -> 가다, 예뻐요 -> 예쁘다)
    if first.tag.startswith(_VERB_PREFIXES):
        return first.form + "다", first.tag

    # Rule 3: bare noun/adverb/etc (학교에 -> 학교); a noun absorbs XSN suffixes (자연계의 -> 자연계)
    if first.tag in _STANDALONE_TAGS:
        lemma = first.form
        # kiwi reads some N쯤 as one noun; 그쯤/이쯤 keep theirs.
        if first.tag == "NNG" and len(lemma) > 2 and lemma.endswith("쯤"):
            lemma = lemma[:-1]
        if first.tag in _NOUN_TAGS:
            for m in eo_morphs[1:]:
                if m.tag == "XSN" and (m.form not in _XSN_NOT_MERGED or lemma + m.form in _WHOLE):
                    lemma += m.form
                else:
                    break
        return lemma, first.tag

    if first.tag == "MM":
        return first.form, first.tag

    # Rule 4: eojeol is only particles/endings/symbols/numbers -> no token
    return None, None
