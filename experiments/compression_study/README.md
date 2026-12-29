# Does NEFS make phoneme data easier to compress?

A test of NEFS 1.0.1 as a storage format for phoneme sequences, against UTF-8 IPA (the Unicode status quo) and against random one-byte codes. Three compressors of different strength were used: a simple context-mixing model, lpaq1, and paq8px.

Run Dec 29, 2026 with `nefs_converter_v4.py` from this repository (NEFS 1.0.1, commit 9991e93).

## Question

A compressor is a learner: the fewer bits it needs, the better it predicts the next phoneme. If NEFS's layout really carries phonological information, that information should make phoneme data easier to learn. The layout puts place (or backness and rounding) in the high nibble and manner (or height) in the low nibble.

Three encodings of the same phoneme sequence isolate where any advantage comes from:

- **NEFS 1.0.1**: one byte per phoneme, with meaningful bits.
- **Random one-byte codes**: each NEFS byte value mapped to a random distinct byte. These have exactly NEFS's length and information, but bits that mean nothing. Comparing NEFS with these measures the value of the featural **layout**.
- **UTF-8 IPA**: the same sequence written as IPA text, using 1.5 bytes per phoneme on average. Comparing NEFS with this measures NEFS as a **replacement for Unicode**.

## Data

10,000,000 NEFS bytes (about 1.6 million words) of English, built by `build_corpus.py`:

- **Text:** enwik8 article bodies with the wiki markup stripped.
- **Pronunciation:** the CMU Pronouncing Dictionary, first pronunciation of each word. Out-of-vocabulary words are skipped.
- **Stress:** ˈ and ˌ are placed at the start of the stressed syllable, using maximal English onsets.
- **Encoding:** IPA → NEFS with the repository converter. The word boundary is 0x0F (whitespace).
- **Checks:** every word passes `validate()` and round-trips through IPA.

The corpus uses 42 distinct NEFS bytes, including the affricate bytes 0x52 d͡ʒ and 0x53 t͡ʃ.

Bits per phoneme counts compressed bits divided by NEFS bytes. Stress marks, ˞ and word boundaries count as phonemes here, the same for every encoding. Every model defines a "word" as everything since the encoding's own boundary byte, so no encoding gets a head start from ASCII letter detection.

## Results

Bits per phoneme; lower is better. "Random" is the mean ± s.d. over 10 seeded random codes at 300K and below, and 3 above (5 and 3 for paq8px). The percentages are NEFS's saving.

### Simple context-mixing model (`cm_sep.c`)

| Phonemes | NEFS | Random | UTF-8 IPA | vs random | vs IPA |
|---|---|---|---|---|---|
| 1K | 3.812 | 3.992 ± 0.018 | 4.105 | **4.5%** | **7.1%** |
| 3K | 3.152 | 3.257 ± 0.016 | 3.326 | 3.2% | 5.2% |
| 10K | 2.525 | 2.575 ± 0.013 | 2.628 | 2.0% | 3.9% |
| 30K | 2.180 | 2.206 ± 0.009 | 2.252 | 1.2% | 3.2% |
| 100K | 2.012 | 2.020 ± 0.006 | 2.064 | 0.4% | 2.5% |
| 300K | 1.882 | 1.884 ± 0.005 | 1.927 | 0.1% | 2.3% |
| 1M | 1.750 | 1.751 ± 0.005 | 1.793 | 0.0% | 2.4% |
| 10M | 1.617 | 1.614 ± 0.004 | 1.666 | −0.2% | 2.9% |

### lpaq1 (`lpaq_sep.cpp`)

| Phonemes | NEFS | Random | UTF-8 IPA | vs random | vs IPA |
|---|---|---|---|---|---|
| 1K | 4.456 | 4.781 ± 0.058 | 4.824 | **6.8%** | **7.6%** |
| 3K | 3.467 | 3.669 ± 0.026 | 3.584 | 5.5% | 3.3% |
| 10K | 2.596 | 2.689 ± 0.007 | 2.659 | 3.5% | 2.4% |
| 30K | 2.147 | 2.188 ± 0.003 | 2.181 | 1.9% | 1.6% |
| 100K | 1.913 | 1.930 ± 0.002 | 1.939 | 0.9% | 1.4% |
| 300K | 1.759 | 1.764 ± 0.002 | 1.785 | 0.3% | 1.5% |
| 1M | 1.619 | 1.618 ± 0.000 | 1.654 | −0.1% | 2.1% |
| 10M | 1.486 | 1.480 ± 0.001 | 1.542 | −0.4% | 3.6% |

### paq8px v218 `-8L` (`run_paq8px.py`)

paq8px recognises UTF-8 IPA as text and switches on its English text models; NEFS gets its generic binary mode. "IPA (binary)" forces IPA into that same binary mode, as a control.

| Phonemes | NEFS | Random | UTF-8 IPA | IPA (binary) | vs random | vs IPA | vs IPA (binary) |
|---|---|---|---|---|---|---|---|
| 1K | 3.776 | 3.885 ± 0.022 | 3.984 | 4.008 | **2.8%** | **5.2%** | **5.8%** |
| 3K | 3.037 | 3.106 ± 0.015 | 3.128 | 3.144 | 2.2% | 2.9% | 3.4% |
| 10K | 2.374 | 2.413 ± 0.010 | 2.401 | 2.417 | 1.6% | 1.1% | 1.8% |
| 30K | 2.012 | 2.035 ± 0.008 | 2.009 | 2.022 | 1.1% | −0.1% | 0.5% |
| 100K | 1.813 | 1.826 ± 0.007 | 1.798 | 1.810 | 0.7% | −0.8% | −0.1% |
| 300K | 1.677 | 1.683 ± 0.008 | 1.658 | 1.669 | 0.3% | −1.1% | −0.5% |

## Findings

1. **The featural layout helps learning on small data, with every compressor.** At 1,000 phonemes, NEFS beat every random code with all three models (4.5%, 6.8% and 2.8%). The advantage shrinks as data grows. It is gone by about 300K phonemes for the simple model and by about 1M for lpaq1, and it was still 0.3% at 300K for paq8px. Its bits are worth most while a learner knows little, and a learner with enough data discovers the same structure itself.
2. **Against UTF-8 IPA, NEFS wins whenever the compressor is weak or the data is small.** With the simple model and with lpaq1, NEFS used 1.4–7.6% fewer bits at every size. The one-byte-per-phoneme saving persists even after the layout advantage is gone.
3. **With a strong compressor, IPA overtakes NEFS on larger data.** In paq8px's default (text) mode, IPA wins from about 30K phonemes on, by 1.1% at 300K. With both encodings in the same binary mode, NEFS stays ahead to about 30K and is 0.5% behind at 300K. Part of IPA's advantage is paq8px's English-tuned text model, but not all of it. One untested hypothesis: UTF-8's shared lead bytes act as a coarse class marker, and two bytes per symbol give the model more prediction steps.

**In short:** NEFS's layout makes small phoneme datasets easier to learn, against random codes and against Unicode, with every model tested. That covers the regime of a clinical transcription, a few hundred to a few thousand phonemes, or a small model. On large data, a strong learner no longer needs the layout, and plain UTF-8 IPA does slightly better.

The same experiment run with the November v4 table (affricates as two bytes, stress before the vowel) gave the same pattern. Under 1.0.1, NEFS's lead over IPA with paq8px now lasts to about 30K phonemes instead of about 10K.

## Limits

- **Dictionary pronunciations, not speech.** There is no coarticulation, no reduction and no phrase-level prosody.
- **One language and one corpus.** Wikipedia vocabulary is heavy in names and technical words; out-of-vocabulary words are skipped.
- **Syllable separators (0x1F) are not used,** because the CMU dictionary has no syllabification. Stress marks open the stressed syllables only.
- **Three compressors, none of them the strongest.** cmix and nncp are stronger than paq8px. Based on finding 3, they would probably favour IPA further on large data; that remains untested.

## Reproduce

Needs g++, gcc, Python 3 with `cmudict`, enwik8, and, for the last step, a paq8px v218 build (github.com/hxim/paq8px). The small-model runs take a few minutes; paq8px takes about 40 minutes on 2 cores.

```bash
cd experiments/compression_study
python3 -m pip install cmudict
gcc -O2 -o cm_sep cm_sep.c -lm
g++ -O2 -w -o lpaq_sep lpaq_sep.cpp
python3 build_corpus.py /path/to/enwik8 corpus 10000000
python3 run_small_models.py corpus
python3 run_paq8px.py /path/to/paq8px corpus
```

Files:
- `ascii.tree`: the standard 8-bit decomposition used by both small models.
- `cm_sep.c` and `lpaq_sep.cpp`: the simple model and lpaq1 (lpaq1 © Matt Mahoney, GPL). Their only change is that the word context uses the encoding's boundary byte.
- `results_*.json` and `*_output.txt`: the raw results behind the tables above.

The corpus itself (about 25 MB) is not committed; `build_corpus.py` regenerates it exactly.
