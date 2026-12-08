"""How to say a word the English dictionary does not have, as Kokoro's phonemes.

Here such a word is most often a Thai name in Latin letters, and English rules read those badly (Phuket would sound like
a swear word). So a word that can be split into Thai syllables, as the Royal Institute writes them (ph = พ, th = ท,
ai = ไ), is read that way. Anything else is guessed by PyThaiTTS's English rules. A name that is still wrong goes into
lexicon.en.json, spelled the way it sounds.
"""

import re
from importlib import import_module

_INITIALS = {
    "khr": "kɹ", "khl": "kl", "khw": "kw", "phr": "pɹ", "phl": "pl", "thr": "tɹ",
    "kr": "kɹ", "kl": "kl", "kw": "kw", "pr": "pɹ", "pl": "pl", "tr": "tɹ",
    "ph": "p", "th": "t", "kh": "k", "ch": "ʧ", "ng": "ŋ",
    "b": "b", "d": "d", "f": "f", "h": "h", "j": "ʤ", "k": "k", "l": "l", "m": "m", "n": "n", "p": "p", "r": "ɹ",
    "s": "s", "t": "t", "v": "w", "w": "w", "y": "j",
}  # fmt: skip
_VOWELS = {
    "ueai": "uˈI", "iao": "iˈW", "uai": "wˈI", "aeo": "ˈæO", "uea": "ˈuə", "oei": "ˈɜi",
    "ai": "ˈI", "ao": "ˈW", "ae": "ˈæ", "ia": "ˈiə", "ua": "ˈuə", "ue": "ˈu", "oe": "ˈɜ", "oi": "ˈY", "ui": "ˈui",
    "eo": "ˈAO", "io": "ˈiu", "iu": "ˈiu", "ee": "ˈi", "oo": "ˈu",
    "a": "ˈɑ", "e": "ˈɛ", "i": "ˈi", "o": "ˈO", "u": "ˈu",
}  # fmt: skip
_FINALS = {"ng": "ŋ", "k": "k", "m": "m", "n": "n", "p": "p", "t": "t"}


def _any(sounds: dict[str, str]) -> str:
    return "|".join(sorted(sounds, key=len, reverse=True))


# A consonant ends a syllable only when no vowel follows it: Su-thep, not Sut-hep.
_SYLLABLE = re.compile(rf"({_any(_INITIALS)})?({_any(_VOWELS)})((?:{_any(_FINALS)})(?![aeiou])(?!h[aeiourlw]))?")
_LONGEST = 40


def phonemes(word: str) -> str | None:
    """None when there is nothing to go by: not Latin letters."""
    letters = word.lower().replace("'", "").replace("’", "")
    if not re.fullmatch(r"[a-z]{1,40}", letters):
        return None
    return _thai(letters) or _english(letters)


def _thai(letters: str) -> str | None:
    sounds, position = [], 0
    while position < len(letters):
        m = _SYLLABLE.match(letters, position)
        # Only the first syllable may start with a vowel: anything else is hardly a Thai name.
        if not m or (position and not m[1]):
            return None
        sounds.append(_INITIALS.get(m[1], "") + _VOWELS[m[2]] + _FINALS.get(m[3], ""))
        position = m.end()
    # Thai names are stressed at the end.
    return "".join(s.replace("ˈ", "") for s in sounds[:-1]) + sounds[-1]


_TO_KOKORO = [
    ("eɪ", "A"), ("aɪ", "I"), ("oʊ", "O"), ("aʊ", "W"), ("ɔɪ", "Y"), ("tʃ", "ʧ"), ("dʒ", "ʤ"), ("ɚ", "əɹ"),
    ("ɜːɹ", "ɜɹ"), ("ɜː", "ɜɹ"), ("ɒ", "ɑ"), ("ː", ""), (".", ""), ("e", "ɛ"), ("a", "ɑ"), ("o", "ɔ"),
]  # fmt: skip
_SOUNDS = frozenset("AIOWYbdfhijklmnpstuvwzæðŋɑɔəɛɜɡɪɹʃʊʌʒʤʧˈˌθ")


def _english(letters: str) -> str | None:
    rules = import_module("pythaitts.pretrained.fastthaig2p.en_g2p")  # the package's own name en_g2p is a function
    sounds = rules._rule_based_en_to_ipa(letters)
    for written, sound in _TO_KOKORO:
        sounds = sounds.replace(written, sound)
    # Kokoro's stress mark stands before the vowel, not before the syllable.
    sounds = re.sub(r"([ˈˌ])([^AIOWYiuæɑɔəɛɜɪʊʌˈˌ]+)", r"\2\1", sounds)
    return sounds if sounds and set(sounds) <= _SOUNDS else None
