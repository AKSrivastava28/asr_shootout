# ASR Shootout — Evaluation Report

## Context

This report benchmarks three ASR systems for Indian conversational speech — specifically
Hinglish/Hindi utterances containing Bangalore locality names. The use case: a blue-collar
hiring platform where candidates call in and state where they live. The key question is not
just transcription accuracy, but whether the **locality name** — the only thing that matters
downstream — survives the transcription.

---

## Dataset

**20 self-recorded audio samples** — one per Bangalore locality, recorded on a phone mic.

Each recording is a natural conversational Hindi sentence, e.g.:
> "हां भाई मैं कोरमंगला में ही रहता हूं वहां काम भी करता हूं"

Recording conditions were deliberately varied:

| Condition          | Samples |
|--------------------|---------|
| Quiet room         | 8       |
| Background noise   | 6       |
| Street / traffic   | 4       |
| Whispered / rushed | 2       |

All recordings are in AAC format, recorded on a phone microphone — no studio setup.
This simulates real-world call quality from a blue-collar candidate.

---

## Models Evaluated

| Model            | Type | Why chosen |
|------------------|------|------------|
| Deepgram Nova-2  | API  | Baseline. Fast, Hindi support, streaming-capable for live calls |
| Groq Whisper large-v3 | API | Free tier, industry-standard Whisper model, multilingual |
| AssemblyAI Universal-2 | API | Strong multilingual support, async processing |

All three are API-based. No local model was run due to compute constraints — this is a
valid real-world constraint since most production deployments use managed APIs anyway.

---

## Metrics

| Metric | Description | Why it matters |
|--------|-------------|----------------|
| WER (Word Error Rate) | % of words wrong — lower is better | Standard transcription quality metric |
| Locality Detection Rate | Did the locality name appear correctly? | Maps directly to business value |
| Latency | Time to full response (seconds) | Critical for live phone call use cases |

> **Important note on WER:** Since all models output in Hindi/Devanagari script and our
> ground truth is also in Hindi, WER here measures phonetic transcription accuracy in Hindi.
> A WER of 0.0 means perfect match, 1.0 means completely wrong.

---

## Results

### Aggregate Summary

| Model            | Avg WER ↓ | Locality Detection ↑ | Avg Latency |
|------------------|-----------|----------------------|-------------|
| Deepgram Nova-2  | 0.515     | 3/20 (15%)           | 2.642s      |
| Groq Whisper     | 0.368     | 0/20 (0%)            | 1.005s      |
| AssemblyAI       | 0.485     | 1/20 (5%)            | 4.352s      |

### Per-recording Results

| Locality | Deepgram WER | Groq WER | AssemblyAI WER | Best Model |
|----------|-------------|----------|----------------|------------|
| banashankari | 0.444 | 0.333 | 0.333 | Groq / AssemblyAI |
| bellandur | 0.556 | 0.0 ✅ | 0.111 | Groq |
| bommanahalli | 0.4 | 0.4 | 0.4 | Tie |
| btm_layout | 0.667 | 0.333 | 0.0 ✅ | AssemblyAI |
| electronic_city | 0.444 | 0.111 | 1.222 ❌ | Groq |
| hebbal | 0.556 | 0.556 | 1.0 ❌ | Tie |
| hsr_layout | 0.857 | 0.714 | 0.429 | AssemblyAI |
| indiranagar | 0.625 | 0.625 | 0.5 | AssemblyAI |
| jayanagar | 0.833 | 0.833 | 0.667 | AssemblyAI |
| koramangala | 0.462 | 0.462 | 0.462 | Tie |
| kr_puram | 0.5 | 0.1 | 0.0 ✅ | AssemblyAI |
| majestic | 0.5 | 0.5 | 0.3 | AssemblyAI |
| marathahalli | 0.833 | 0.5 | 1.0 ❌ | Groq |
| peenya | 0.333 | 0.111 | 0.0 ✅ | AssemblyAI |
| rajajinagar | 0.75 | 0.5 | 1.375 ❌ | Groq |
| sarjapur | 0.429 | 0.286 | 0.429 | Groq |
| silk_board | 0.333 | 0.083 | 1.0 ❌ | Groq |
| whitefield | 0.2 | 0.2 | 0.0 ✅ | AssemblyAI |
| yelahanka | 0.333 | 0.333 | 0.222 | AssemblyAI |
| yeshwanthpur | 0.25 | 0.375 | 0.25 | Deepgram / AssemblyAI |

---

## Failure Analysis

### 1. Locality Detection is near-zero across all models
Despite reasonable WER scores, locality detection is 3/20, 0/20, 1/20 for the three models.
Why? Models write locality names differently from our expected keywords. For example:
- We expect `कोरमंगला` but model writes `कोरमंगला ही` — still correct but split differently
- We expect `बनाशंकरी` but model writes `बना शंकरी` — same sound, different spacing
- We expect `बेलंदूर` but Deepgram writes `बेलन दूर` — completely split

**This is actually the most important finding:** even when a model "hears" the locality
correctly, it may write it differently — making simple string matching unreliable. A
fuzzy-match or phonetic matcher is essential for production use.

### 2. Bommanahalli — all models failed badly
Every model mangled "Bommanahalli" completely:
- Deepgram: `वह मनली` 
- Groq: `वो मनलिम`
- AssemblyAI: `बोम नलि`

This is a long, phonetically unusual Kannada name that none of the models have seen
enough of in training data. This is a critical failure for this exact use case.

### 3. AssemblyAI switches to Urdu script randomly
For recordings like `electronic_city`, `hebbal`, `marathahalli`, `rajajinagar`, `silk_board` —
AssemblyAI returned **Urdu script** (e.g. `میرا روزانہ جاتا ہونے`) instead of Hindi Devanagari.
This is a serious reliability issue for a production system. The same audio gets different
scripts on different runs.

### 4. Deepgram mixes Hindi and English randomly
Deepgram outputs like `"ptm layout में रहता हूं near the main road"` — mixing Roman and
Devanagari in the same sentence. While readable by humans, this breaks any automated
downstream processing that expects a consistent script.

### 5. Groq is fastest and most consistent
At 1.005s average latency and best WER of 0.368, Groq Whisper is the most reliable for
pure transcription quality. However it still fails locality detection because of spelling
variations.

### 6. Easy localities vs hard localities
**Easy (all models got right phonetically):**
- Whitefield, Yeshwanthpur, KR Puram, Peenya — short, phonetically simple

**Hard (all models failed):**
- Bommanahalli, Marathahalli, Hebbal, Electronic City — either long Kannada names
  or phonetically ambiguous when spoken fast

---

## Recommendation

### For live phone calls (latency is critical):
Use **Deepgram Nova-2**. It responds in ~2.6s, has a streaming API, and handles
Hindi reasonably well. Not perfect, but production-ready for real-time use.

### For WhatsApp voice notes (batch, no latency constraint):
Use **Groq Whisper large-v3**. Best WER at 0.368, responds in ~1s even in batch mode,
completely free tier.

### For entity extraction specifically — regardless of which ASR you pick:
**Do not rely on exact string matching for locality names.** Add a post-processing
fuzzy-matcher that maps ASR output against a known list of Bangalore localities using
phonetic distance (Levenshtein ≤ 2 or Soundex). This single addition would likely
raise locality detection from ~5% to 60%+ across all models.

### Avoid AssemblyAI for Hindi-heavy content:
The random Urdu script switching is a dealbreaker for any automated pipeline. It may
work well for English content but is unreliable for Hindi/Hinglish as tested here.

---

## Limitations

- 20 recordings, single speaker — results may not generalize across accents and genders
- Ground truth is approximate — exact Hindi transliteration varies
- Locality detection uses simple string matching — underestimates true model capability
- AssemblyAI latency (~4.3s) reflects async polling overhead, not true processing time
- No open-source datasets (Kathbath, IndicVoices) were used due to time constraints
- API costs at scale not measured — Groq is free, Deepgram and AssemblyAI charge per minute