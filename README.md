# Andaaz Se — Honest Home-Cooking Recipes with AI

> **Turn spoken home-cooking videos, audio clips, and kitchen photos into structured, trustworthy, interactive recipes — preserving authentic *andaaz* measurements while adapting seamlessly to your dietary needs.**

Built by **Team 404** for the **AWS Winter Hackathon**.

---

## What We Are Trying to Solve

Traditional Indian and home-style recipes are passed down orally and visually — *"1 katori dal, thoda sa haldi, namak swaad anusaar, cook until oil separates."* Existing recipe extractors either flatten those cues into fabricated gram weights or hallucinate missing steps, leaving cooks unsure what was actually in the original dish versus what the AI guessed.

**Andaaz Se** solves this with a **Two-Layer Recipe Architecture**:

1. **Layer 1 — Honest Original (*As Filmed*):** Captures strictly what the creator said or demonstrated, preserves authentic *andaaz* measurements (`katori`, `mutthi`, `pinch`, `swaad anusaar`), flags uncertain quantities for user confirmation, and explicitly lists `missing_or_unclear_details` (e.g., omitted flame level or salt amount) instead of guessing.
2. **Layer 2 — *My Touch* (Personalized Adaptation):** Adapts Layer 1 safely for your kitchen—handling **Vegan, Vegetarian, Dairy-Free, Nut-Free, Gluten-Free, Low-Sugar, Jain (No Onion/Garlic)**, custom allergies, spice/oil/salt levels, serving scaling, and pantry swaps—while logging every single substitution in a transparent **What Changed** diff.
3. **Interactive Cook-Along Mode:** Step-by-step checkable instructions with auto-detected countdown timers, sensory visual cues, and a live **"What if?" Cook-Along Chef Assistant** for mid-cook troubleshooting.

---

## Tech Stack

| Layer | Technology | Purpose |
| :--- | :--- | :--- |
| **Frontend UI** | **Streamlit** (`>=1.40.0`), custom CSS/HTML theme | 4-step guided workflow, editable ingredient confidence badges, Cook-Along timers, Markdown/JSON export |
| **Agentic AI & Orchestration** | **Strands Agents SDK** (`strands-agents>=0.1.0`), **Pydantic v2** (`>=2.9.0`) | Structured multi-layer extraction (`RecipeResponse`), Layer 2 adaptation (`AdaptedRecipe`), and mid-cook Q&A |
| **Foundation Models** | **Amazon Bedrock** (`apac.amazon.nova-lite-v1:0` with automatic `apac.amazon.nova-pro-v1:0` fallback) | Non-streaming `Converse` tool-use inference (`ap-south-1`) with bounded `max_tokens` |
| **Audio Transcription** | **Groq Whisper** (`whisper-large-v3` via `groq`) & **Amazon Transcribe** | Multilingual speech-to-text across `en-IN`, `hi-IN`, `te-IN`, `ta-IN`, `ml-IN` |
| **Storage & Persistence** | **Amazon S3** (`boto3`, `botocore[crt]`) + Local JSON/Media Store | Persist finalized recipes, edit-in-place updates, and kitchen reference photos (`.local_storage/` or S3) |
| **Configuration & Testing** | **Python 3.13**, `python-dotenv`, `pytest`, Streamlit `AppTest` | Environment-driven Mock vs. Live switching and automated unit + UI contract tests |

---

## How It Works (Architecture & Pipeline)

```mermaid
flowchart LR
    UI["Streamlit Frontend<br/>frontend/app.py"] --> Adapter["Backend Adapter & Schema Bridge<br/>frontend/backend_adapter.py"]

    Adapter -->|"1. Transcribe Audio"| Audio["Audio Pipeline<br/>audio_pipeline.py<br/>(Groq Whisper / AWS Transcribe / Mock)"]
    Adapter -->|"2. Extract L1 + Adapt L2 + Q&A"| Agent["Strands Recipe Agent<br/>src/recipe_agent.py + src/schemas.py<br/>(Amazon Bedrock Nova / Mock)"]
    Adapter -->|"3. Validate & Persist"| Storage["Storage Bridge<br/>storage.py -> recipe_storage.py + visual_evidence.py<br/>(Local .local_storage / Amazon S3)"]
```

### End-to-End Workflow
1. **Screen 1 — Audio & Visual Context:** Upload or record cooking audio (`mp3`, `mp4`, `wav`, `m4a`, `flac`, `ogg`, `amr`, `webm`), optionally attach kitchen reference photos/notes (stored via `visual_evidence.py`), and optionally pre-set *My Touch* preferences.
2. **Screen 2 — Transcript Review:** `audio_pipeline.py` transcribes the recording (`groq`, `aws`, or `mock` mode). The user can review and edit the transcript before extraction.
3. **Screen 3 — Structured Extraction & Confidence Review:** `src/recipe_agent.py` runs a Strands `Agent` backed by `BedrockModel` (`streaming=False`, `max_tokens=3000`, with automatic `nova-pro` fallback on `ToolUse` stream errors) and validates output against Pydantic schemas (`src/schemas.py`). Uncertain *andaaz* quantities are highlighted (`_has_uncertain_term` in `recipe_storage.py`) so the user can confirm, edit, or remove items.
4. **Screen 4 — Two-Layer View, Cook-Along & Save:**
   - Toggle freely between **Layer 1: Original (As Filmed)** and **Layer 2: My Touch (Adapted)** without losing the original recipe.
   - Follow steps with live countdown timers and visual cue chips, ask mid-cook troubleshooting questions (`ask_cooking_assistant`), export Markdown/JSON, or save to local storage / Amazon S3 (`storage.py`).
   - Supports **Mock Mode** (`use_mock=True` / `LLM_PROVIDER=mock`) for offline demos and **Live Backend Mode** (`use_mock=False` / `ANDAAZ_USE_MOCK=false`) for full Groq + Bedrock + S3 execution.

---

## Repository Structure

```text
Team404_AndaazSe/
├── frontend/
│   ├── app.py                   # Streamlit 4-screen UI & Cook-Along interface
│   ├── backend_adapter.py       # Bridge + schema converter connecting UI to backend modules
│   ├── mock_backend.py          # Offline mock responses for UI testing/demos
│   ├── recipe_utils.py          # Deterministic My Touch rules, scaling, timers, Markdown/JSON export
│   ├── ui_theme.py              # Botanical theme styling & countdown timer components
│   ├── .streamlit/config.toml   # Streamlit color/theme configuration
│   └── tests/test_app_ui.py     # Streamlit AppTest & schema-bridge test suite
├── src/
│   ├── recipe_agent.py          # Strands Agent + BedrockModel (generate, adapt, cook-along Q&A)
│   └── schemas.py               # Pydantic v2 models (RecipeResponse, OriginalRecipe, AdaptedRecipe, UserPreferences)
├── tests/
│   ├── test_recipe_agent.py     # Unit tests for Strands agent, schemas, and Bedrock/mock flows
│   └── test_storage.py          # Unit tests for local storage, visual evidence, and validation
├── audio_pipeline.py            # Audio validation + Groq Whisper / Amazon Transcribe pipeline
├── recipe_storage.py            # Recipe CRUD, validation warnings, and S3/local persistence
├── visual_evidence.py           # Kitchen reference photo + note storage (S3/local)
├── storage.py                   # Unified storage bridge used by frontend/backend_adapter.py
├── STORAGE_API.md               # Storage & visual evidence API reference
├── requirements.txt             # Full project dependencies
└── .env.example                 # Template for environment variables
```

---

## Quick Start (Local Setup)

### 1. Create a virtual environment & install dependencies
```powershell
cd Team404_AndaazSe
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 2. Configure environment variables
Copy `.env.example` to `.env` and fill in your values (never commit `.env`):

```env
# Frontend default mode ("true" = Mock Mode on startup, "false" = Live Backend on startup)
ANDAAZ_USE_MOCK=false
ANDAAZ_LIVE_STORAGE=true

# LLM / Strands Agent (set LLM_PROVIDER=mock for offline testing without AWS)
LLM_PROVIDER=bedrock
AWS_REGION=ap-south-1
BEDROCK_MODEL_ID=apac.amazon.nova-lite-v1:0
BEDROCK_MAX_TOKENS=3000

# AWS Credentials (or omit keys and set AWS_PROFILE / IAM Role)
AWS_ACCESS_KEY_ID=your_aws_access_key
AWS_SECRET_ACCESS_KEY=your_aws_secret_key

# Audio Transcription ("groq" | "aws" | "mock")
AUDIO_PIPELINE_PROVIDER=groq
GROQ_API_KEY=your_groq_api_key

# Storage ("true" = .local_storage/, "false" = Amazon S3)
USE_LOCAL_STORAGE=true
S3_BUCKET_NAME=your_bucket_name
```

> **Required IAM permissions for Live AWS Mode:** `bedrock:InvokeModel`, `bedrock:InvokeModelWithResponseStream`, S3 access (`s3:PutObject`, `s3:GetObject`, `s3:ListBucket`, `s3:DeleteObject`) on your bucket, and `transcribe:*` if using `AUDIO_PIPELINE_PROVIDER=aws`.

### 3. Run the application
```powershell
.\.venv\Scripts\python.exe -m streamlit run frontend\app.py
```
Open **http://localhost:8501** in your browser. Use the sidebar toggle to switch between **Mock Mode** and **Live Backend**.

---

## Running Tests

Run the full backend and frontend test suite (`27` tests):

```powershell
.\.venv\Scripts\python.exe -m pytest tests frontend/tests -v
```

---

## Deployment Notes

- **Streamlit Community Cloud:** Point the app to `frontend/app.py` (which uses root `requirements.txt`) and add your `.env` keys in **App Settings → Secrets** with `USE_LOCAL_STORAGE = "false"` so recipes persist to Amazon S3.
- **AWS EC2 / App Runner / ECS:** Install from root `requirements.txt`, attach an IAM Role with Bedrock + S3 permissions (no static AWS keys needed), set `USE_LOCAL_STORAGE=false` and `ANDAAZ_USE_MOCK=false`, and launch:
  ```bash
  streamlit run frontend/app.py --server.port 8501 --server.address 0.0.0.0 --server.headless true
  ```
