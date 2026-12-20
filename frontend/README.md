# Andaaz Se — Streamlit Frontend

User-facing web application for **Andaaz Se**: turn spoken home-style cooking instructions and optional kitchen photos/visual notes into structured, shareable recipes with editable estimated (*andaaz se*) quantities.

## Project Files
- `app.py` — Streamlit UI (`Home`, `Create Recipe`, `Recipe Result`, audio/photo inputs, processing status, transcript preview, editable uncertain quantities, copy/download, and save).
- `backend_adapter.py` — Integration bridge for the 3 backend contracts (`transcribe_audio`, `generate_recipe`, `save_recipe`). **Edit this file** when connecting teammates' real modules.
- `mock_backend.py` — Temporary mock functions used until teammates' AWS/agent modules are ready.
- `recipe_utils.py` — Helper functions for applying quantity edits and exporting Markdown/JSON.
- `tests/test_app_ui.py` — Automated Streamlit UI (`AppTest`) and contract tests.
- `MANUAL_TEST_CHECKLIST.md` — Manual verification checklist.

## Quick Start (Run Guide)

1. Activate the virtual environment (or create one if setting up fresh):
   ```bash
   source .venv/bin/activate
   ```
   *(Fresh setup: `python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`)*

2. Start the Streamlit app:
   ```bash
   streamlit run app.py
   ```
   Open the local URL shown in your terminal (usually `http://localhost:8501`).

3. Run the automated UI & contract tests:
   ```bash
   PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 pytest -v tests/test_app_ui.py
   ```
   *(Using `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1` prevents global plugins like ROS2 `launch_testing` on `PYTHONPATH` from interfering with `.venv`.)*

## Integrating Teammates' Real Backend Modules

You do **not** need to rewrite any AWS or agent code in `app.py`. When teammates deliver their Python modules implementing:
- `transcribe_audio(file) -> transcript result`
- `generate_recipe(transcript, visual_notes) -> recipe dictionary`
- `save_recipe(recipe, source_info) -> saved reference`

Follow these two steps:
1. Place teammates' module(s) in the project (e.g. `backend/__init__.py` or `backend/transcription.py`, `backend/recipe_generator.py`, `backend/storage.py`), or update `candidate_modules` in `_load_real_backend()` inside `backend_adapter.py`.
2. Switch off **Use Mock Backend** in the app's sidebar (or run with `ANDAAZ_USE_MOCK=false streamlit run app.py`).
