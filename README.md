# GenesisKB — Bitcoin Conference Knowledge Base

Automated evaluation framework for STT providers on Bitcoin conference content.
Runs Whisper (large-v3), Gemini (2.0 Flash), and Sarvam (saaras:v3) in parallel,
computes WER/CER/MER metrics against bitcointranscripts ground truth, corrects
using a Bitcoin-domain LLM pass, and summarizes with structured JSON output.

```
┌─────────────────────────────────────────────────────────────────────────────┐
│  YouTube URL                                                                │
│       │                                                                     │
│       ▼                                                                     │
│  MediaProcessor (yt-dlp + ffmpeg)  →  MP3 audio file                       │
│       │                                                                     │
│       ├──────────────────────────────────────────────────────────┐         │
│       ▼                          ▼                               ▼         │
│  Whisper large-v3           Gemini 2.0 Flash           Sarvam saaras:v3    │
│  (OpenAI API)               (Files API)                (sarvamai SDK)      │
│       │                          │                               │         │
│       └──────────────────────────┴───────────────────────────────┘         │
│                                  │                                          │
│                      Reference fetch (bitcointranscripts)                   │
│                                  │                                          │
│                    WER / CER / MER / WIL  (jiwer)                          │
│                                  │                                          │
│                  Bitcoin-domain correction (GPT-4o-mini)                    │
│                                  │                                          │
│                     Structured summary (GPT-4o-mini)                        │
│                                  │                                          │
│                        SQLite DB  +  CSV export                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

## Providers Benchmarked

| Provider | Model | WER (HF Leaderboard) | Notes |
|---|---|---|---|
| OpenAI Whisper | whisper-large-v3 | **6.43%** | Best accuracy |
| Google Gemini | gemini-2.0-flash | ~8-12% (estimated) | Fastest, no chunking |
| Sarvam | saaras:v3 | Optimized for Indian langs | Best for hi/ta/kn etc. |

## Quick Start

### 1. Clone and install

```bash
git clone https://github.com/genesis-kb/transcription_engine
cd transcription_engine/.. # repo root

# Install eval dependencies
pip install -r requirements-eval.txt

# Install existing transcription_engine deps
pip install -r transcription_engine/requirements.txt
```

### 2. Configure environment

```bash
cp .env.example .env
# Fill in: OPENAI_API_KEY, GEMINI_API_KEY, SARVAM_API_KEY, YOUTUBE_DATA_API_KEY
```

### 3. Run batch evaluation (CLI)

```bash
# Create urls.txt with YouTube URLs
echo "https://www.youtube.com/watch?v=dQw4w9WgXcQ" > urls.txt

# Run evaluation on all URLs
PYTHONPATH=.:transcription_engine python scripts/run_batch.py \
  --input urls.txt \
  --output results.csv
```

### 4. Start the API

```bash
PYTHONPATH=.:transcription_engine uvicorn api.main:app --port 8001 --reload
```

### 5. Start the frontend

```bash
cd genesiskb-frontend
npm install
npm run dev
# Open http://localhost:5173
```

### Docker (all-in-one)

```bash
cp .env.example .env   # fill in API keys
docker compose up
# API: http://localhost:8001
# Frontend: http://localhost:5173
```

## API Endpoints

| Method | Path | Description |
|---|---|---|
| POST | `/pipeline/run` | Submit YouTube URL to pipeline |
| GET | `/pipeline/status/:id` | Check job status |
| WS | `/ws/pipeline/:id` | Real-time progress stream |
| GET | `/transcripts` | List all processed videos |
| GET | `/transcripts/:id` | Get video detail + all transcripts |
| GET | `/benchmark/results` | WER/CER/MER for all providers |
| GET | `/discovery/conferences` | Scraped Bitcoin conferences |
| GET | `/discovery/youtube-search?conference=X` | Find talks on YouTube |
| GET | `/export/csv` | Download results CSV |

## Folder Structure

```
genesisKB/
├── transcription_engine/       # Existing — untouched
├── evaluation/                 # NEW: STT providers + metrics + runner
│   ├── providers/
│   │   ├── whisper_provider.py    # OpenAI whisper-large-v3
│   │   ├── gemini_provider.py     # Gemini 2.0 Flash
│   │   └── sarvam_provider.py     # Sarvam saaras:v3
│   ├── metrics.py              # WER/CER/MER/WIL via jiwer
│   ├── reference_fetcher.py    # bitcointranscripts ground truth
│   ├── corrector.py            # Bitcoin-domain GPT-4o-mini pass
│   ├── summarizer.py           # Structured JSON summary
│   └── runner.py               # 7-step pipeline orchestrator
├── discovery/                  # NEW: conference + video discovery
│   ├── coinpedia_scraper.py    # Scrapes events.coinpedia.org
│   └── youtube_searcher.py     # YouTube Data API v3
├── storage/                    # NEW: SQLite persistence
│   ├── models.py               # SQLModel tables
│   ├── database.py             # Engine + session
│   └── csv_exporter.py         # pandas → CSV
├── api/                        # NEW: FastAPI on port 8001
│   ├── main.py                 # App + WebSocket
│   └── routers/
├── genesiskb-frontend/         # NEW: React dashboard
├── scripts/
│   └── run_batch.py            # CLI batch runner (rich progress)
├── requirements-eval.txt       # New dependencies
├── .env.example
└── docker-compose.yml
```

## Known Limitations

- **Job persistence:** Pipeline jobs use FastAPI `BackgroundTasks`. If the API server
  restarts while a job is running, the job is lost (not requeued). This is acceptable
  for the POC / competency test use case.
  **Production upgrade path:** Replace `BackgroundTasks` with [Celery](https://docs.celeryq.dev/)
  + Redis for durable task queuing, retries, and horizontal scaling.

- **SQLite concurrency:** The default SQLite setup does not support multiple concurrent
  writers. For production with parallel pipelines, migrate to PostgreSQL
  (already used by `transcription_engine`).

- **Sarvam SDK stability:** The `sarvamai` SDK API surface changes between versions.
  The provider wraps both `client.speech_to_text.transcribe()` and the `client.asr()`
  fallback in try/except to handle version differences.

## Reference Transcripts

Ground truth is fetched from [bitcointranscripts](https://github.com/bitcointranscripts/bitcointranscripts)
via the GitHub API. Title matching uses `rapidfuzz.fuzz.token_sort_ratio()` with a
threshold of 75. If no match is found, all metrics are set to `null` and the CSV notes
"no reference transcript available — qualitative only".
