# ASR Shootout

Benchmarking Deepgram, Whisper, and AssemblyAI on Indian conversational speech —
specifically Hinglish sentences containing Bangalore locality names.

## Repo Structure

```
asr-shootout/
├── recordings/          # 20 mp3 files (one per locality)
├── pipeline.py          # main benchmarking script
├── results.csv          # auto-generated after running pipeline.py
├── report.md            # findings and recommendation
├── requirements.txt     # Python dependencies
└── README.md
```

## Setup

**1. Clone and install dependencies**
```bash
pip install -r requirements.txt
```

**2. Add your API keys**

Create a `.env` file in the root folder:
```
DEEPGRAM_API_KEY=13760fab1f406c5dfbfc6484ebef755e96cf3cef
OPENAI_API_KEY=your_openai_key
ASSEMBLYAI_API_KEY=your_assemblyai_key
```

Get keys here:
- Deepgram: https://console.deepgram.com (free tier available)
- OpenAI: https://platform.openai.com
- AssemblyAI: https://www.assemblyai.com (free tier available)

**3. Add your recordings**

Place all 20 mp3 files in the `recordings/` folder. Name them exactly as:
```
01_koramangala.mp3
02_indiranagar.mp3
03_whitefield.mp3
... and so on
```

**4. Run the pipeline**
```bash
python pipeline.py
```

This will:
- Send each recording to Deepgram, Whisper, and AssemblyAI
- Compute WER and Locality Detection Rate for each model
- Save full results to results.csv
- Print a summary table to the terminal

## Metrics

| Metric | Description |
|--------|-------------|
| WER | Word Error Rate — lower is better |
| Locality Detection Rate | Did the locality name appear correctly in the transcription? |
| Latency | Time for model to return a response (seconds) |

## Notes

- Ground truth strings in `pipeline.py` (the `GROUND_TRUTH` dict) should match
  exactly what you said in your recordings. Edit them if needed.
- AssemblyAI uses async polling — its latency numbers are not comparable to
  Deepgram/Whisper for live call use cases.
- results.csv is overwritten each time you run the pipeline.
