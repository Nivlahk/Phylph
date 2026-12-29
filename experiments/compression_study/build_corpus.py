#!/usr/bin/env python3
"""Build a phonemic English corpus and encode the same phoneme sequence three ways.

Text:      article bodies of enwik8 (Wikipedia, markup stripped)
Phonemes:  CMU Pronouncing Dictionary (first pronunciation; out-of-vocabulary
           words skipped), ARPAbet -> IPA, stress mark at the start of the
           stressed syllable (maximal English onset)
NEFS:      nefs_converter_v4.py from this repository (NEFS 1.0.1), one word per
           IPA token, words joined by whitespace (encoded as 0x0F)

The token sequence is the NEFS byte sequence. Encodings of that same sequence:
  nefs.bin     NEFS 1.0.1 bytes
  ipa.bin      each token written as its IPA text in UTF-8 (0x0F as a space)
  (random one-byte codes are made by the run scripts from nefs.bin)

usage: python3 build_corpus.py enwik8 OUTDIR MAX_TOKENS
"""
import sys, re, random, json, warnings, importlib.util, pathlib
import cmudict

ROOT = pathlib.Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("nefs", ROOT / "nefs_converter_v4.py")
nefs = importlib.util.module_from_spec(spec); spec.loader.exec_module(nefs)
conv = nefs.NEFSConverter()
WORD_SEP = 0x0F

ARPA = {"AA": "ɑ", "AE": "æ", "AH": "ʌ", "AO": "ɔ", "AW": "aʊ", "AY": "aɪ", "EH": "ɛ", "ER": "ɝ", "EY": "eɪ",
        "IH": "ɪ", "IY": "i", "OW": "oʊ", "OY": "ɔɪ", "UH": "ʊ", "UW": "u", "B": "b", "CH": "tʃ", "D": "d",
        "DH": "ð", "F": "f", "G": "ɡ", "HH": "h", "JH": "dʒ", "K": "k", "L": "l", "M": "m", "N": "n", "NG": "ŋ",
        "P": "p", "R": "ɹ", "S": "s", "SH": "ʃ", "T": "t", "TH": "θ", "V": "v", "W": "w", "Y": "j", "Z": "z", "ZH": "ʒ"}
VOWELS = {"AA", "AE", "AH", "AO", "AW", "AY", "EH", "ER", "EY", "IH", "IY", "OW", "OY", "UH", "UW"}
# legal English onsets (ARPAbet), used to place the stress mark at the syllable start
ONSETS = {tuple(x.split()) for x in (
    "B|D|F|G|HH|JH|K|L|M|N|P|R|S|SH|T|TH|V|W|Y|Z|ZH|CH|DH|"
    "P L|P R|B L|B R|T R|D R|K L|K R|G L|G R|F L|F R|TH R|SH R|S P|S T|S K|S M|S N|S L|S W|S F|"
    "T W|D W|K W|G W|TH W|P Y|B Y|K Y|G Y|F Y|M Y|V Y|HH Y|S P L|S P R|S T R|S K R|S K W|S K Y|S P Y").split("|")}

def arpa_to_ipa(pron):
    ph = [(p[:-1], p[-1]) if p[-1].isdigit() else (p, None) for p in pron]
    marks = {}
    for i, (base, st) in enumerate(ph):
        if base in VOWELS and st in ("1", "2"):
            j = i                                   # extend onset leftwards while legal
            while j > 0 and ph[j - 1][0] not in VOWELS and tuple(b for b, _ in ph[j - 1:i]) in ONSETS:
                j -= 1
            marks[j] = "ˈ" if st == "1" else "ˌ"
    out = []
    for i, (base, st) in enumerate(ph):
        out.append(marks.get(i, ""))
        if base == "AH" and st == "0": out.append("ə")
        elif base == "ER" and st == "0": out.append("ɚ")
        else: out.append(ARPA[base])
    return "".join(out)

src, outdir, maxtok = sys.argv[1], pathlib.Path(sys.argv[2]), int(sys.argv[3])
outdir.mkdir(parents=True, exist_ok=True)
cmu = cmudict.dict()
cache, tokens, words, oov = {}, bytearray(), 0, 0
data = open(src, "rb").read().decode("utf-8", "ignore")
warnings.simplefilter("error")                      # any unmapped symbol stops the build
for body in re.finditer(r"<text[^>]*>(.*?)</text>", data, re.S):
    t = body.group(1)
    if t.startswith("#REDIRECT"): continue
    t = re.sub(r"\{\{.*?\}\}|&lt;.*?&gt;|&[a-z]+;|\[\[[^\]|]*\||https?://\S+", " ", t, flags=re.S)
    for line in t.split("\n"):
        if not line or line[0] in "|{!*#:=<": continue
        for w in re.findall(r"[a-z]+(?:'[a-z]+)?", line.lower()):
            if w not in cache:
                pr = cmu.get(w)
                cache[w] = conv.ipa_to_nefs(arpa_to_ipa(pr[0])) if pr else None
            nb = cache[w]
            if nb is None: oov += 1; continue
            tokens += nb; tokens.append(WORD_SEP); words += 1
        if len(tokens) >= maxtok: break
    if len(tokens) >= maxtok: break
warnings.simplefilter("default")
tokens = bytes(tokens[:maxtok])
alphabet = sorted(set(tokens))
print(f"{len(tokens)} tokens, {words} words, {oov} OOV skipped, {len(alphabet)} distinct NEFS bytes")

# checks: every word is valid NEFS 1.0 and round-trips through IPA
sample = [w for w in tokens[:200000].split(bytes([WORD_SEP]))[:-1]]
bad = [w for w in sample if nefs.validate(w)]
assert not bad, f"invalid NEFS: {bad[:3]}"
assert all(conv.ipa_to_nefs(conv.nefs_to_ipa(w)) == w for w in sample), "IPA round trip failed"

(outdir / "nefs.bin").write_bytes(tokens)
ipa_of = {b: (" " if b == WORD_SEP else nefs._NEFS_TO_IPA[b]) for b in alphabet}
(outdir / "ipa.bin").write_bytes("".join(ipa_of[b] for b in tokens).encode("utf-8"))
json.dump({"tokens": len(tokens), "word_sep": WORD_SEP, "alphabet": {hex(b): ipa_of[b] for b in alphabet}},
          open(outdir / "meta.json", "w"), ensure_ascii=False, indent=1)
print("sample:", conv.nefs_to_ipa(tokens[:150]))
