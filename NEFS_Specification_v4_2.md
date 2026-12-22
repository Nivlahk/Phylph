# NEFS Specification v4.2

Dec 21, 2026 · Niv

## 1 Overview

NEFS v4 is a phoneme data type: every base sound is one byte whose bits carry its features, and sounds combine into segments, syllables and utterances by rules defined here rather than by each application. v4 replaces Specification v3. Where this document and any code disagree, this document wins.

v4.2 revises v4.1. It changes two bytes that existing data may use: global fall moves from 0xFF to 0xF3 (0xFF becomes downstep), and ʔ moves from 0xC2 to 0xC3 (§6, §12).

NEFS has two layers:

1. **The byte layer** (§2–§7): what each of the 256 byte values means, and how to read place, manner, voicing, height, backness and rounding with masks instead of lookup tables.
2. **The structure layer** (§8–§10): how bytes group into segments (a sound plus its modifiers), syllables and utterances; the canonical byte order; what makes two sequences equal; and which sequences are invalid. v3 left most of this to applications. v4 makes it part of the type.

Language-specific rules, such as which English pronunciations count as the same sound, sit outside the type in language profiles (§11).

**Design goals**

- **One base sound, one byte.** Base phonemes are single bytes; modifiers are separate bytes that follow them.
- **Features in the bits.** The high nibble is place (for vowels, backness and rounding); the low nibble is manner (for vowels, height).
- **Defined structure.** Segment and syllable boundaries are fixed by the encoding, so every implementation groups the same bytes the same way.
- **Lossless IPA interchange.** IPA in, NEFS bytes, IPA out gives back the same canonical IPA. IPA stays the human-facing notation; NEFS is the machine-facing one.

**Conformance words.** *Must* and *must not* are requirements. *Should* is a strong recommendation. A conforming encoder produces only canonical sequences (§9). A conforming decoder accepts any valid sequence and reports invalid ones.

## 2 Byte layout

A byte is written as two hex digits: the high nibble (first digit) is the column, the low nibble (second digit) is the row. `0x43` is column 4 (alveolar), row 3 (voiceless stop): /t/.

    b = (column << 4) | row

Bit meanings in the consonant block (rows 0–D, columns 1–C):

- **Bit 3 is [sonorant].** Rows 0–7 are exactly the obstruents; rows 8–D are exactly the sonorants.
- **Bit 0 is voicing in rows 0–7:** 0 = voiced, 1 = voiceless. Implosives (row 4) are voiced and clicks (row 5) voiceless, so the rule holds for every obstruent row. Sonorants are voiced.
- **The high nibble is place.** Columns run front to back, from bilabial (1) to glottal (C).

**Regions.** The 256 values tile into the regions below. §3 gives the exact test.

| Region | Columns (high) | Rows (low) | Assigned in v4.2 |
|---|---|---|---|
| Consonants | 1–C | 0–D | 86 |
| Vowels | A–F | 4–8 | 30 |
| Pitch | A–F | 9–B | 18 |
| Effects | A–F | C–D | 4 |
| Stress table | E–F | 0–3 | 7 |
| Modifiers II | D | 0–3 | 4 |
| Diacritics (L-shape) | 0, plus row E | any / E | 30 |
| Tones and boundaries | any | F | 15 |
| Silence | 0 | F | 1 (`0x0F`) |

195 of 256 bytes are assigned; 61 are free (Appendix A). Encoders must not emit a free byte.

## 3 Byte classification

Any byte's class is decided by its two nibbles alone, with no context. Apply the tests in order; the first match wins.

    low  = B & 0x0F
    high = B >> 4
    if B == 0x0F                          -> silence
    if low == 0xF                         -> tone / boundary
    if low == 0xE or high == 0x0          -> diacritic
    if high >= 0xE and low <= 0x3         -> stress table
    if high == 0xD and low <= 0x3         -> diacritic (modifiers II)
    if high >= 0xA and 0xC <= low <= 0xD  -> effects
    if high >= 0xA and 0x9 <= low <= 0xB  -> pitch
    if high >= 0xA and 0x4 <= low <= 0x8  -> vowel
    otherwise                             -> consonant

v4 changes two tests from v3: vowels stop at row 8 (rows 9–B are pitch, tested before vowels), and column D rows 0–3 are a second diacritic block.

**Structural role.** The structure layer (§8) uses each class's role, not just its name. In v4.2 each class holds one kind of thing: column F rows 0–3 hold the phrase marks, and row F holds every tone mark.

| Role | Classes and bytes | Attaches to |
|---|---|---|
| Base | consonant, vowel | starts a segment |
| Postfix modifier | diacritic (except `0x00`, `0x02`), modifiers II, `0xE0`–`0xE2`, `0x3F` ̆, `0x4F` ː | the segment before it |
| Prefix mark | `0x00` ˈ, `0x02` ˌ | the syllable after it |
| Boundary | `0x0F` silence, `0x1F`, `0x2F` ., `0xF1` ‖, `0xF2` \| | sits between units |
| Tone letter | `0x5F`–`0xEF` | the syllable before it |
| Downstep | `0xFF` ꜜ | the syllable after it |
| Intonation | `0xF0` ↗ global rise, `0xF3` ↘ global fall | from the syllable after it to the end of its group |
| Pitch | rows 9–B, columns A–F | pairs (§7) |
| Effects | `0xAD` `0xBD` `0xCD` `0xDD` | the pitch pair before it |

## 4 Consonant table

The 86 consonants sit at column (place) × row (manner). Six of them are affricates with bytes of their own (§8.2). Aspirated and unreleased stops no longer have rows of their own: they are written as base + modifier, as in IPA (pʰ = `0x13 0xDE`, p̚ = `0x13 0x0E`).

| Row | Bilabial (1) | Labiodental (2) | Dental (3) | Alveolar (4) | Postalv. (5) | Retroflex (6) | Palatal (7) | Velar (8) | Uvular (9) | Pharyng. (A) | Epiglot. (B) | Glottal (C) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 fricative, voiced | β | v | ð | z | ʒ | ʐ | ʝ | ɣ | ʁ | ʕ | ʢ | ɦ |
| 1 fricative, voiceless | ɸ | f | θ | s | ʃ | ʂ | ç | x | χ | ħ | ʜ | h |
| 2 stop, voiced | b | b͡v | d̪͡ð | d | d͡ʒ | ɖ | ɟ | ɡ | ɢ | | | |
| 3 stop, voiceless | p | p͡f | t̪͡θ | t | t͡ʃ | ʈ | c | k | q | | ʡ | ʔ |
| 4 implosive | ɓ | | | ɗ | | ᶑ | ʄ | ɠ | ʛ | | | |
| 5 click | ʘ | | ǀ | ǁ | ǃ | | ǂ | | | | | |
| 6 2nd fricative, voiced | | | | ɮ | ʑ | | | | | | | |
| 7 2nd fricative, voiceless | ʍ | | | ɬ | ɕ | | ɧ | | | | | |
| 8 nasal | m | ɱ | | n | | ɳ | ɲ | ŋ | ɴ | | | |
| 9 approximant | w | ʋ | | ɹ | | ɻ | j | ɰ | | | | |
| A lateral approx. | | ɥ | | l | | ɭ | ʎ | ʟ | | | | |
| B trill | ʙ | | | r | | | | | ʀ | | | |
| C tap / flap | | ⱱ | | ɾ | | ɽ | | | | | | |
| D lateral flap | | | | ɺ | | | | | | | | |

Rows 6–7 hold a second fricative pair where a column needs one. Their extra feature is not in the bits, so it is listed in the exception table below.

**Exceptions.** For these bytes the nibbles alone give the wrong feature value. Conforming code must apply this table; it is part of the type, not an application choice. (The reference converter applies it in `features()`.)

| Byte | Sound | Bits say | Actual |
|---|---|---|---|
| `0x22` `0x23` | b͡v p͡f | labiodental stop | labiodental affricate |
| `0x32` `0x33` | d̪͡ð t̪͡θ | dental stop | dental affricate |
| `0x52` `0x53` | d͡ʒ t͡ʃ | postalveolar stop | postalveolar affricate |
| `0x17` | ʍ | bilabial | labial-velar |
| `0x77` | ɧ | palatal | palatal-velar |
| `0x56` `0x57` | ʑ ɕ | postalveolar | alveolo-palatal |
| `0x46` `0x47` | ɮ ɬ | central fricative | lateral fricative |
| `0x2A` | ɥ | labiodental lateral | labial-palatal approximant |

The lateral row is frozen as of v4; ɥ stays in the labiodental lateral cell.

## 5 Vowel table

In columns A–F the high nibble stops meaning place and becomes two bit fields: backness and rounding. Rows 4–7 are the four cardinal heights; row 8 holds the six non-cardinal vowels.

    h' = high - 0xA,   backness = h' >> 1,   rounded = h' & 1

| Row (height) | Front (A) | Front rd. (B) | Central (C) | Central rd. (D) | Back (E) | Back rd. (F) |
|---|---|---|---|---|---|---|
| 4 close | i | y | ɨ | ʉ | ɯ | u |
| 5 close-mid | e | ø | ɘ | ɵ | ɤ | o |
| 6 open-mid | ɛ | œ | ɜ | ɞ | ʌ | ɔ |
| 7 open | a | ɶ | ä | ɒ̈ | ɑ | ɒ |
| 8 non-cardinal | ɪ | ʏ | æ | ɐ | ʊ | ə |

Row 8 is not read from the bits. Its six vowels do not share a height, and three (æ, ʊ, ə) sit in a column that does not match them. Conforming code must use this table for row 8:

| Byte | Vowel | Height | Backness | Rounded |
|---|---|---|---|---|
| `0xA8` | ɪ | near-close | front | no |
| `0xB8` | ʏ | near-close | front | yes |
| `0xC8` | æ | near-open | front | no |
| `0xD8` | ɐ | near-open | central | no |
| `0xE8` | ʊ | near-close | back | yes |
| `0xF8` | ə | mid | central | no |

All vowels are voiced. R-colouring is the modifier `0x08` ˞ (ɚ = `0xF8 0x08`, ɝ = `0xC6 0x08`).

## 6 Modifiers, tones and marks

Modifiers are the bytes that never stand alone: they change the sound before them (postfix) or the syllable after them (prefix). Their exact attachment rules are in §8.

**Postfix modifiers (37 bytes)**

| Group | Bytes |
|---|---|
| Tongue root and position | `0x01` ̘ · `0x03` ̙ · `0x04` ̝ · `0x05` ̞ · `0x06` ̟ · `0x07` ̠ |
| Phonation | `0x0A` ̤ · `0x0B` ̰ · `0x0C` ̬ · `0x0D` ̥ · `0xD0` ʱ · `0xD2` ͈ · `0xD3` ͉ |
| Release and airflow | `0x0E` ̚ · `0xDE` ʰ · `0xEE` ʰʰ · `0xBE` ʼ |
| Secondary articulation | `0x1E` ʷ · `0x7E` ʲ · `0x6E` ʲʲ · `0xD1` ˠ · `0xAE` ˤ · `0x9E` ˤˤ · `0xCE` ˀ · `0x8E` (see §13) |
| Place detail | `0x2E` ̼ · `0x3E` ̪ · `0x4E` ̺ · `0xFE` ̻ · `0x09` ̈ |
| Nasality and colour | `0x5E` ̃ · `0x08` ˞ |
| Syllabicity | `0xE0` ̩ syllabic · `0xE1` ̯ non-syllabic |
| Length | `0x4F` ː long · `0xE2` ˑ half-long · `0x3F` ̆ extra-short |

**Prefix marks.** `0x00` ˈ primary stress and `0x02` ˌ secondary stress come before the syllable they mark, as in IPA. They are the only bytes in the diacritic column that attach forward.

**Tones (row F).** `0x5F` ˥ · `0x6F` ˦ · `0x7F` ˧ · `0x8F` ˨ · `0x9F` ˩ are level tones; `0xAF` ˩˥ · `0xBF` ˥˩ · `0xCF` ˦˥ · `0xDF` ˩˨ · `0xEF` ˧˦˧ are contours. A tone letter follows its syllable, as IPA tone letters do. `0xFF` ꜜ downstep comes before the syllable it lowers, as in IPA: a high tone after it is realised lower than the high tone before it. Upstep ꜛ has no byte (§13).

**Phrase marks (column F, rows 0–3).** `0xF0` ↗ global rise and `0xF3` ↘ global fall are IPA's intonation marks: the pitch of the stretch from the next syllable to the end of its group rises or falls overall, as in a yes/no question or the end of a statement. `0xF2` | ends a minor group and `0xF1` ‖ a major group.

**Boundaries.** `0x0F` silence (pause or word space), `0x1F` syllable boundary with no IPA spelling, `0x2F` . explicit syllable break, `0xF2` | minor group, `0xF1` ‖ major group.

## 7 Pitch and effects

Pitch is a two-byte pair (P₀, P₁). P₀ is always a register digit; P₁ decides whether the pair is a speech pitch or a sung note. Unchanged from v3.

| Row | A | B | C | D | E | F |
|---|---|---|---|---|---|---|
| 9 register digit | 0 | 1 | 2 | 3 | 4 | 5 |
| A note | A | A♯ | B | C | C♯ | D |
| B note | D♯ | E | F | F♯ | G | G♯ |

- **Speech pitch:** P₀ and P₁ are both digits. Step = 6 × P₀ + P₁, from 0 to 35, mapped onto the speaker's F0 range. NEFS fixes the step, not the Hz.
- **Sung pitch:** P₀ is a digit (octave 0–5), P₁ a note. 72 pitches in 12-tone equal temperament; the reference tuning is the application's choice.
- A pitch pair may stand before a syllable (whole-syllable pitch) or after a segment and its modifiers (that segment's pitch). It must never split a segment from its modifiers.

**Effects** follow a pitch pair and modify how it is realised: `0xAD` Mk (mark), `0xBD` Au (auto), `0xCD` Vc (voice), `0xDD` Ef (effect). Eight effect bytes are free: `0xAC` `0xBC` `0xCC` `0xDC` `0xEC` `0xFC` `0xED` `0xFD`. What each assigned effect does is not yet specified (§13).

## 8 Structure layer

Every valid NEFS sequence parses into one fixed hierarchy, so two implementations always group the same bytes the same way: utterance → group → word → syllable → segment → byte. Boundaries are explicit where the bytes mark them and inferred, by the rules below, where they do not.

### 8.1 Segments

A segment is one sound: a base byte followed by every postfix modifier up to the next byte that is not one.

    segment          = base, postfix*
    base             = consonant | vowel | profile-affricate
    profile-affricate = stop, fricative   (only where the profile says so, §8.2)

- ɚ is one segment: `0xF8 0x08`. pʰ is one segment: `0x13 0xDE`. tʲʷ is one segment: `0x43 0x7E 0x1E`. t͡ʃʰ is one segment: `0x53 0xDE`.
- A postfix modifier with no base before it in the same word is invalid (§9).
- Pitch pairs, effects, tones and boundaries end a segment. A postfix modifier after any of them is invalid; it cannot reach back past them.

### 8.2 Affricates

NEFS has no tie byte. An affricate is encoded in one of two ways.

1. **Affricate bytes.** Six affricates have a byte of their own, in stop-row cells that IPA leaves empty. One sound, one byte: place and voicing read from the bits as usual; manner comes from the exception table in §4. Where an application needs the two phases (a synthesizer's closure and frication, a clinical tool's stop and fricative components), it reads them from this table, never from a second byte.

| Byte | Affricate | Stop + fricative | Byte | Affricate | Stop + fricative |
|---|---|---|---|---|---|
| `0x22` | b͡v | `0x12` `0x20` | `0x23` | p͡f | `0x13` `0x21` |
| `0x32` | d̪͡ð | d̪ + `0x30` | `0x33` | t̪͡θ | t̪ + `0x31` |
| `0x52` | d͡ʒ | `0x42` `0x50` | `0x53` | t͡ʃ | `0x43` `0x51` |

2. **Profile pairs.** Every other affricate (t͡s d͡z t͡ɕ d͡ʑ ʈ͡ʂ ɖ͡ʐ k͡x and so on) is a stop byte followed by a fricative byte. The language profile (§11) lists which of these pairs it reads as one segment. With no profile, every such pair is two segments.

**Known limit.** A language that contrasts an affricate with a cluster for a pair without its own byte cannot show the difference in the bytes. Polish *czy* [ʈ͡ʂɨ] "whether" and *trzy* [tʂɨ] "three" are the standard case. If such contrasts matter, a later version can add bytes for them (§13, decision 1).

### 8.3 Syllables

A syllable has one nucleus, an optional onset before it and an optional coda after it.

1. **Nucleus.** Every vowel segment is a nucleus, unless it is an offglide. A vowel is an offglide if it carries `0xE1` (non-syllabic), or if the active language profile lists it with the vowel before it as a diphthong. A consonant carrying `0xE0` (syllabic) is also a nucleus.
2. **Explicit boundaries win.** `0x1F`, `0x2F` and a stress mark (`0x00`, `0x02`) each start a new syllable at that point.
3. **Inferred boundaries.** Between two nuclei with no explicit boundary, the consonants split by maximal onset: the next syllable takes the longest run that the language profile allows as an onset, and the rest is coda. With no profile, the next syllable takes exactly one consonant.
4. **Edges.** Consonants before the first nucleus are its onset; consonants after the last are its coda.

### 8.4 Stress, tone and intonation

- A stress mark sets the stress of the syllable it starts: `0x00` primary, `0x02` secondary.
- If any syllable in a word is marked, every unmarked syllable in that word is unstressed. If none is marked, stress is unknown, except that a one-syllable word is primary.
- A tone letter gives its tone to the syllable before it. Downstep (`0xFF`) applies to the syllable after it.
- An intonation mark (`0xF0` ↗, `0xF3` ↘) applies from the syllable after it to the end of its group (the next `0xF1`, `0xF2` or the end of the utterance), or until the next intonation mark.
- Stress belongs to the syllable, never to a segment. v3 placed stress after a boundary byte; v4 follows IPA order, mark first.

### 8.5 Words, groups and utterances

- `0x0F` (silence) separates words.
- `0xF2` | ends a minor group and `0xF1` ‖ a major group. Both also end the word and syllable before them.
- An utterance is the whole sequence. It needs no header, length prefix or terminator.

## 9 Canonical form, equality and validity

Two NEFS sequences mean the same thing exactly when their canonical forms are byte-identical. No application-level comparison rules are needed.

### 9.1 Canonical form

1. Inside each segment, postfix modifiers are sorted by ascending byte value, except that length marks (`0x3F`, `0xE2`, `0x4F`) come last.
2. A modifier appears at most once per segment. Doubled articulations use their own bytes (`0x6E` ʲʲ, `0x9E` ˤˤ, `0xEE` ʰʰ), never a repeat.
3. At most one stress mark starts a syllable, and it comes before any pitch pair for that syllable.
4. No redundant boundaries: no `0x2F` next to another boundary, no `0x0F` at the start or end of an utterance, no two `0x0F` in a row.
5. An affricate with its own byte is always that byte, never its stop and fricative bytes in a row.
6. Encoders must emit canonical form. Decoders must accept any valid order and may canonicalise it.

Example: a long nasal [ãː] written as `0xA7 0x4F 0x5E` canonicalises to `0xA7 0x5E 0x4F`, so both spellings compare equal.

### 9.2 Equality

- Byte equality of canonical forms is the only equality the type defines.
- Feature comparison (same place? same voicing?) uses §2–§5, including their exception tables.
- Looser equivalence (aspiration does not matter; cot = caught) is a language-profile rule (§11), never part of byte equality.

### 9.3 Invalid sequences

A conforming decoder must report each of these and must not guess a repair:

| Code | Problem |
|---|---|
| E_FREE | a byte with no assignment (Appendix A) |
| E_ORPHAN | a postfix modifier with no base before it in the same word |
| E_DUP | the same modifier twice in one segment |
| E_SPLIT | a pitch pair, tone, effect or boundary between a base and its modifiers |
| E_PITCH | a register digit not followed by a digit or note, or a note with no digit before it |
| E_EFFECT | an effects byte not directly after a pitch pair or another effect |
| E_STRESS | a stress mark with no nucleus after it in the same word, or two marks on one syllable |
| E_TONE | a tone letter with no syllable before it in the same word, or a downstep or intonation mark with no syllable after it in its group |

A word with no nucleus at all (an interjection such as [ʃː]) is valid. It has segments but no syllables.

## 10 IPA input and output

An encoder turns IPA into canonical NEFS in three steps: normalise the text, match the longest symbol at each position, then canonicalise (§9.1). Decoding the result gives back the same canonical IPA.

### 10.1 Normalising IPA text

Applied before any lookup, in this order:

1. Unicode NFD, so a base and its diacritics are separate code points.
2. Tie bars (U+0361, U+035C) are kept as tie marks for §8.2; U+035C becomes U+0361. Withdrawn ligatures become tied pairs: ʦ ʣ ʧ ʤ ʨ ʥ → t͡s d͡z t͡ʃ d͡ʒ t͡ɕ d͡ʑ.
3. Non-IPA letters become official IPA: ȶ → c̟, ȡ → ɟ̟, ȵ → ɲ̟, ȴ → ʎ̟, ʆ → ʃʲ, ʓ → ʒʲ, ɫ → lˠ, ɚ → ə˞, ɝ → ɜ˞, ᶣ → ʷʲ, and capital R (PHOIBLE's unspecified rhotic) → r.
4. Variant forms: ring above (U+030A) → ring below (U+0325); ASCII g → ɡ; ↓ → ꜜ (downstep).
5. tʃ and dʒ get their tie: untied tʃ dʒ, and t̠ʃ d̠ʒ, become t͡ʃ d͡ʒ.
6. `.` and whitespace become boundary bytes (`0x2F`, `0x0F`); they are never dropped. A run of whitespace is one `0x0F`, and none is kept at either end.

### 10.2 Matching

- Longest match first (four code points, then three, two, one; t̪͡θ is four).
- An affricate with its own byte (t͡ʃ d͡ʒ p͡f b͡v t̪͡θ d̪͡ð) encodes as that byte, tied or not for tʃ and dʒ, tied only for the others (*cupful* and *eighth* have clusters). Any other tied pair encodes as stop + fricative; if the active profile does not read that pair as one segment, the encoder must report that the tie was lost.
- An IPA symbol with no NEFS byte must be reported to the caller with its position. Silently skipping it is not allowed. (The reference converter's `encode_report()` returns every problem as position, symbol and kind; `ipa_to_nefs()` raises each one as a warning.)

### 10.3 Round trip

For any IPA string *s* in the NEFS inventory:

    decode(encode(s)) == canonical_ipa(s)

where `canonical_ipa` applies §10.1 and orders each sound's diacritics as §9.1 orders their bytes. Rule-of-thumb check: `is_lossless(s)` in the reference converter, which is false whenever the encoder reported a problem.

Rules that rewrite one pronunciation as another (r → ɹ, [n̩] → [ən]) are not normalisation. They belong to a language profile (§11), because they change what was said.

## 11 Language profiles

A language profile adds the rules that hold for one language but not for NEFS as a whole. Profiles never change byte meanings or byte equality; they add diphthongs, legal onsets, input rewrites and a looser "same sound" comparison on top.

**What a profile may define**

| Part | Used by |
|---|---|
| Diphthong pairs (which vowel + vowel is one nucleus) | §8.3 step 1 |
| Legal onsets (for maximal-onset syllable splitting) | §8.3 step 3 |
| Affricate pairs (which stop + fricative pairs are one segment) | §8.2 |
| Input rewrites (spellings that mean the same pronunciation) | encoders reading that language's IPA |
| Equivalences (different bytes that count as the same sound) | comparison tools such as PhonoTally |

### 11.1 English (General American)

This is the profile PhonoTally uses.

**Diphthongs.** aɪ aʊ ɔɪ eɪ oʊ, also written with ɑ æ ʌ ä for the first vowel, ɛ for e, ə for o, and i or u for the offglide. Any other vowel + vowel is two syllables (*lion*, *piano*, *ruin*).

**Legal two-consonant onsets.** s + any single consonant; any stop or fricative + ɹ, l, w or j. Longer onsets follow from these (spr, str, skw).

**Input rewrites**

- r → ɹ (broad transcription of English /r/).
- A syllabic sonorant becomes schwa + sonorant: [ˈbʌtn̩] → /ˈbʌtən/.
- əɹ and ɜɹ with no vowel after them become ɚ and ɝ.

**Affricate pairs.** tʃ and dʒ have their own bytes. Tied t͡s and d͡z are one segment (loanwords such as *pizza* [ˈpit͡sə], *Zeit*); untied ts and dz are always clusters (*cats*, *beds*). PhonoTally also reads t͡ɕ d͡ʑ ʈ͡ʂ ɖ͡ʐ, tied or not, as one segment, for samples that are not English.

**Equivalences (counted as correct, not as errors)**

| Difference | Example |
|---|---|
| Aspiration `0xDE` or no release `0x0E` on a consonant | [tʰ] = [t] |
| Velarised l in a coda | [bɔlˠ] = [bɔl] |
| ɝ (stressed) and ɚ (unstressed) | same vowel |
| Coda ɹ and r-coloured vowel | [kɑɹ] = [kɑɚ] |
| ɑ ɔ ɒ (cot–caught merger) | [kɑt] = [kɔt] |
| e and o for eɪ and oʊ | [bot] = [boʊt] |
| t or d flapped between vowels before an unstressed vowel | [ˈwɑɾɚ] = [ˈwɑtɚ] |
| ʔ for t before syllabic n | [ˈbʌʔn̩] = [ˈbʌtn̩] |

When stress is unknown, a flap is excused only before ə, ɚ, ɪ, i or o.

## 12 Changes

### 12.1 v4.2 (Dec 21, 2026)

| Area | v4.1 | v4.2 |
|---|---|---|
| Affricate bytes | in the spec, not yet in code | in the converter, PhonoTally, the eSpeak bootstrap and the Klatt synthesizer |
| `0xF0` | ↗ read as upstep | ↗ global rise (IPA's meaning) |
| `0xF3` | free | ↘ global fall (moved from `0xFF`) |
| `0xFF` | ↘ read as downstep | ꜜ downstep, so row F holds every tone mark |
| `0x64` | free | ᶑ retroflex implosive (the empty implosive cell of the retroflex column) |
| ʔ | `0xC2`, the voiced stop row, so it needed an exception | `0xC3`, the voiceless stop row: voicing now reads from the bits |
| Input aliases | | ɚ ɝ, ᶣ → ʷʲ, R → r, ↓ → ꜜ, t̠ʃ d̠ʒ → t͡ʃ d͡ʒ (§10.1) |
| Reporting | required | implemented: `encode_report()`, positions in every warning |
| English profile | no affricate pairs | tied t͡s d͡z are one segment (§11.1) |
| Free bytes | 63 | 61 |

Data stored under v4.1 must be rewritten: `0xFF` (↘) to `0xF3`, and `0xC2` (ʔ) to `0xC3`. Nothing in the repositories stored either; PhonoTally and the synthesis stack read the new bytes.

### 12.2 v3 → v4

v4 changes 38 byte entries (25 moved, 8 new, 5 respelled) and adds the whole structure layer.

| Area | v3 | v4 |
|---|---|---|
| Consonant rows | rows 4–7 were aspirated and unreleased stops | row 4 implosive, 5 click, 6–7 second fricative pair; aspiration (`0xDE`) and non-release (`0x0E`) are modifiers |
| Row meaning | bit layout differed by row group | bit 3 = [sonorant]; bit 0 = voicing in every obstruent row |
| Moved sounds | ɮ ɬ ʑ ɕ in other rows | ɮ ɬ at `0x46`/`0x47`; ʑ ɕ at `0x56`/`0x57` |
| Epiglottal column | two entries | follows the row scheme: ʢ `0xB0`, ʜ `0xB1` (new), ʡ `0xB3` |
| New modifiers | none | `0xD0` ʱ, `0xD1` ˠ, `0xD2` ͈, `0xD3` ͉, `0xE0` ̩, `0xE1` ̯, `0xE2` ˑ |
| Classification | vowels ran to row B | vowels rows 4–8; pitch rows 9–B; column D rows 0–3 are diacritics |
| Velar voiced stop | stored as ASCII g | stored as IPA ɡ; ASCII g accepted on input |
| Modifier spellings | some stored with a base letter (hʰ) | bare modifiers (`0xDE` ʰ, `0x7E` ʲ, `0x6E` ʲʲ, `0xEE` ʰʰ) |
| Lateral row | being workshopped | frozen |
| Stress order | boundary byte, then stress | IPA order: stress mark first (§8.4) |
| Syllables | every syllable needed a `0x1F` boundary | boundaries inferred unless marked (§8.3) |
| Segments, equality, validity | left to applications | defined (§8, §9) |
| Unknown IPA | skipped with a warning | must be reported (§10.2) |
| Language rules | mixed into code | language profiles (§11) |
| Affricates | tʃ and dʒ were two bytes each | six affricate bytes (`0x22 0x23 0x32 0x33 0x52 0x53`) instead of a tie byte |

## 13 Open decisions

These need Niv's call before v4 is frozen as 1.0. Where the spec already states a rule for one of them, that rule is the working default.

1. **More affricate bytes.** Decided: no tie byte; tʃ dʒ p͡f b͡v t̪͡θ d̪͡ð have their own bytes and other pairs follow the profile (§8.2). Still open: whether t͡s d͡z or the Polish ʈ͡ʂ need bytes later, and where they would go (the alveolar stop cells are taken).
2. **Canonical modifier order.** The working rule is ascending byte value with length last (§9.1). An articulatory order (place, then phonation, then release, then length) would read more naturally but needs a table. The reference converter does not reorder modifiers yet.
3. **Two syllable boundaries.** `0x1F` (no IPA spelling) and `0x2F` (.) both start a syllable. Keep both, or make `0x1F` the only boundary and `.` its spelling?
4. **Odd entries.** `0x8E` holds "ɣˤ", a base letter inside the modifier row. `0x6E` ʲʲ, `0x9E` ˤˤ and `0xEE` ʰʰ are doubled modifiers: confirm they are wanted.
5. **Effects semantics.** Mk, Au, Vc and Ef are named but their behaviour is not defined.
6. **Feature exceptions.** §4 and §5 list 19 bytes whose nibbles give the wrong feature. Accept the tables, or move bytes so the bits are always right?
7. **Tone placement.** IPA tone letters follow the syllable; v3 used tone bytes as syllable openers. v4 follows IPA (§8.4). Confirm.
8. **Upstep.** ꜛ has no byte: row F is full. It is rare (it occurs in a few West African and Bantu tone systems). If it is needed, `0xE3`, a free cell of the stress table, is the nearest home, at the cost of a tone mark outside row F.
9. **Validator.** The E_ codes of §9.3 are specified but no reference validator exists yet.

## Appendix A Full byte map

Columns are the high nibble, rows the low nibble: the byte for a cell is column × 16 + row. Blank cells are the 61 free bytes. ◌ marks a combining modifier. Built from `nefs_converter_v4.py`.

| Row | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | A | B | C | D | E | F |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | ˈ | β | v | ð | z | ʒ | ʐ | ʝ | ɣ | ʁ | ʕ | ʢ | ɦ | ʱ | ◌̩ | ↗ |
| 1 | ◌̘ | ɸ | f | θ | s | ʃ | ʂ | ç | x | χ | ħ | ʜ | h | ˠ | ◌̯ | ‖ |
| 2 | ˌ | b | b͡v | d̪͡ð | d | d͡ʒ | ɖ | ɟ | ɡ | ɢ |  |  |  | ◌͈ | ˑ | \| |
| 3 | ◌̙ | p | p͡f | t̪͡θ | t | t͡ʃ | ʈ | c | k | q |  | ʡ | ʔ | ◌͉ |  | ↘ |
| 4 | ◌̝ | ɓ |  |  | ɗ |  | ᶑ | ʄ | ɠ | ʛ | i | y | ɨ | ʉ | ɯ | u |
| 5 | ◌̞ | ʘ |  | ǀ | ǁ | ǃ |  | ǂ |  |  | e | ø | ɘ | ɵ | ɤ | o |
| 6 | ◌̟ |  |  |  | ɮ | ʑ |  |  |  |  | ɛ | œ | ɜ | ɞ | ʌ | ɔ |
| 7 | ◌̠ | ʍ |  |  | ɬ | ɕ |  | ɧ |  |  | a | ɶ | ä | ɒ̈ | ɑ | ɒ |
| 8 | ˞ | m | ɱ |  | n |  | ɳ | ɲ | ŋ | ɴ | ɪ | ʏ | æ | ɐ | ʊ | ə |
| 9 | ◌̈ | w | ʋ |  | ɹ |  | ɻ | j | ɰ |  | 0 | 1 | 2 | 3 | 4 | 5 |
| A | ◌̤ |  | ɥ |  | l |  | ɭ | ʎ | ʟ |  | A | A♯ | B | C | C♯ | D |
| B | ◌̰ | ʙ |  |  | r |  |  |  |  | ʀ | D♯ | E | F | F♯ | G | G♯ |
| C | ◌̬ |  | ⱱ |  | ɾ |  | ɽ |  |  |  |  |  |  |  |  |  |
| D | ◌̥ |  |  |  | ɺ |  |  |  |  |  | Mk | Au | Vc | Ef |  |  |
| E | ◌̚ | ʷ | ◌̼ | ◌̪ | ◌̺ | ◌̃ | ʲʲ | ʲ | ɣˤ | ˤˤ | ˤ | ʼ | ˀ | ʰ | ʰʰ | ◌̻ |
| F | silence | syl. | . | ◌̆ | ː | ˥ | ˦ | ˧ | ˨ | ˩ | ˩˥ | ˥˩ | ˦˥ | ˩˨ | ˧˦˧ | ꜜ |

Sources: `nefs_converter_v4.py` and `nefs_v4_byte_table.html` in Nivlahk/Phylph, the PhonoTally engine in nivlahk.github.io/PHONOTALLY, and NEFS Specification v4.1 (Dec 1, 2026).
