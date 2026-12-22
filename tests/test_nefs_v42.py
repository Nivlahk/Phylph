"""NEFS 1.0 checks for the reference converter and the synthesis stack.

Run from the Phylph folder:   python tests/test_nefs_v42.py
Exits 1 if any check fails. Needs numpy; the predictor checks also need torch
and are skipped without it.
"""
import importlib.util
import pathlib
import sys
import warnings

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
warnings.simplefilter("ignore")

import nefs_converter_v4 as N  # noqa: E402

c = N.NEFSConverter()
passed = failed = 0


def check(name, cond, detail=""):
    global passed, failed
    if cond:
        passed += 1
    else:
        failed += 1
        print(f"FAIL  {name}" + (f"  — {detail}" if detail else ""))


def enc(ipa):
    return c.ipa_to_nefs(ipa).hex()


# ---- §8.2 affricate bytes -------------------------------------------------------------
for ipa, want in [("tʃ", "53"), ("t͡ʃ", "53"), ("ʧ", "53"), ("t̠ʃ", "53"), ("dʒ", "52"), ("d͡ʒ", "52"),
                  ("ʤ", "52"), ("d̠ʒ", "52"), ("p͡f", "23"), ("b͡v", "22"), ("t̪͡θ", "33"), ("d̪͡ð", "32"),
                  ("pf", "1321"), ("bv", "1220"), ("t̪θ", "433e31"), ("ts", "4341"), ("t͡ʃʰ", "53de"),
                  ("nʌt.ʃɛl", "48e6431f51a64a")]:
    check(f"/{ipa}/ encodes as {want}", enc(ipa) == want, enc(ipa))
for ipa in ["tʃ", "t͡ʃ", "dʒ", "p͡f", "b͡v", "t̪͡θ", "d̪͡ð", "pf", "t̪θ", "t͡ʃʰ", "ˈtʃɝtʃ"]:
    check(f"/{ipa}/ is lossless", c.is_lossless(ipa))
for b in N.AFFRICATE_BYTES:
    f = N.features(b)
    check(f"0x{b:02X} reads as an affricate", f["class"] == "affricate" and f["affricate"], str(f))
check("t͡ʃ is voiceless postalveolar", N.features(0x53)["place"] == "postalveolar" and not N.features(0x53)["voiced"])
check("d͡ʒ is voiced", N.features(0x52)["voiced"])

# ---- §10.2 reporting ------------------------------------------------------------------
out, issues = c.encode_report("t͡s")
check("t͡s encodes as t + s and reports the lost tie", out.hex() == "4341" and issues == [(1, "\u0361", "tie lost")], str(issues))
out, issues = c.encode_report("k͡p")
check("k͡p reports the lost tie", [k for _, _, k in issues] == ["tie lost"], str(issues))
check("t͡s is not lossless", not c.is_lossless("t͡s"))
out, issues = c.encode_report("a‿b")
check("an unmapped symbol is reported with its position", issues == [(1, "‿", "unmapped")], str(issues))

# ---- option C prosody bytes -------------------------------------------------------------
check("0xF0 is ↗ global rise", N._NEFS_TO_IPA[0xF0] == "↗")
check("0xF3 is ↘ global fall", N._NEFS_TO_IPA[0xF3] == "↘")
check("0xFF is ꜜ downstep", N._NEFS_TO_IPA[0xFF] == "ꜜ")
check("↓ is accepted as downstep", enc("↓˦") == "ff6f", enc("↓˦"))
check("↗ ↘ ‖ | are all in the stress table", all(N.classify_byte(b) == "stress" for b in (0xF0, 0xF1, 0xF2, 0xF3)))
check("downstep is in the tone row", N.classify_byte(0xFF) == "tone")

# ---- aliases and boundaries --------------------------------------------------------------
for ipa, want in [("ɚ", "f808"), ("ɝ", "c608"), ("ɫ", "4a8e"), ("ᶑ", "64"), ("kᶣ", "831e7e"), ("R", "4b"),
                  ("a  b", "a70f12"), (" a ", "a7")]:
    check(f"/{ipa}/ encodes as {want}", enc(ipa) == want, enc(ipa))
check("ʔ is 0xC3", enc("ʔ") == "c3", enc("ʔ"))
check("ʔ reads as a voiceless glottal stop from the bits alone",
      N.features(0xC3)["class"] == "stop" and not N.features(0xC3)["voiced"] and N.features(0xC3)["place"] == "glottal")
check("0xC2 is free", 0xC2 not in N._NEFS_TO_IPA)
check("194 bytes are assigned", len(N._NEFS_TO_IPA) == 194, str(len(N._NEFS_TO_IPA)))

# ---- §9.1 canonical form ---------------------------------------------------------------
check("[ãː] and [aː̃] encode the same", enc("ãː") == enc("aː̃") == "a75e4f", enc("aː̃"))
check("[kʰʷ] and [kʷʰ] encode the same", enc("kʰʷ") == enc("kʷʰ") == "831ede")
check("canonical IPA orders diacritics by byte", c.canonical_ipa("kʰʷ") == "kʷʰ", c.canonical_ipa("kʰʷ"))
check("[kʰʷ] is still lossless", c.is_lossless("kʰʷ"))
for seq, want in [("a74f5e", "a75e4f"), ("0f43510f0f1fa70f", "530fa7"), ("a9b900a7", "00a9b9a7"), ("a71f0fa7", "a70fa7")]:
    got = N.canonical_bytes(bytes.fromhex(seq)).hex()
    check(f"canonical_bytes({seq}) = {want}", got == want, got)
check("t.ʃ stays a cluster", enc("nʌt.ʃɛl") == "48e6431f51a64a")

# ---- §9.3 validity ------------------------------------------------------------------
codes = lambda hx: [c for _, c, _ in N.validate(bytes.fromhex(hx))]
for hx, want, what in [("c2", ["E_FREE"], "a free byte"), ("de43", ["E_ORPHAN"], "a modifier before any sound"),
                       ("43dede", ["E_DUP"], "a modifier twice"), ("a75fde", ["E_TONE", "E_SPLIT"], "a tone between a sound and its modifier"),
                       ("a7a9", ["E_PITCH"], "a register digit alone"), ("aaa7", ["E_PITCH"], "a note alone"),
                       ("a7ad", ["E_EFFECT"], "an effect with no pitch pair"), ("0043", ["E_STRESS"], "stress with no vowel"),
                       ("0002a7", ["E_STRESS"], "two stress marks"), ("a75f", ["E_TONE"], "a tone with no syllable after it"),
                       ("a7ff", ["E_TONE"], "downstep with nothing after"), ("a7f0f2a7", ["E_TONE"], "rise with no syllable in its group")]:
    check(f"{what} is {want[0]}", codes(hx) == want, str(codes(hx)))
for hx, what in [("a7a9b9ad", "pitch pair + effect"), ("f0a7f2", "rise over a syllable"), ("004 8e0".replace(" ", ""), "stressed syllabic n"),
                 ("ff6fa7", "downstep, tone, syllable")]:
    check(f"{what} is valid", codes(hx) == [], str(codes(hx)))
check("every encoded test word is valid", all(not N.validate(c.ipa_to_nefs(w)) for w in ["ˈtʃɝtʃ", "kʷʰ", "ãː", "ˈwɑtɚ", "nʌt.ʃɛl"]))

# ---- NEFS 1.0: syllable information comes before the syllable --------------------
for ipa, want, back in [("ma˥", "5f18a7", "ma˥"), ("ni˨˩˦xaʊ˨˩˦", "8f9f6f48a48f9f6f81a7e8", "ni˨˩˦xaʊ˨˩˦"),
                        ("ˈma˥ma˩", "005f18a79f18a7", "ˈma˥ma˩"), ("ꜜma˥", "ff5f18a7", "ꜜma˥"),
                        ("ʃaŋˈxaɪ˥˩", "51a78800bf81a7a8", "ʃaŋˈxaɪ˥˩"), ("pi.a˥no", "13a45fa748f5", "pi.a˥no"),
                        ("pan.ku˧", "13a7487f83f4", "panku˧"), ("ma˥.ma˩", "5f18a79f18a7", "ma˥ma˩"),
                        ("tʰa˥ tʰa˩", "5f43dea70f9f43dea7", "tʰa˥ tʰa˩"), ("ŋ̍˧", "7f88e0", "ŋ̩˧")]:
    got = enc(ipa)
    check(f"/{ipa}/ puts its tone first: {want}", got == want, got)
    check(f"/{ipa}/ decodes as /{back}/", c.nefs_to_ipa(bytes.fromhex(got)) == back, c.nefs_to_ipa(bytes.fromhex(got)))
    check(f"/{ipa}/ is lossless and valid", c.is_lossless(ipa) and not N.validate(bytes.fromhex(got)))
check("a tone byte at a place the one-consonant rule would not choose keeps a dot",
      c.nefs_to_ipa(bytes.fromhex("13a77f4883f4")) == "pa.n˧ku" or c.nefs_to_ipa(bytes.fromhex("13a77f4883f4")).startswith("pa."),
      c.nefs_to_ipa(bytes.fromhex("13a77f4883f4")))
check("0x2F is free", 0x2F not in N._NEFS_TO_IPA)
check("'.' is the separator 0x1F", enc("a.a") == "a71fa7")
for b, sym in [(0x8E, "ˠ"), (0x6E, "̹"), (0x9E, "̜"), (0xEE, "̽"), (0xE3, "ꜛ")]:
    check(f"0x{b:02X} is {sym}", N._NEFS_TO_IPA[b] == sym, N._NEFS_TO_IPA.get(b))
check("0xD1 is free", 0xD1 not in N._NEFS_TO_IPA)
check("ɔ̹ ə̜ e̽ encode", enc("ɔ̹") == "f66e" and enc("ə̜") == "f89e" and enc("e̽") == "a5ee", enc("ɔ̹") + enc("ə̜") + enc("e̽"))
check("↑ is accepted as upstep", enc("↑ma") == "e318a7", enc("↑ma"))

# ---- synthesis stack reads affricates as one segment ---------------------------------
try:
    import nefs_klatt as K
    from nefs_synth_interface import PhonemeParams
    pre = K.KlattVoicePreset.default()
    fr = K.phoneme_to_frames(PhonemeParams(nefs_byte=0x53, ipa="t͡ʃ", f0_hz=120.0, duration_s=0.14, energy=0.8), pre, 22050)
    n = len(fr)
    closure = [f for f in fr[: int(n * 0.45)]]
    fric = [f for f in fr[int(n * 0.45): int(n * 0.8)]]
    check("Klatt t͡ʃ: silent closure", all(f.av_db == 0 and f.af_db == 0 for f in closure))
    check("Klatt t͡ʃ: then ʃ frication", all(f.af_db > 0 and f.ff_hz == 2800.0 for f in fric), str([(f.af_db, f.ff_hz) for f in fric[:3]]))
    fr = K.phoneme_to_frames(PhonemeParams(nefs_byte=0x57, ipa="ɕ", f0_hz=120.0, duration_s=0.1, energy=0.8), pre, 22050)
    check("Klatt reads 0x57 as a fricative (v4), not a stop (v3)", all(f.af_db > 0 for f in fr))
except ImportError as e:
    print(f"skipped Klatt checks: {e}")

try:
    import nefs_espeak_bootstrap as B
    t = B.mbrola_to_targets(B.parse_mbrola_output("tS 120\n@ 60 0 100\ndZ 90 0 105\n_ 20"))
    check("bootstrap: tS dZ are one byte each", list(t.nefs_bytes) == [0x53, 0xF8, 0x52], str(list(t.nefs_bytes)))
    check("bootstrap: affricates keep their whole duration",
          [round(float(d) * 1000) for d in t.duration_s] == [120, 60, 90], str(t.duration_s))
except ImportError as e:
    print(f"skipped bootstrap checks: {e}")

try:
    import torch
    import nefs_param_predictor as P
    x = P.extract_nefs_features(torch.tensor([[0x53, 0x41, 0xA4, 0x48]]))[0]
    check("predictor: affricate channel set for 0x53 only", x[:, 3].tolist() == [1.0, 0.0, 0.0, 0.0])
    check("predictor: voicing channel", x[:, 2].tolist() == [0.0, 0.0, 1.0, 1.0])
    check("predictor: vowel and nasal channels", x[:, 4].tolist() == [0, 0, 1, 0] and x[:, 5].tolist() == [0, 0, 0, 1])
except ImportError as e:
    print(f"skipped predictor checks: {e}")

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
