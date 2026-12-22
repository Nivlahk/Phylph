"""
nefs_converter.py -- NEFS <-> IPA bidirectional converter.
Derived from NEFS Specification v3, Appendix A, revised as v4.

Consonant rows (low nibble), every place column:
  0/1 fricative, voiced/voiceless       8 nasal
  2/3 stop, voiced/voiceless            9 approximant
  4   implosive (voiced)                A lateral approximant
  5   click (voiceless)                 B trill
  6/7 second fricative pair             C tap / flap
      (ɮ ɬ alveolar, ʑ ɕ alveolo-palatal, D lateral flap
       ɧ palatal-velar, ʍ labial-velar)
  Rows 0-7 are exactly the obstruents and rows 8-D exactly the sonorants:
  bit 3 is [sonorant]. In rows 0-7 bit 0 is voicing (0 voiced, 1 voiceless).
  The high nibble is the place column (dental 0x3_, alveolar 0x4_, ...).

Aspiration and non-release are written as IPA writes them: base + modifier.
  pʰ = p (0x13) + ʰ (0xDE),   p̚ = p (0x13) + ̚ (0x0E)

Other v4 changes from v3:
  - velar voiced stop stored as IPA ɡ (U+0261); ASCII g still accepted on input
  - vowel table is low 0x4-0x8; pitch is low 0x9-0xB (classify_byte fixed)
  - modifiers fixed to bare forms: 0x7E ʲ, 0x6E ʲʲ, 0xDE ʰ, 0xEE ʰʰ
  - new modifiers: 0xD0 ʱ, 0xD1 ˠ, 0xD2 ͈, 0xD3 ͉ (block 0xD0-0xD3);
    0xE0 ̩ syllabic, 0xE1 ̯ non-syllabic, 0xE2 ˑ half-long (stress table)
  - epiglottal column follows the row scheme: 0xB0 ʢ, 0xB1 ʜ (new), 0xB3 ʡ
  - input canonicalised to NFD (matching table keys); Sinological ȶ ȡ ȵ ȴ,
    withdrawn ligatures ʨ ʥ ʦ ʣ ʧ ʤ and curl letters ʆ ʓ mapped to official
    IPA; ɫ -> lˠ; ring above maps to ring below
  - lateral row frozen; ɥ (0x2A) stays in the labiodental lateral cell
  - reconciled with the Tessera renderer (Dec 2026): 0x64 ᶑ retroflex implosive
    (the empty implosive cell of the retroflex column); ᶣ -> ʷʲ, capital R -> r
  - spec v4.2 (Dec 21 2026):
      * six affricate bytes in IPA's empty stop cells (spec §8.2):
        0x22 b͡v  0x23 p͡f  0x32 d̪͡ð  0x33 t̪͡θ  0x52 d͡ʒ  0x53 t͡ʃ
        tʃ and dʒ take their byte tied or not (and t̠ʃ d̠ʒ too); the other four
        only when tied (cupful, eighth are clusters). Any other tied pair is
        stop + fricative and the lost tie is reported (spec §10.2).
      * prosody marks (option C): column F rows 0-3 are phrase marks
        0xF0 ↗ global rise, 0xF1 ‖, 0xF2 |, 0xF3 ↘ global fall;
        row F holds every tone mark, so 0xFF is ꜜ downstep (↓ accepted).
      * ɚ -> ə˞, ɝ -> ɜ˞; whitespace -> 0x0F (decoded as a space)
      * unmapped symbols are reported with their position (spec §10.2)
      * features(b) applies the spec's exception tables (§4, §5)
      * ʔ moves from 0xC2 to 0xC3, the voiceless stop cell of the glottal
        column, so its voicing reads from the bits like every other stop
"""
from __future__ import annotations
import re
import unicodedata
import warnings
from typing import Dict, List, Tuple

_NEFS_TO_IPA: Dict[int, str] = {
    # Diacritic column 0x0_
    0x00:"\u02C8", 0x01:"\u0318", 0x02:"\u02CC", 0x03:"\u0319",
    0x04:"\u031D", 0x05:"\u031E", 0x06:"\u031F", 0x07:"\u0320",
    0x08:"\u02DE", 0x09:"\u0308", 0x0A:"\u0324", 0x0B:"\u0330",
    0x0C:"\u032C", 0x0D:"\u0325", 0x0E:"\u031A", 0x0F:" ",
    # Bilabial 0x1_
    0x10:"\u03B2", 0x11:"\u0278", 0x12:"b", 0x13:"p",
    0x14:"\u0253", 0x15:"\u0298", 0x17:"\u028D", 0x18:"m",
    0x19:"w", 0x1B:"\u0299", 0x1E:"\u02B7", 0x1F:"",
    # Labiodental 0x2_
    0x20:"v", 0x21:"f", 0x22:"b\u0361v", 0x23:"p\u0361f", 0x28:"\u0271", 0x29:"\u028B",
    0x2A:"\u0265", 0x2C:"\u2C71", 0x2E:"\u033C", 0x2F:".",
    # Dental 0x3_
    0x30:"\u00F0", 0x31:"\u03B8", 0x32:"d\u032A\u0361\u00F0", 0x33:"t\u032A\u0361\u03B8", 0x35:"\u01C0", 0x3E:"\u032A",
    0x3F:"\u0306",
    # Alveolar 0x4_
    0x40:"z", 0x41:"s", 0x42:"d", 0x43:"t",
    0x44:"\u0257", 0x45:"\u01C1", 0x46:"\u026E", 0x47:"\u026C",
    0x48:"n", 0x49:"\u0279", 0x4A:"l", 0x4B:"r",
    0x4C:"\u027E", 0x4D:"\u027A", 0x4E:"\u033A", 0x4F:"\u02D0",
    # Post-alveolar 0x5_  (rows 6-7: alveolo-palatal ʑ ɕ)
    0x50:"\u0292", 0x51:"\u0283", 0x52:"d\u0361\u0292", 0x53:"t\u0361\u0283", 0x55:"\u01C3", 0x56:"\u0291",
    0x57:"\u0255", 0x5E:"\u0303", 0x5F:"\u02E5",
    # Retroflex 0x6_
    0x60:"\u0290", 0x61:"\u0282", 0x62:"\u0256", 0x63:"\u0288",
    0x64:"\u1D91", 0x68:"\u0273", 0x69:"\u027B", 0x6A:"\u026D", 0x6C:"\u027D",
    0x6E:"\u02B2\u02B2", 0x6F:"\u02E6",
    # Palatal 0x7_
    0x70:"\u029D", 0x71:"\u00E7", 0x72:"\u025F", 0x73:"c",
    0x74:"\u0284", 0x75:"\u01C2", 0x77:"\u0267", 0x78:"\u0272",
    0x79:"j", 0x7A:"\u028E", 0x7E:"\u02B2", 0x7F:"\u02E7",
    # Velar 0x8_
    0x80:"\u0263", 0x81:"x", 0x82:"\u0261", 0x83:"k",
    0x84:"\u0260", 0x88:"\u014B", 0x89:"\u0270", 0x8A:"\u029F",
    0x8E:"\u0263\u02E4", 0x8F:"\u02E8",
    # Uvular 0x9_
    0x90:"\u0281", 0x91:"\u03C7", 0x92:"\u0262", 0x93:"q",
    0x94:"\u029B", 0x98:"\u0274", 0x9B:"\u0280", 0x9E:"\u02E4\u02E4",
    0x9F:"\u02E9",
    # Pharyngeal 0xA_
    0xA0:"\u0295", 0xA1:"\u0127", 0xA4:"i", 0xA5:"e",
    0xA6:"\u025B", 0xA7:"a", 0xA8:"\u026A", 0xA9:"0",
    0xAA:"A", 0xAB:"D\u266F", 0xAD:"Mk", 0xAE:"\u02E4",
    0xAF:"\u02E9\u02E5",
    # Epiglottal 0xB_
    0xB0:"\u02A2", 0xB1:"\u029C", 0xB3:"\u02A1", 0xB4:"y",
    0xB5:"\u00F8", 0xB6:"\u0153", 0xB7:"\u0276", 0xB8:"\u028F",
    0xB9:"1", 0xBA:"A\u266F", 0xBB:"E", 0xBD:"Au",
    0xBE:"\u02BC", 0xBF:"\u02E5\u02E9",
    # Glottal 0xC_
    0xC0:"\u0266", 0xC1:"h", 0xC3:"\u0294", 0xC4:"\u0268",
    0xC5:"\u0258", 0xC6:"\u025C", 0xC7:"\u00E4", 0xC8:"\u00E6",
    0xC9:"2", 0xCA:"B", 0xCB:"F", 0xCD:"Vc",
    0xCE:"\u02C0", 0xCF:"\u02E6\u02E5",
    # Column 0xD_  (0xD0-0xD3: modifiers II, (b & 0xFC) == 0xD0)
    0xD0:"\u02B1", 0xD1:"\u02E0", 0xD2:"\u0348", 0xD3:"\u0349",
    0xD4:"\u0289", 0xD5:"\u0275", 0xD6:"\u025E", 0xD7:"\u0252\u0308",
    0xD8:"\u0250", 0xD9:"3", 0xDA:"C", 0xDB:"F\u266F",
    0xDD:"Ef", 0xDE:"\u02B0", 0xDF:"\u02E9\u02E8",
    # Column 0xE_  (0xE0-0xE2: syllabicity and half-length, in the stress table)
    0xE0:"\u0329", 0xE1:"\u032F", 0xE2:"\u02D1", 0xE4:"\u026F",
    0xE5:"\u0264", 0xE6:"\u028C", 0xE7:"\u0251", 0xE8:"\u028A",
    0xE9:"4", 0xEA:"C\u266F", 0xEB:"G", 0xEE:"\u02B0\u02B0",
    0xEF:"\u02E7\u02E6\u02E7",
    # Column 0xF_
    0xF0:"\u2197", 0xF1:"\u2016", 0xF2:"|", 0xF3:"\u2198", 0xF4:"u",
    0xF5:"o", 0xF6:"\u0254", 0xF7:"\u0252", 0xF8:"\u0259",
    0xF9:"5", 0xFA:"D", 0xFB:"G\u266F", 0xFE:"\u033B",
    0xFF:"\uA71C",
}

# Input canonicalisation (spec §10.1): non-IPA or withdrawn symbols -> official IPA.
# Applied before lookup, so the table itself only ever holds official IPA.
TIE = "\u0361"
_CANONICAL: Dict[str, str] = {
    "\u035C": TIE,               # tie below = tie above
    "\u0236": "c\u031F",        # ȶ  -> c̟  alveolo-palatal stop
    "\u0221": "\u025F\u031F",   # ȡ  -> ɟ̟
    "\u0235": "\u0272\u031F",   # ȵ  -> ɲ̟  alveolo-palatal nasal
    "\u0234": "\u028E\u031F",   # ȴ  -> ʎ̟  alveolo-palatal lateral
    "\u02A8": "t" + TIE + "\u0255", "\u02A5": "d" + TIE + "\u0291",   # ʨ ʥ -> t͡ɕ d͡ʑ
    "\u02A6": "t" + TIE + "s",      "\u02A3": "d" + TIE + "z",        # ʦ ʣ -> t͡s d͡z
    "\u02A7": "t" + TIE + "\u0283", "\u02A4": "d" + TIE + "\u0292",   # ʧ ʤ -> t͡ʃ d͡ʒ
    "\u030A": "\u0325",          # ring above = ring below (descender letters)
    "\u0286": "\u0283\u02B2",   # ʆ -> ʃʲ  (withdrawn curl letter)
    "\u0293": "\u0292\u02B2",   # ʓ -> ʒʲ  (withdrawn curl letter)
    "\u026B": "l\u02E0",         # ɫ -> lˠ  velarised l
    "\u025A": "\u0259\u02DE",   # ɚ -> ə˞
    "\u025D": "\u025C\u02DE",   # ɝ -> ɜ˞
    "\u2193": "\uA71C",          # ↓ -> ꜜ  downstep (both spellings in use)
    "\u1DA3": "\u02B7\u02B2",   # ᶣ -> ʷʲ labio-palatalised
    "R": "r",                    # unspecified rhotic (PHOIBLE archiphoneme)
}
# tʃ and dʒ are one sound whether tied or not; t̠ʃ d̠ʒ spell the same sound
_AFFRICATE_SPELLINGS: Dict[str, str] = {
    "t\u0320\u0283": "t" + TIE + "\u0283", "d\u0320\u0292": "d" + TIE + "\u0292",
    "t\u0283": "t" + TIE + "\u0283",       "d\u0292": "d" + TIE + "\u0292",
}
_WS = re.compile(r"\s+")

def canonicalize(ipa: str) -> str:
    """Spec §10.1: NFD-normalise (base + diacritics), map non-IPA/withdrawn
    symbols to official IPA, give tʃ dʒ their tie, collapse whitespace.
    Table keys use the same form."""
    ipa = unicodedata.normalize("NFD", ipa)
    for k, v in _CANONICAL.items():
        ipa = ipa.replace(k, v)
    ipa = unicodedata.normalize("NFD", ipa)
    for k, v in _AFFRICATE_SPELLINGS.items():
        ipa = ipa.replace(k, v)
    ipa = ipa.replace(TIE + TIE, TIE)
    return _WS.sub(" ", ipa).strip()


_IPA_TO_NEFS: Dict[str, int] = {
    unicodedata.normalize("NFD", ipa): b for b, ipa in _NEFS_TO_IPA.items() if ipa
}
# eSpeak-specific aliases — normalise variant Unicode to spec bytes
_IPA_TO_NEFS['g'] = 0x82   # ASCII g (U+0067) accepted on input; the table itself stores IPA ɡ (U+0261)
_IPA_TO_NEFS['ɧ'] = 0x77   # U+0267, second voiceless fricative of the palatal column
IPA_TO_NEFS = _IPA_TO_NEFS
_MAXLEN = max(len(k) for k in _IPA_TO_NEFS)

# Affricates with a byte of their own (spec §8.2). Every other affricate is
# a stop byte + a fricative byte (a "profile pair", read as one segment only
# where a language profile says so).
AFFRICATE_BYTES: Dict[int, Tuple[int, int]] = {   # byte -> (stop, fricative)
    0x22: (0x12, 0x20), 0x23: (0x13, 0x21),   # b͡v p͡f
    0x32: (0x42, 0x30), 0x33: (0x43, 0x31),   # d̪͡ð t̪͡θ (dental stop = alveolar + ̪)
    0x52: (0x42, 0x50), 0x53: (0x43, 0x51),   # d͡ʒ t͡ʃ
}
_AFFRICATES: Dict[str, List[int]] = {
    unicodedata.normalize("NFD", _NEFS_TO_IPA[b]): [b] for b in AFFRICATE_BYTES
}


class NEFSTieLost(UserWarning):
    """A tied pair with no byte of its own was encoded as two segments."""


def classify_byte(b: int) -> str:
    if b == 0x0F: return "silence"
    low, high = b & 0x0F, b >> 4
    if low == 0x0F: return "tone"
    if low == 0x0E or high == 0x0: return "diacritic"
    if high >= 0xE and low <= 0x3: return "stress"
    if high == 0xD and low <= 0x3: return "diacritic"
    if high >= 0xA and 0xC <= low <= 0xD: return "effects"
    if high >= 0xA and 0x9 <= low <= 0xB: return "pitch"
    if high >= 0xA and 0x4 <= low <= 0x8: return "vowel"
    return "consonant"


def is_voiced(b: int) -> bool:
    region = classify_byte(b)
    if region == "vowel": return True
    if region != "consonant": return False
    low = b & 0x0F
    if low <= 0x7: return low % 2 == 0  # obstruent rows: bit 0 is voicing (implosives voiced, clicks voiceless)
    return True                         # sonorant rows 0x8-0xD


_ROW_CLASS = ("fricative", "fricative", "stop", "stop", "implosive", "click",
              "fricative", "fricative", "nasal", "approximant", "lateral",
              "trill", "tap", "lateral flap", "consonant", "consonant")

def phoneme_class(b: int) -> str:
    region = classify_byte(b)
    if region == "vowel": return "vowel"
    if region != "consonant": return region
    if b in AFFRICATE_BYTES: return "affricate"
    if b in (0x46, 0x47): return "lateral fricative"
    return _ROW_CLASS[b & 0x0F]


def place(b: int) -> int: return (b >> 4) & 0x0F
def manner(b: int) -> int: return b & 0x0F


PLACES = ("", "bilabial", "labiodental", "dental", "alveolar", "postalveolar",
          "retroflex", "palatal", "velar", "uvular", "pharyngeal", "epiglottal", "glottal")
# Spec §4 exception table: bytes whose nibbles give the wrong place
_PLACE_EXCEPTIONS = {0x17: "labial-velar", 0x77: "palatal-velar", 0x56: "alveolo-palatal",
                     0x57: "alveolo-palatal", 0x2A: "labial-palatal"}
# Spec §5 row 8: non-cardinal vowels are not read from the bits
_ROW8_VOWELS = {0xA8: ("near-close", "front", False), 0xB8: ("near-close", "front", True),
                0xC8: ("near-open", "front", False),  0xD8: ("near-open", "central", False),
                0xE8: ("near-close", "back", True),   0xF8: ("mid", "central", False)}
_HEIGHTS = {4: "close", 5: "close-mid", 6: "open-mid", 7: "open"}


def features(b: int) -> dict:
    """Feature values of one byte, with the spec's exception tables applied
    (§4 consonants, §5 vowels). Conforming code reads features through this,
    never from the nibbles alone."""
    region = classify_byte(b)
    f = {"byte": b, "region": region, "class": phoneme_class(b), "voiced": is_voiced(b)}
    if region == "consonant":
        f.update(place=_PLACE_EXCEPTIONS.get(b, PLACES[place(b)] if place(b) < len(PLACES) else "?"),
                 sonorant=bool(b & 0x08), affricate=b in AFFRICATE_BYTES,
                 lateral=(b & 0x0F) in (0xA, 0xD) or b in (0x46, 0x47))
        if b in AFFRICATE_BYTES:
            f["stop"], f["fricative"] = AFFRICATE_BYTES[b]
    elif region == "vowel":
        if b in _ROW8_VOWELS:
            h, back, rd = _ROW8_VOWELS[b]
        else:
            hp = (b >> 4) - 0xA
            h, back, rd = _HEIGHTS[b & 0x0F], ("front", "central", "back")[hp >> 1], bool(hp & 1)
        f.update(height=h, backness=back, rounded=rd)
    return f


class NEFSConverter:
    def encode_report(self, ipa: str) -> Tuple[bytes, List[Tuple[int, str, str]]]:
        """IPA -> NEFS bytes plus every problem found, as (position, symbol,
        kind) with kind 'unmapped' or 'tie lost'. Positions index the
        canonicalised string. Nothing is skipped silently (spec §10.2)."""
        ipa = canonicalize(ipa)
        out: List[int] = []
        issues: List[Tuple[int, str, str]] = []
        i = 0
        while i < len(ipa):
            for length in range(min(_MAXLEN, len(ipa) - i), 0, -1):
                sub = ipa[i:i + length]
                if sub in _IPA_TO_NEFS:
                    b = _IPA_TO_NEFS[sub]
                    if not (b == 0x0F and out and out[-1] == 0x0F):
                        out.append(b)
                    i += length
                    break
            else:
                ch = ipa[i]
                if ch == TIE:
                    issues.append((i, ch, "tie lost"))
                else:
                    issues.append((i, ch, "unmapped"))
                i += 1
        return bytes(out), issues

    def ipa_to_nefs(self, ipa: str) -> bytes:
        out, issues = self.encode_report(ipa)
        for pos, ch, kind in issues:
            if kind == "unmapped":
                warnings.warn(f"NEFSConverter: unmapped IPA '{ch}' (U+{ord(ch):04X}) at position {pos} skipped")
            else:
                warnings.warn(f"NEFSConverter: tie at position {pos} has no affricate byte; "
                              f"encoded as two segments", NEFSTieLost)
        return out

    def nefs_to_ipa(self, nefs: bytes) -> str:
        result: List[str] = []
        for b in nefs:
            ipa = _NEFS_TO_IPA.get(b)
            if ipa is not None: result.append(ipa)
            else: warnings.warn(f"NEFSConverter: unmapped byte 0x{b:02X} skipped")
        return "".join(result).strip()

    def is_lossless(self, ipa: str) -> bool:
        try:
            out, issues = self.encode_report(ipa)
            return not issues and canonicalize(self.nefs_to_ipa(out)) == canonicalize(ipa)
        except Exception:
            return False

    def stats(self) -> dict:
        return {
            "nefs_to_ipa": len(_NEFS_TO_IPA),
            "ipa_to_nefs": len(_IPA_TO_NEFS),
            "affricates": len(AFFRICATE_BYTES),
            "coverage_pct": round(len(_NEFS_TO_IPA)/256*100, 1),
        }


__all__ = [
    "NEFSConverter", "NEFSTieLost", "canonicalize", "classify_byte", "is_voiced",
    "phoneme_class", "features", "place", "manner", "AFFRICATE_BYTES",
    "_NEFS_TO_IPA", "_IPA_TO_NEFS", "IPA_TO_NEFS", "_AFFRICATES",
]
