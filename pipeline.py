"""
ASR Shootout Pipeline
=====================
Benchmarks Deepgram, Groq Whisper, and AssemblyAI
against 20 self-recorded Bangalore locality audio files (AAC format).

Usage:
    python pipeline.py

Set your API keys in a .env file:
    DEEPGRAM_API_KEY=your_key
    GROQ_API_KEY=your_key
    ASSEMBLYAI_API_KEY=your_key

Requirements:
    pip install requests python-dotenv jiwer pydub
    winget install ffmpeg
"""

import os
import io
import time
import csv
import re
from pathlib import Path

import requests
from dotenv import load_dotenv
from jiwer import wer
from pydub import AudioSegment

# ── Load API keys ──────────────────────────────────────────────────────────────
load_dotenv()
DEEPGRAM_API_KEY   = os.getenv("DEEPGRAM_API_KEY")
GROQ_API_KEY       = os.getenv("GROQ_API_KEY")
ASSEMBLYAI_API_KEY = os.getenv("ASSEMBLYAI_API_KEY")

# ── Ground truth in Hindi script (matches what models actually output) ─────────
GROUND_TRUTH = {
    "koramangala":    "हां भाई मैं कोरमंगला में ही रहता हूं वहां काम भी करता हूं",
    "indiranagar":    "मेरा घर इंदिरानगर में है मेट्रो के पास",
    "whitefield":     "मैं वाइटफील्ड से हूं थोड़ा दूर है बट ठीक है",
    "electronic_city":"इलेक्ट्रॉनिक सिटी में जॉब है मेरा रोज़ाना जाता हूं",
    "marathahalli":   "हां मराठाहल्ली में रहता हूं मैं",
    "jayanagar":      "जयानगर साइड में मेरा घर है",
    "rajajinagar":    "मैं राजाजीनगर में रहता हूं पुराना एरिया है",
    "hebbal":         "हेब्बल में हूं मैं फ्लाईओवर के पास वाला एरिया",
    "yelahanka":      "येलहंका में रहता हूं थोड़ा बाहर है सिटी से",
    "banashankari":   "बनाशंकरी में मेरा घर है बस स्टॉप के पास",
    "hsr_layout":     "एचएसआर लेआउट में हूं मैं सेकंड सेक्टर",
    "btm_layout":     "बीटीएम लेआउट में रहता हूं नियर द मेन रोड",
    "majestic":       "मैं मैजेस्टिक के पास रहता हूं बस स्टैंड वाला एरिया",
    "silk_board":     "सिल्क बोर्ड के पास मेरा घर है वहां ट्रैफिक बहुत होती है",
    "bellandur":      "बेलंदूर में हूं मैं लेक के पास वाला एरिया",
    "sarjapur":       "सारजापुर रोड पे रहता हूं थोड़ा अंदर",
    "bommanahalli":   "बोम्मनहल्ली में मेरा घर है",
    "kr_puram":       "के आर पुरम में रहता हूं रेलवे स्टेशन के पास",
    "peenya":         "पीन्या में हूं इंडस्ट्रियल एरिया के पास रहता हूं",
    "yeshwanthpur":   "यशवंतपुर में रहता हूं मैं सर्कल के पास",
}

# Locality keywords in Hindi script — what we search for in transcription
LOCALITY_KEYWORDS = {
    "koramangala":    "कोरमंगला",
    "indiranagar":    "इंदिरानगर",
    "whitefield":     "वाइटफील्ड",
    "electronic_city":"इलेक्ट्रॉनिक सिटी",
    "marathahalli":   "मराठाहल्ली",
    "jayanagar":      "जयानगर",
    "rajajinagar":    "राजाजीनगर",
    "hebbal":         "हेब्बल",
    "yelahanka":      "येलहंका",
    "banashankari":   "बनाशंकरी",
    "hsr_layout":     "एचएसआर",
    "btm_layout":     "बीटीएम",
    "majestic":       "मैजेस्टिक",
    "silk_board":     "सिल्क बोर्ड",
    "bellandur":      "बेलंदूर",
    "sarjapur":       "सारजापुर",
    "bommanahalli":   "बोम्मनहल्ली",
    "kr_puram":       "के आर पुरम",
    "peenya":         "पीन्या",
    "yeshwanthpur":   "यशवंतपुर",
}

# Also check these English/Roman fallback keywords (Deepgram sometimes outputs these)
LOCALITY_KEYWORDS_ROMAN = {
    "koramangala":    "koramangala",
    "indiranagar":    "indiranagar",
    "whitefield":     "whitefield",
    "electronic_city":"electronic city",
    "marathahalli":   "marathahalli",
    "jayanagar":      "jayanagar",
    "rajajinagar":    "rajajinagar",
    "hebbal":         "hebbal",
    "yelahanka":      "yelahanka",
    "banashankari":   "banashankari",
    "hsr_layout":     "hsr",
    "btm_layout":     "btm",
    "majestic":       "majestic",
    "silk_board":     "silk",
    "bellandur":      "bellandur",
    "sarjapur":       "sarjapur",
    "bommanahalli":   "bommanahalli",
    "kr_puram":       "puram",
    "peenya":         "peenya",
    "yeshwanthpur":   "yeshwanthpur",
}

RECORDINGS_DIR = Path("recordings")
RESULTS_FILE   = Path("results.csv")


# ── Helpers ────────────────────────────────────────────────────────────────────

def normalize(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[^\w\s]", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text

def locality_detected(transcription: str, key: str) -> bool:
    """Check both Hindi script and Roman script keywords."""
    t = normalize(transcription)
    hindi_kw = LOCALITY_KEYWORDS.get(key, "").lower()
    roman_kw = LOCALITY_KEYWORDS_ROMAN.get(key, "").lower()
    return hindi_kw in t or roman_kw in t

def compute_wer(reference: str, hypothesis: str) -> float:
    try:
        return round(wer(normalize(reference), normalize(hypothesis)), 3)
    except Exception:
        return 1.0

def convert_to_mp3_bytes(audio_path: Path) -> bytes:
    audio = AudioSegment.from_file(str(audio_path))
    buf = io.BytesIO()
    audio.export(buf, format="mp3")
    buf.seek(0)
    return buf.read()


# ── Model 1: Deepgram ──────────────────────────────────────────────────────────

def transcribe_deepgram(audio_path: Path) -> tuple:
    url = (
        "https://api.deepgram.com/v1/listen"
        "?model=nova-2"
        "&language=hi"
        "&punctuate=false"
    )
    headers = {
        "Authorization": f"Token {DEEPGRAM_API_KEY}",
        "Content-Type": "audio/aac",
    }
    with open(audio_path, "rb") as f:
        audio_data = f.read()

    start = time.time()
    response = requests.post(url, headers=headers, data=audio_data)
    latency = round(time.time() - start, 3)

    if response.status_code != 200:
        print(f"    [Deepgram] Error {response.status_code}: {response.text}")
        return "", latency

    result = response.json()
    transcript = (
        result.get("results", {})
              .get("channels", [{}])[0]
              .get("alternatives", [{}])[0]
              .get("transcript", "")
    )
    return transcript, latency


# ── Model 2: Groq Whisper ──────────────────────────────────────────────────────

def transcribe_groq(audio_path: Path) -> tuple:
    url = "https://api.groq.com/openai/v1/audio/transcriptions"
    headers = {"Authorization": f"Bearer {GROQ_API_KEY}"}
    mp3_bytes = convert_to_mp3_bytes(audio_path)

    start = time.time()
    response = requests.post(
        url,
        headers=headers,
        files={"file": (audio_path.stem + ".mp3", mp3_bytes, "audio/mpeg")},
        data={"model": "whisper-large-v3", "language": "hi"},
    )
    latency = round(time.time() - start, 3)

    if response.status_code != 200:
        print(f"    [Groq Whisper] Error {response.status_code}: {response.text}")
        return "", latency

    return response.json().get("text", ""), latency


# ── Model 3: AssemblyAI ────────────────────────────────────────────────────────

def transcribe_assemblyai(audio_path: Path) -> tuple:
    auth_headers = {"authorization": ASSEMBLYAI_API_KEY}

    with open(audio_path, "rb") as f:
        upload_resp = requests.post(
            "https://api.assemblyai.com/v2/upload",
            headers=auth_headers,
            data=f
        )
    if upload_resp.status_code != 200:
        print(f"    [AssemblyAI] Upload error: {upload_resp.text}")
        return "", 0.0
    audio_url = upload_resp.json()["upload_url"]

    start = time.time()
    resp = requests.post(
        "https://api.assemblyai.com/v2/transcript",
        headers={**auth_headers, "content-type": "application/json"},
        json={
            "audio_url": audio_url,
            "speech_models": ["universal-2"],
        },
    )
    if resp.status_code != 200:
        print(f"    [AssemblyAI] Job error: {resp.text}")
        return "", 0.0
    transcript_id = resp.json()["id"]

    while True:
        poll = requests.get(
            f"https://api.assemblyai.com/v2/transcript/{transcript_id}",
            headers=auth_headers
        )
        status = poll.json().get("status")
        if status == "completed":
            return poll.json().get("text", ""), round(time.time() - start, 3)
        elif status == "error":
            print(f"    [AssemblyAI] Failed: {poll.json().get('error')}")
            return "", round(time.time() - start, 3)
        time.sleep(2)


# ── Main pipeline ──────────────────────────────────────────────────────────────

def run_pipeline():
    audio_files = sorted(RECORDINGS_DIR.glob("*.aac"))
    if not audio_files:
        print("No .aac files found in recordings/ folder.")
        return

    print(f"Found {len(audio_files)} recordings. Starting benchmark...\n")
    rows = []

    for audio_path in audio_files:
        key = audio_path.stem
        ground_truth = GROUND_TRUTH.get(key, "")

        if not ground_truth:
            print(f"⚠ No ground truth for '{key}' — skipping.\n")
            continue

        print(f"► {audio_path.name}")

        print("  → Deepgram...")
        dg_text, dg_lat = transcribe_deepgram(audio_path)
        dg_wer = compute_wer(ground_truth, dg_text)
        dg_hit = locality_detected(dg_text, key)

        print("  → Groq Whisper...")
        gr_text, gr_lat = transcribe_groq(audio_path)
        gr_wer = compute_wer(ground_truth, gr_text)
        gr_hit = locality_detected(gr_text, key)

        print("  → AssemblyAI...")
        aa_text, aa_lat = transcribe_assemblyai(audio_path)
        aa_wer = compute_wer(ground_truth, aa_text)
        aa_hit = locality_detected(aa_text, key)

        print(f"  Deepgram   : {dg_text}")
        print(f"  Groq       : {gr_text}")
        print(f"  AssemblyAI : {aa_text}")
        print(f"  ✓ Done\n")

        rows.append({
            "file":                    audio_path.name,
            "ground_truth":            ground_truth,
            "locality":                LOCALITY_KEYWORDS.get(key, ""),
            "deepgram_text":           dg_text,
            "deepgram_wer":            dg_wer,
            "deepgram_locality_hit":   dg_hit,
            "deepgram_latency_s":      dg_lat,
            "groq_text":               gr_text,
            "groq_wer":                gr_wer,
            "groq_locality_hit":       gr_hit,
            "groq_latency_s":          gr_lat,
            "assemblyai_text":         aa_text,
            "assemblyai_wer":          aa_wer,
            "assemblyai_locality_hit": aa_hit,
            "assemblyai_latency_s":    aa_lat,
        })

    if not rows:
        print("No results to save.")
        return

    with open(RESULTS_FILE, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Results saved → {RESULTS_FILE}\n")

    n = len(rows)
    print("=" * 65)
    print(f"{'Model':<16} {'Avg WER':>10} {'Locality Acc':>14} {'Avg Latency':>13}")
    print("=" * 65)
    for model, wer_k, hit_k, lat_k in [
        ("Deepgram",     "deepgram_wer",   "deepgram_locality_hit",   "deepgram_latency_s"),
        ("Groq Whisper", "groq_wer",       "groq_locality_hit",       "groq_latency_s"),
        ("AssemblyAI",   "assemblyai_wer", "assemblyai_locality_hit", "assemblyai_latency_s"),
    ]:
        avg_wer = round(sum(r[wer_k] for r in rows) / n, 3)
        hits    = sum(1 for r in rows if r[hit_k])
        avg_lat = round(sum(r[lat_k] for r in rows) / n, 3)
        print(f"{model:<16} {avg_wer:>10.3f} {f'{hits}/{n}':>14} {f'{avg_lat}s':>13}")
    print("=" * 65)


if __name__ == "__main__":
    run_pipeline()
