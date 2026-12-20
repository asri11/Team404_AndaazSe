"""Andaaz Se — Streamlit Frontend Application.

This module owns ONLY the user-facing Streamlit interface.
All backend work (audio transcription, recipe generation, and saving) flows
through `backend_adapter.py`, preserving mock and live AWS/agent modules.
"""

from __future__ import annotations

from dataclasses import dataclass
import html
import io

import streamlit as st

import backend_adapter
import recipe_utils
import ui_theme


SIDEBAR_PAGES = [
    "Home",
    "Create Recipe",
    "My Recipes / Recipe Results",
    "About",
]

PAGE_LABELS = {
    "Home": "🏡  Home",
    "Create Recipe": "🎙️  Create Recipe",
    "My Recipes / Recipe Results": "📖  My Recipes / Recipe Results",
    "About": "🌿  About",
}

SAMPLE_AUDIO_OPTIONS = {
    "None (upload or record your own)": None,
    "Sample 1: Home-Style Dal Tadka (dal_tadka_sample.wav)": "dal_tadka_sample.wav",
    "Sample 2: Adrak Elaichi Masala Chai (masala_chai_sample.wav)": "masala_chai_sample.wav",
}

LAYER_ORIGINAL = "Layer 1: Original (As Filmed)"
LAYER_ADAPTED = "Layer 2: My Touch (Adapted)"


@dataclass
class AudioPayload:
    """Reusable file-like audio container preserved across workflow steps."""

    name: str
    content: bytes = b"sample-audio-bytes"

    def getvalue(self) -> bytes:
        return self.content

    def read(self) -> bytes:
        return self.content


@dataclass
class PhotoPayload:
    """Lightweight photo container preserved across workflow steps."""

    name: str
    content: bytes

    def getvalue(self) -> bytes:
        return self.content


def init_session_state() -> None:
    """Initialize all keys used across Streamlit reruns."""
    defaults = {
        "current_page": "Home",
        "workflow_step": 1,
        "use_mock_backend": backend_adapter.DEFAULT_USE_MOCK,
        "sample_audio_label": "None (upload or record your own)",
        "active_audio_payload": None,
        "audio_source_name": None,
        "visual_notes_value": "",
        "uploaded_photos": [],
        "transcript_result": None,
        "edited_transcript": "",
        "base_recipe": None,
        "quantity_edits": {},
        "removed_ingredients": set(),
        "saved_reference": None,
        "saved_recipes_history": [],
        "last_error": None,
        "my_touch_prefs": recipe_utils.default_my_touch_prefs(),
        "active_recipe_layer": LAYER_ORIGINAL,
        "cook_along_checked": {},
        "troubleshoot_history": [],
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def navigate_to(page: str, step: int | None = None) -> None:
    """Callback helper to switch sidebar page (and optionally workflow step) safely."""
    if page in SIDEBAR_PAGES:
        st.session_state.current_page = page
    if step in {1, 2, 3, 4}:
        st.session_state.workflow_step = step


def set_workflow_step(step: int) -> None:
    """Callback helper to move between workflow steps safely."""
    if step in {1, 2, 3, 4}:
        st.session_state.workflow_step = step


def reset_quantity_widget_state() -> None:
    """Clear stored quantity edits, removals, and dynamic widget keys."""
    st.session_state.quantity_edits = {}
    st.session_state.removed_ingredients = set()
    for key in list(st.session_state.keys()):
        if key.startswith(("qty_input_", "unit_input_")):
            del st.session_state[key]


def reset_cook_along_state() -> None:
    """Clear checked steps and cook-along checkbox widget keys."""
    st.session_state.cook_along_checked = {}
    for key in list(st.session_state.keys()):
        if key.startswith("cook_check_"):
            del st.session_state[key]


def _sync_cook_step(idx: int) -> None:
    """Callback so progress bar and reset button update on the very same click."""
    st.session_state.cook_along_checked[idx] = bool(st.session_state.get(f"cook_check_{idx}", False))


def reset_my_touch_prefs() -> None:
    """Reset Layer 2 ('My Touch') kitchen preferences and clear synced widget keys."""
    st.session_state.my_touch_prefs = recipe_utils.default_my_touch_prefs()
    for key in list(st.session_state.keys()):
        if key.startswith("mytouch_"):
            del st.session_state[key]


def clear_recipe_workspace() -> None:
    """Reset the active workflow so the user can start a fresh recipe."""
    st.session_state.workflow_step = 1
    st.session_state.active_audio_payload = None
    st.session_state.audio_source_name = None
    st.session_state.sample_audio_label = "None (upload or record your own)"
    st.session_state.visual_notes_value = ""
    st.session_state.uploaded_photos = []
    st.session_state.transcript_result = None
    st.session_state.edited_transcript = ""
    st.session_state.base_recipe = None
    reset_quantity_widget_state()
    reset_cook_along_state()
    st.session_state.troubleshoot_history = []
    st.session_state.active_recipe_layer = LAYER_ORIGINAL
    st.session_state.saved_reference = None
    st.session_state.last_error = None
    st.session_state.pop("transcript_editor_box", None)
    st.session_state.pop("visual_notes_input", None)
    st.session_state.pop("recipe_layer_toggle", None)


def _get_completed_steps() -> set[int]:
    """Compute which workflow steps already have completed outputs."""
    done: set[int] = set()
    if st.session_state.transcript_result is not None:
        done.add(1)
        done.add(2)
    if st.session_state.base_recipe is not None:
        done.add(3)
    if st.session_state.saved_reference is not None:
        done.add(4)
    return done


def _get_visual_notes_payload() -> dict:
    """Build the visual_notes dictionary expected by generate_recipe()."""
    photos = [
        PhotoPayload(name=p["name"], content=p["bytes"])
        for p in (st.session_state.uploaded_photos or [])
    ]
    return {
        "text": st.session_state.visual_notes_value,
        "images": photos,
    }


def _get_final_recipe() -> dict | None:
    """Return the active Layer 1 recipe with all user edits and removals applied."""
    if st.session_state.base_recipe is None:
        return None
    return recipe_utils.apply_quantity_edits(
        st.session_state.base_recipe,
        st.session_state.quantity_edits,
        removed_indices=st.session_state.removed_ingredients,
    )


def _sync_pref_from_widget(widget_key: str, field: str) -> None:
    """Callback to persist a My Touch preference widget update into session state."""
    prefs = dict(st.session_state.my_touch_prefs)
    prefs[field] = st.session_state[widget_key]
    st.session_state.my_touch_prefs = prefs
    # Clear sibling screen widget keys for the same field so all screens stay synced.
    suffix = widget_key.split("_", 2)[-1] if widget_key.count("_") >= 2 else ""
    if suffix:
        for other_key in list(st.session_state.keys()):
            if (
                other_key.startswith("mytouch_")
                and other_key != widget_key
                and other_key.endswith(f"_{suffix}")
            ):
                del st.session_state[other_key]


def render_my_touch_preferences_panel(
    key_prefix: str,
    base_servings: str | None = None,
    switch_to_adapted_hint: bool = False,
) -> None:
    """Reusable 'My Touch' preferences inputs (usable before or after generation)."""
    prefs = dict(st.session_state.my_touch_prefs)
    active_pills = recipe_utils.summarize_preferences(prefs)

    if active_pills:
        pills_html = "".join(
            f'<span class="as-pref-pill">{html.escape(p)}</span>'
            for p in active_pills
        )
        st.markdown(f"<div style='margin-bottom:0.55rem;'>{pills_html}</div>", unsafe_allow_html=True)

    p_col1, p_col2 = st.columns(2)
    with p_col1:
        k_diet = f"mytouch_{key_prefix}_diet"
        diet_val = st.multiselect(
            "Dietary Tags",
            options=recipe_utils.DIETARY_TAG_OPTIONS,
            default=prefs.get("dietary_tags", []),
            key=k_diet,
            on_change=_sync_pref_from_widget,
            args=(k_diet, "dietary_tags"),
            placeholder="e.g., Vegan, Dairy-Free, Nut-Free",
        )
    with p_col2:
        k_alg = f"mytouch_{key_prefix}_allergies"
        alg_val = st.multiselect(
            "Allergies / Avoid",
            options=recipe_utils.ALLERGY_OPTIONS,
            default=prefs.get("allergies", []),
            key=k_alg,
            on_change=_sync_pref_from_widget,
            args=(k_alg, "allergies"),
            placeholder="Select any allergens to swap/flag",
        )

    t_col1, t_col2, t_col3, t_col4 = st.columns(4)
    with t_col1:
        k_spice = f"mytouch_{key_prefix}_spice"
        cur_spice = prefs.get("spice_level", "As Filmed")
        spice_idx = (
            recipe_utils.SPICE_LEVEL_OPTIONS.index(cur_spice)
            if cur_spice in recipe_utils.SPICE_LEVEL_OPTIONS
            else 0
        )
        spice_val = st.selectbox(
            "Spice Level",
            options=recipe_utils.SPICE_LEVEL_OPTIONS,
            index=spice_idx,
            key=k_spice,
            on_change=_sync_pref_from_widget,
            args=(k_spice, "spice_level"),
        )
    with t_col2:
        k_oil = f"mytouch_{key_prefix}_oil"
        cur_oil = prefs.get("oil_level", "As Filmed")
        oil_idx = (
            recipe_utils.OIL_LEVEL_OPTIONS.index(cur_oil)
            if cur_oil in recipe_utils.OIL_LEVEL_OPTIONS
            else 0
        )
        oil_val = st.selectbox(
            "Oil / Ghee",
            options=recipe_utils.OIL_LEVEL_OPTIONS,
            index=oil_idx,
            key=k_oil,
            on_change=_sync_pref_from_widget,
            args=(k_oil, "oil_level"),
        )
    with t_col3:
        k_salt = f"mytouch_{key_prefix}_salt"
        cur_salt = prefs.get("salt_level", "As Filmed")
        salt_idx = (
            recipe_utils.SALT_LEVEL_OPTIONS.index(cur_salt)
            if cur_salt in recipe_utils.SALT_LEVEL_OPTIONS
            else 0
        )
        salt_val = st.selectbox(
            "Salt Level",
            options=recipe_utils.SALT_LEVEL_OPTIONS,
            index=salt_idx,
            key=k_salt,
            on_change=_sync_pref_from_widget,
            args=(k_salt, "salt_level"),
        )
    with t_col4:
        k_srv = f"mytouch_{key_prefix}_servings"
        srv_help = "Set 0 to keep original servings."
        if base_servings:
            srv_help = f"Original: {base_servings}. Set 0 to keep original."
        srv_val = st.number_input(
            "Target Servings",
            min_value=0,
            max_value=24,
            value=int(prefs.get("target_servings") or 0),
            step=1,
            help=srv_help,
            key=k_srv,
            on_change=_sync_pref_from_widget,
            args=(k_srv, "target_servings"),
        )

    sub_col1, sub_col2 = st.columns(2)
    with sub_col1:
        k_other = f"mytouch_{key_prefix}_alg_other"
        other_val = st.text_input(
            "Other Ingredients to Avoid (optional)",
            value=str(prefs.get("allergy_other") or ""),
            placeholder="e.g., mustard, cilantro, sesame",
            key=k_other,
            on_change=_sync_pref_from_widget,
            args=(k_other, "allergy_other"),
        )
    with sub_col2:
        k_pantry = f"mytouch_{key_prefix}_pantry"
        pantry_val = st.text_input(
            "Available Pantry Substitutes (optional)",
            value=str(prefs.get("pantry_substitutes") or ""),
            placeholder="e.g., ghee -> olive oil, sugar -> jaggery, no garlic",
            key=k_pantry,
            on_change=_sync_pref_from_widget,
            args=(k_pantry, "pantry_substitutes"),
        )

    # Ensure session state stays in sync even on programmatic AppTest runs
    st.session_state.my_touch_prefs = {
        "dietary_tags": list(diet_val),
        "allergies": list(alg_val),
        "allergy_other": other_val,
        "spice_level": spice_val,
        "oil_level": oil_val,
        "salt_level": salt_val,
        "target_servings": int(srv_val),
        "pantry_substitutes": pantry_val,
    }

    r_col1, r_col2 = st.columns([2.2, 1])
    with r_col1:
        if switch_to_adapted_hint:
            st.caption(
                "These preferences are saved for **Layer 2 · My Touch** — "
                "your original **Layer 1 (As Filmed)** recipe is never overwritten."
            )
    with r_col2:
        if recipe_utils.has_active_preferences(st.session_state.my_touch_prefs):
            st.button(
                "Reset Preferences",
                key=f"reset_prefs_{key_prefix}",
                on_click=reset_my_touch_prefs,
                width="stretch",
            )


def render_sidebar() -> None:
    """Render the Sage & Cream sidebar with brand identity and navigation."""
    with st.sidebar:
        ui_theme.render_brand_header()
        st.divider()

        st.radio(
            "Navigation",
            options=SIDEBAR_PAGES,
            format_func=lambda p: PAGE_LABELS[p],
            key="current_page",
            label_visibility="collapsed",
        )

        st.divider()
        st.caption("BACKEND CONNECTION")
        real_available = backend_adapter.real_backend_available()
        st.toggle(
            "Use Mock Backend",
            key="use_mock_backend",
            help=(
                "Keep ON while testing locally without AWS. "
                "Turn OFF when teammates' backend modules are wired in."
            ),
        )

        if st.session_state.use_mock_backend:
            st.info("Mock Mode active (safe local test responses).")
        elif real_available:
            st.success("Connected to Live Backend modules.")
        else:
            st.warning(
                "Live Backend is selected, but teammates' modules were not found. "
                "Check `backend_adapter.py` or turn Mock Mode back ON."
            )

        if st.session_state.transcript_result or st.session_state.base_recipe:
            st.divider()
            if st.session_state.base_recipe:
                st.caption(
                    f"Active recipe: **{st.session_state.base_recipe.get('title', 'Untitled')}**"
                )
            st.button(
                "Start New Recipe",
                on_click=clear_recipe_workspace,
                width="stretch",
                key="sidebar_reset_btn",
            )


def render_home_page() -> None:
    """Render the Home page introducing Andaaz Se as a digital cookbook assistant."""
    st.markdown(
        (
            '<div class="as-hero-panel">'
            '<div class="as-eyebrow">Digital Cookbook &amp; Voice Recipe Assistant</div>'
            '<h1 style="margin: 0 0 0.65rem 0; font-size: 2.35rem;">'
            "Preserve family recipes spoken from the heart"
            "</h1>"
            '<p style="font-size: 1.06rem; line-height: 1.7; max-width: 720px; margin-bottom: 0;">'
            "<strong>Andaaz Se</strong> turns spoken cooking instructions — a <em>katori</em> of dal, "
            "a <em>mutthi</em> of coriander, or salt <em>to taste</em> — into clear, structured "
            "recipes you can refine, save, and share without losing traditional cues."
            "</p>"
            "</div>"
        ),
        unsafe_allow_html=True,
    )

    cta_col1, cta_col2, _ = st.columns([1.2, 1.2, 1.6])
    with cta_col1:
        st.button(
            "Create a Recipe",
            type="primary",
            width="stretch",
            on_click=navigate_to,
            args=("Create Recipe", 1),
            key="home_start_btn",
        )
    with cta_col2:
        st.button(
            "About Andaaz Se",
            width="stretch",
            on_click=navigate_to,
            args=("About", None),
            key="home_about_btn",
        )

    ui_theme.render_botanical_divider("Four Guided Steps")

    step_cols = st.columns(4)
    cards = [
        ("1. Upload Audio", "Upload a voice note, record from your mic, or set optional My Touch kitchen preferences."),
        ("2. Transcript", "Inspect language, confidence, and duration, and edit any misheard words."),
        ("3. Review Ingredients", "Verify estimated andaaz measurements with color-coded confidence badges."),
        ("4. Two-Layer & Cook-Along", "Toggle Original vs. My Touch, follow checkable steps with timers, and ask What-If questions."),
    ]
    for col, (title, desc) in zip(step_cols, cards):
        with col:
            with st.container(border=True):
                st.markdown(f"**{title}**")
                st.caption(desc)


def render_screen_1_upload_audio() -> None:
    """Screen 1: Audio Upload Workspace + Secondary Optional Visual Context."""
    st.title("Create a Recipe")
    st.caption(
        "Upload a spoken cooking recording or record one directly. "
        "Add optional kitchen photos or utensil notes to help refine quantities."
    )

    # --- Primary Visual Focus: Upload Audio Card ---
    with st.container(border=True):
        st.subheader("Upload Audio")
        st.caption("Drag and drop a voice note below, record live, or select a sample clip.")

        uploaded_audio = st.file_uploader(
            "Drop your audio file here",
            type=["wav", "mp3", "m4a", "ogg", "flac"],
            help="Supported formats: WAV, MP3, M4A, OGG, FLAC • Max 200 MB per file",
            key="audio_file_uploader",
        )
        st.caption("Supported formats: **WAV, MP3, M4A, OGG, FLAC** • Up to **200 MB** per file.")

        rec_col, sample_col = st.columns(2)
        with rec_col:
            recorded_audio = st.audio_input(
                "Record Audio (microphone)",
                key="audio_mic_input",
            )
        with sample_col:
            sample_label = st.selectbox(
                "Built-in Sample Audio",
                options=list(SAMPLE_AUDIO_OPTIONS.keys()),
                key="sample_audio_label",
                help="Select a built-in sample clip to test transcription through the backend.",
            )

        # Persist active audio payload across step switches
        if uploaded_audio is not None:
            st.session_state.active_audio_payload = AudioPayload(
                name=uploaded_audio.name,
                content=uploaded_audio.getvalue(),
            )
            st.session_state.audio_source_name = uploaded_audio.name
            source_kind = "Uploaded file"
        elif recorded_audio is not None:
            st.session_state.active_audio_payload = AudioPayload(
                name=getattr(recorded_audio, "name", "recorded_audio.wav"),
                content=recorded_audio.getvalue(),
            )
            st.session_state.audio_source_name = st.session_state.active_audio_payload.name
            source_kind = "Microphone recording"
        elif SAMPLE_AUDIO_OPTIONS.get(sample_label):
            sample_name = SAMPLE_AUDIO_OPTIONS[sample_label]
            st.session_state.active_audio_payload = AudioPayload(name=sample_name)
            st.session_state.audio_source_name = sample_name
            source_kind = "Built-in sample"
        else:
            # Keep previously loaded audio if user navigated back unless cleared
            source_kind = "Selected audio" if st.session_state.active_audio_payload else None

        active_audio = st.session_state.active_audio_payload
        if active_audio is None:
            st.info(
                "No audio selected yet. Drop an audio file above, record a clip, "
                "or pick a built-in sample to continue."
            )
        else:
            st.success(f"{source_kind} ready: **{active_audio.name}**")
            if active_audio.content != b"sample-audio-bytes":
                st.audio(io.BytesIO(active_audio.content))

    # --- Visually Secondary: Optional Photos & Visual Notes ---
    st.markdown("#### Optional Context")
    opt_col1, opt_col2 = st.columns(2)

    with opt_col1:
        with st.container(border=True):
            st.markdown("**Reference Photo Upload (Optional)**")
            st.caption("Attach photos of katoris, spoons, or ingredients for visual context.")
            uploaded_images = st.file_uploader(
                "Upload reference photos",
                type=["png", "jpg", "jpeg", "webp"],
                accept_multiple_files=True,
                key="visual_photo_uploader",
                label_visibility="collapsed",
            )
            if uploaded_images:
                st.session_state.uploaded_photos = [
                    {"name": img.name, "bytes": img.getvalue()}
                    for img in uploaded_images
                ]

            if st.session_state.uploaded_photos:
                preview_cols = st.columns(min(len(st.session_state.uploaded_photos), 3))
                for idx, photo in enumerate(st.session_state.uploaded_photos):
                    with preview_cols[idx % 3]:
                        st.image(
                            photo["bytes"],
                            caption=photo["name"],
                            width="stretch",
                        )
            else:
                st.caption("No photos attached.")

    with opt_col2:
        with st.container(border=True):
            st.markdown("**Visual Measurement Notes (Optional)**")
            st.caption("Clarify local utensils or hand cues mentioned in your audio.")
            notes_val = st.text_area(
                "Visual measurement notes",
                value=st.session_state.visual_notes_value,
                key="visual_notes_input",
                height=130,
                label_visibility="collapsed",
                placeholder=(
                    "Example: Medium steel katori (~150 ml) used for dal; "
                    "one pinch of hing with 3 fingers."
                ),
            )
            st.session_state.visual_notes_value = notes_val

    # --- Optional "My Touch" Kitchen Preferences (Before Generation) ---
    pref_pills_s1 = recipe_utils.summarize_preferences(st.session_state.my_touch_prefs)
    pref_label_s1 = (
        f"✨ My Touch Kitchen Preferences (Optional — {len(pref_pills_s1)} active)"
        if pref_pills_s1
        else "✨ My Touch Kitchen Preferences (Optional — allergies, spice, diet, servings)"
    )
    with st.expander(pref_label_s1, expanded=False):
        render_my_touch_preferences_panel(key_prefix="s1", switch_to_adapted_hint=True)

    # --- Action Footer ---
    action_col, nav_col = st.columns([1.4, 1])
    with action_col:
        if st.button(
            "Process Audio",
            type="primary",
            width="stretch",
            key="process_audio_btn",
        ):
            st.session_state.last_error = None
            active_audio = st.session_state.active_audio_payload
            if active_audio is None:
                st.warning(
                    "Please upload an audio file, record audio, or choose a built-in sample first."
                )
            else:
                with st.status("Transcribing cooking audio...", expanded=True) as status:
                    try:
                        st.write("Sending audio to transcription service...")
                        transcript_res = backend_adapter.transcribe_audio(
                            active_audio,
                            use_mock=st.session_state.use_mock_backend,
                        )
                        st.session_state.transcript_result = transcript_res
                        st.session_state.edited_transcript = transcript_res["text"]
                        st.session_state.pop("transcript_editor_box", None)
                        st.session_state.base_recipe = None
                        reset_quantity_widget_state()
                        st.session_state.saved_reference = None
                        status.update(
                            label="Transcription complete!",
                            state="complete",
                            expanded=False,
                        )
                        st.session_state.workflow_step = 2
                        st.rerun()
                    except Exception as exc:  # noqa: BLE001
                        status.update(
                            label="Transcription failed",
                            state="error",
                            expanded=True,
                        )
                        st.session_state.last_error = str(exc)

    with nav_col:
        if st.session_state.transcript_result is not None:
            st.button(
                "Go to Transcript Preview →",
                width="stretch",
                on_click=set_workflow_step,
                args=(2,),
                key="step1_to_step2_btn",
            )

    if st.session_state.last_error:
        st.error(
            f"Could not process audio: {st.session_state.last_error}\n\n"
            "Check your audio input or backend mode in the sidebar and try again."
        )


def render_screen_2_transcript() -> None:
    """Screen 2: Transcript Preview with metric cards and transcript editing."""
    st.title("Transcript Preview")
    st.caption(
        "Review the transcribed audio, fix any misheard ingredients or cues, "
        "then generate your structured recipe."
    )

    transcript_data = st.session_state.transcript_result
    if transcript_data is None:
        with st.container(border=True):
            st.info(
                "No transcript available yet. Start by uploading or selecting an audio clip."
            )
            st.button(
                "← Go to Upload Audio",
                type="primary",
                on_click=set_workflow_step,
                args=(1,),
                key="empty_step2_back_btn",
            )
        return

    # --- Three Separate Info Cards ---
    if st.session_state.use_mock_backend:
        st.info(
            "**Mock Mode is ON** — Speech-to-text is currently simulated with a sample "
            "recipe transcript instead of transcribing your actual voice. Connect your "
            "teammates' AWS/backend modules in `backend_adapter.py` and turn off "
            "**Use Mock Backend** in the sidebar to transcribe real audio."
        )

    c1, c2, c3 = st.columns(3)
    with c1:
        ui_theme.render_info_card(
            "Language",
            str(transcript_data.get("language") or "Unknown"),
        )
    with c2:
        confidence = transcript_data.get("confidence")
        conf_str = (
            f"{confidence * 100:.0f}%"
            if isinstance(confidence, (int, float))
            else "N/A"
        )
        ui_theme.render_info_card("Transcription Confidence", conf_str)
    with c3:
        duration = transcript_data.get("duration_seconds")
        dur_str = f"{duration}s" if duration is not None else "N/A"
        ui_theme.render_info_card("Audio Duration", dur_str)

    # --- Large Editable Transcript Card ---
    with st.container(border=True):
        st.subheader("Edit Transcript")
        st.caption(
            "Read through the spoken instructions below. You can edit any words directly "
            "before generating the recipe."
        )
        edited_text = st.text_area(
            "Transcript text",
            value=st.session_state.edited_transcript,
            height=220,
            key="transcript_editor_box",
            label_visibility="collapsed",
        )
        st.session_state.edited_transcript = edited_text

    # --- Optional "My Touch" Preferences right before generating ---
    pref_pills_s2 = recipe_utils.summarize_preferences(st.session_state.my_touch_prefs)
    pref_label_s2 = (
        f"✨ My Touch Preferences ({len(pref_pills_s2)} active — editable anytime)"
        if pref_pills_s2
        else "✨ Set My Touch Preferences before generating (Optional)"
    )
    with st.expander(pref_label_s2, expanded=False):
        render_my_touch_preferences_panel(key_prefix="s2", switch_to_adapted_hint=True)

    # --- Actions ---
    b_back, b_regen, b_gen = st.columns([1, 1.2, 1.4])
    with b_back:
        st.button(
            "← Back to Audio",
            width="stretch",
            on_click=set_workflow_step,
            args=(1,),
            key="step2_back_btn",
        )

    with b_regen:
        if st.button(
            "Regenerate Transcript",
            width="stretch",
            key="regen_transcript_btn",
        ):
            st.session_state.last_error = None
            audio_obj = st.session_state.active_audio_payload
            if audio_obj is None:
                st.warning("Original audio is unavailable. Please re-upload audio in Step 1.")
            else:
                try:
                    with st.spinner("Re-transcribing audio..."):
                        transcript_res = backend_adapter.transcribe_audio(
                            audio_obj,
                            use_mock=st.session_state.use_mock_backend,
                        )
                    st.session_state.transcript_result = transcript_res
                    st.session_state.edited_transcript = transcript_res["text"]
                    st.session_state.pop("transcript_editor_box", None)
                    st.rerun()
                except Exception as exc:  # noqa: BLE001
                    st.session_state.last_error = str(exc)

    with b_gen:
        if st.button(
            "Generate Recipe",
            type="primary",
            width="stretch",
            key="generate_recipe_btn",
        ):
            st.session_state.last_error = None
            with st.status("Crafting structured recipe...", expanded=True) as status:
                try:
                    st.write("Extracting ingredients, measurements, and cooking steps...")
                    recipe_res = backend_adapter.generate_recipe(
                        st.session_state.edited_transcript,
                        _get_visual_notes_payload(),
                        use_mock=st.session_state.use_mock_backend,
                    )
                    st.session_state.base_recipe = recipe_res
                    reset_quantity_widget_state()
                    reset_cook_along_state()
                    st.session_state.troubleshoot_history = []
                    st.session_state.saved_reference = None
                    status.update(
                        label="Recipe structured! Ready to review ingredients.",
                        state="complete",
                        expanded=False,
                    )
                    st.session_state.workflow_step = 3
                    st.rerun()
                except Exception as exc:  # noqa: BLE001
                    status.update(
                        label="Recipe generation failed",
                        state="error",
                        expanded=True,
                    )
                    st.session_state.last_error = str(exc)

    if st.session_state.last_error:
        st.error(f"Something went wrong: {st.session_state.last_error}")


def render_screen_3_review_ingredients() -> None:
    """Screen 3: Ingredient Review with editable table, badges & row removal."""
    st.title("Review & Edit Quantities")
    st.caption(
        "We extracted every ingredient from your spoken instructions. Confirm estimated "
        "measurements, update units, or remove items before building your cookbook card."
    )

    base_recipe = st.session_state.base_recipe
    if base_recipe is None:
        with st.container(border=True):
            st.info(
                "No ingredients extracted yet. Generate a recipe from your transcript first."
            )
            st.button(
                "← Go to Transcript Preview",
                type="primary",
                on_click=set_workflow_step,
                args=(2,),
                key="empty_step3_back_btn",
            )
        return

    ingredients = base_recipe.get("ingredients") or []
    removed = st.session_state.removed_ingredients

    # Count badges across active ingredients
    counts = {"confirmed": 0, "estimated": 0, "needs_confirmation": 0}
    for idx, item in enumerate(ingredients):
        if idx in removed:
            continue
        edit = st.session_state.quantity_edits.get(idx, {})
        preview_item = {
            **item,
            "quantity": edit.get("quantity", item.get("quantity", "")),
            "unit": edit.get("unit", item.get("unit", "")),
            "edited_by_user": (
                edit.get("quantity", item.get("quantity", "")).strip()
                != str(item.get("quantity", "")).strip()
                or edit.get("unit", item.get("unit", "")).strip()
                != str(item.get("unit", "")).strip()
            ),
        }
        status_key, _ = recipe_utils.get_ingredient_confidence_status(preview_item)
        counts[status_key] += 1

    s1, s2, s3 = st.columns(3)
    with s1:
        ui_theme.render_info_card("Confirmed", str(counts["confirmed"]))
    with s2:
        ui_theme.render_info_card("Estimated", str(counts["estimated"]))
    with s3:
        ui_theme.render_info_card("Needs Confirmation", str(counts["needs_confirmation"]))

    with st.container(border=True):
        filter_col, reset_col = st.columns([2, 1])
        with filter_col:
            only_uncertain = st.checkbox(
                "Show only uncertain / estimated measurements",
                value=False,
                key="filter_uncertain_checkbox",
            )
        with reset_col:
            if st.button(
                "Reset Original Quantities",
                width="stretch",
                key="reset_qty_btn",
            ):
                reset_quantity_widget_state()
                st.rerun()

        # Table header
        h_cols = st.columns([2.3, 1.0, 1.4, 1.25, 0.7])
        h_cols[0].markdown('<div class="as-table-head">Ingredient</div>', unsafe_allow_html=True)
        h_cols[1].markdown('<div class="as-table-head">Quantity</div>', unsafe_allow_html=True)
        h_cols[2].markdown('<div class="as-table-head">Unit / Measurement</div>', unsafe_allow_html=True)
        h_cols[3].markdown('<div class="as-table-head">Confidence</div>', unsafe_allow_html=True)
        h_cols[4].markdown('<div class="as-table-head">Action</div>', unsafe_allow_html=True)

        shown_rows = 0
        for idx, item in enumerate(ingredients):
            if idx in removed:
                continue

            existing_edit = st.session_state.quantity_edits.get(idx, {})
            default_qty = existing_edit.get("quantity", item.get("quantity", ""))
            default_unit = existing_edit.get("unit", item.get("unit", ""))

            preview_item = {
                **item,
                "quantity": default_qty,
                "unit": default_unit,
                "edited_by_user": (
                    str(default_qty).strip() != str(item.get("quantity", "")).strip()
                    or str(default_unit).strip() != str(item.get("unit", "")).strip()
                ),
            }
            status_key, status_label = recipe_utils.get_ingredient_confidence_status(preview_item)

            if only_uncertain and status_key == "confirmed":
                continue

            shown_rows += 1
            r_cols = st.columns([2.3, 1.0, 1.4, 1.25, 0.7], vertical_alignment="center")

            with r_cols[0]:
                st.markdown(f"**{item['name']}**")
                meta_parts = []
                if item.get("original_phrase"):
                    meta_parts.append(f"Heard: *\"{item['original_phrase']}\"*")
                if item.get("note"):
                    meta_parts.append(item["note"])
                if meta_parts:
                    st.caption(" — ".join(meta_parts))

            with r_cols[1]:
                new_qty = st.text_input(
                    f"Quantity ({item['name']})",
                    value=default_qty,
                    key=f"qty_input_{idx}",
                    label_visibility="collapsed",
                    placeholder="Qty",
                )

            with r_cols[2]:
                new_unit = st.text_input(
                    f"Unit ({item['name']})",
                    value=default_unit,
                    key=f"unit_input_{idx}",
                    label_visibility="collapsed",
                    placeholder="Unit",
                )

            st.session_state.quantity_edits[idx] = {
                "quantity": new_qty,
                "unit": new_unit,
            }

            # Re-evaluate badge live after user edits
            live_item = {
                **item,
                "quantity": new_qty,
                "unit": new_unit,
                "edited_by_user": (
                    new_qty.strip() != str(item.get("quantity", "")).strip()
                    or new_unit.strip() != str(item.get("unit", "")).strip()
                ),
            }
            live_key, live_label = recipe_utils.get_ingredient_confidence_status(live_item)

            with r_cols[3]:
                st.markdown(
                    ui_theme.render_confidence_badge(live_key, live_label),
                    unsafe_allow_html=True,
                )

            with r_cols[4]:
                if st.button(
                    "Remove",
                    key=f"remove_ing_{idx}",
                    help=f"Remove {item['name']} from this recipe",
                ):
                    st.session_state.removed_ingredients.add(idx)
                    st.rerun()

        if shown_rows == 0:
            st.info(
                "No ingredients match the current filter. Uncheck the filter or click "
                "**Reset Original Quantities** to restore removed items."
            )

    if removed:
        st.caption(
            f"{len(removed)} ingredient(s) removed. Click **Reset Original Quantities** above to restore."
        )

    nav_l, nav_r = st.columns([1, 1.5])
    with nav_l:
        st.button(
            "← Back to Transcript",
            width="stretch",
            on_click=set_workflow_step,
            args=(2,),
            key="step3_back_btn",
        )
    with nav_r:
        st.button(
            "Continue to Recipe →",
            type="primary",
            width="stretch",
            on_click=set_workflow_step,
            args=(4,),
            key="continue_recipe_btn",
        )


def _render_honest_flags_card(recipe: dict) -> None:
    """Render Layer 1 card explicitly flagging missing or unclear details."""
    flagged = recipe_utils.collect_unclear_items(recipe)
    if not flagged:
        return
    items_html = "".join(
        f"<li style='margin-bottom:0.32rem;line-height:1.55;'>{html.escape(str(msg))}</li>"
        for msg in flagged
    )
    st.markdown(
        (
            '<div class="as-unclear-card">'
            '<div class="as-unclear-title">⚠️ Flagged Missing / Unclear Details (Not Guessed)</div>'
            '<div style="font-size:0.86rem;color:#6E4D1F;margin-bottom:0.45rem;">'
            "Honest Original mode keeps authentic <em>andaaz</em> cues and highlights what "
            "the audio/notes did not specify instead of inventing values:"
            "</div>"
            f'<ul style="margin:0;padding-left:1.25rem;color:#5C4018;">{items_html}</ul>'
            "</div>"
        ),
        unsafe_allow_html=True,
    )


def _render_layer_diff_card(changelog: list[dict]) -> None:
    """Render a transparent Layer 1 → Layer 2 diff list of what changed."""
    with st.container(border=True):
        st.subheader("What Changed from Original (Layer 1)")
        if not changelog:
            st.info(
                "No automatic swaps yet — set allergies, dietary tags, spice/oil/salt "
                "preferences, target servings, or pantry substitutes above to adapt this recipe."
            )
            return

        st.caption(f"{len(changelog)} adaptation(s) applied from the creator's original recipe.")
        rows = []
        for ch in changelog:
            cat = html.escape(str(ch.get("category", "Adjusted")))
            ing = html.escape(str(ch.get("ingredient", "Ingredient")))
            frm = html.escape(str(ch.get("from", "")))
            to = html.escape(str(ch.get("to", "")))
            reason = html.escape(str(ch.get("reason", "")))
            rows.append(
                '<div class="as-diff-row">'
                f'<div><span class="as-diff-cat">{cat}</span><strong>{ing}</strong>'
                f'<div style="font-size:0.8rem;color:#536559;margin-top:0.12rem;">{reason}</div></div>'
                f'<div style="text-align:right;"><span class="as-diff-from">{frm}</span> '
                f'<span style="color:#536559;">→</span> '
                f'<span class="as-diff-to">{to}</span></div>'
                "</div>"
            )
        st.markdown("".join(rows), unsafe_allow_html=True)


def _handle_troubleshoot_question(question: str, active_recipe: dict, layer_label: str) -> None:
    """Invoke the troubleshooting assistant and record Q&A history."""
    cleaned = question.strip()
    if not cleaned:
        return
    answer, used_live = backend_adapter.ask_cooking_assistant(
        cleaned,
        active_recipe,
        preferences=st.session_state.my_touch_prefs,
        use_mock=st.session_state.use_mock_backend,
    )
    st.session_state.troubleshoot_history.append(
        {
            "question": cleaned,
            "answer": answer,
            "layer": layer_label,
            "source": "Live Assistant" if used_live else "Kitchen Helper",
        }
    )


def _render_cook_along_and_qa(active_recipe: dict, layer_label: str) -> None:
    """Render Step-by-Step Interactive Cook-Along Mode + 'What if?' Troubleshoot Q&A."""
    ui_theme.render_botanical_divider("Interactive Cook-Along Mode")

    steps = active_recipe.get("steps") or []
    with st.container(border=True):
        head_l, head_r = st.columns([2.2, 1], vertical_alignment="center")
        with head_l:
            st.subheader("Step-by-Step Cook-Along")
            st.caption(
                f"Following **{layer_label}**. Check off each step as you go and use built-in timers for visual cues."
            )
        with head_r:
            if any(st.session_state.cook_along_checked.values()):
                st.button(
                    "Reset Checkmarks",
                    key="reset_cook_checks_btn",
                    on_click=reset_cook_along_state,
                    width="stretch",
                )

        if not steps:
            st.info("No cooking steps available for Cook-Along mode.")
        else:
            completed_count = sum(
                1 for idx in range(len(steps)) if st.session_state.cook_along_checked.get(idx, False)
            )
            progress = completed_count / len(steps)
            st.progress(progress, text=f"Progress: {completed_count} of {len(steps)} steps completed")
            if completed_count == len(steps):
                st.success("All steps completed! Your dish is ready to serve.")

            for idx, step in enumerate(steps):
                step_text = str(step)
                timers = recipe_utils.extract_step_timers(step_text)
                visual_cues = recipe_utils.extract_visual_cues(step_text)
                prev_checked = bool(st.session_state.cook_along_checked.get(idx, False))

                with st.container(border=True):
                    c_chk, c_body = st.columns([0.12, 0.88], vertical_alignment="top")
                    with c_chk:
                        is_done = st.checkbox(
                            f"Done step {idx + 1}",
                            value=prev_checked,
                            key=f"cook_check_{idx}",
                            on_change=_sync_cook_step,
                            args=(idx,),
                            label_visibility="collapsed",
                        )
                        st.session_state.cook_along_checked[idx] = is_done

                    with c_body:
                        text_cls = "as-step-done-text" if is_done else ""
                        st.markdown(
                            f'<div class="{text_cls}" style="line-height:1.58;margin-bottom:0.3rem;">'
                            f'<strong>Step {idx + 1}.</strong> {html.escape(step_text)}</div>',
                            unsafe_allow_html=True,
                        )

                        # Visual cues without explicit numeric durations still surface clearly
                        if visual_cues and not timers:
                            chips = "".join(
                                f'<span class="as-cue-chip">👀 Visual cue: {html.escape(c)}</span>'
                                for c in visual_cues
                            )
                            st.markdown(chips, unsafe_allow_html=True)

                        # Built-in live countdown timers detected from step text
                        if timers:
                            for t_idx, t_info in enumerate(timers):
                                ui_theme.render_inline_timer(
                                    seconds=t_info["seconds"],
                                    label=t_info["label"],
                                    cue=t_info.get("cue", ""),
                                    timer_id=f"step_{idx}_{t_idx}",
                                )
                        else:
                            with st.expander("Add a quick kitchen timer for this step", expanded=False):
                                tm_col1, tm_col2 = st.columns([1, 2], vertical_alignment="center")
                                with tm_col1:
                                    custom_mins = st.number_input(
                                        "Minutes",
                                        min_value=1,
                                        max_value=120,
                                        value=2,
                                        step=1,
                                        key=f"custom_timer_min_{idx}",
                                    )
                                with tm_col2:
                                    ui_theme.render_inline_timer(
                                        seconds=int(custom_mins) * 60,
                                        label=f"{int(custom_mins)} min timer",
                                        cue=visual_cues[0] if visual_cues else f"Step {idx + 1}",
                                        timer_id=f"custom_{idx}",
                                    )

    # --- "What if?" / Troubleshoot Q&A Box ---
    with st.container(border=True):
        q_head_l, q_head_r = st.columns([2.2, 1], vertical_alignment="center")
        with q_head_l:
            st.subheader("“What if?” / Troubleshoot Kitchen Helper")
            st.caption(
                "Ask a quick mid-cook question — watery gravy, salt rescue, substitutions, or scaling servings."
            )
        with q_head_r:
            if st.session_state.troubleshoot_history:
                if st.button("Clear Q&A", key="clear_qa_btn", width="stretch"):
                    st.session_state.troubleshoot_history = []
                    st.rerun()

        # Quick one-click mid-cook scenario prompts
        quick_prompts = [
            ("Too watery / thin?", "My gravy or dal got too watery, how do I fix it?"),
            ("Scale to 5 servings", "Can I scale this recipe from 2 to 5 servings?"),
            ("Too salty — fix?", "It tastes too salty, how do I rescue it?"),
            ("Quick substitute?", "What if I don't have ghee or dairy milk?"),
        ]
        qp_cols = st.columns(len(quick_prompts))
        for i, (label, prompt_text) in enumerate(quick_prompts):
            with qp_cols[i]:
                if st.button(label, key=f"quick_qa_btn_{i}", width="stretch"):
                    _handle_troubleshoot_question(prompt_text, active_recipe, layer_label)
                    st.rerun()

        qa_in_col, qa_btn_col = st.columns([3.2, 1], vertical_alignment="bottom")
        with qa_in_col:
            user_question = st.text_input(
                "Ask a mid-cook question",
                placeholder="e.g., My gravy got too watery, how do I fix it? Or: can I scale this from 2 to 5 servings?",
                key="troubleshoot_question_input",
            )
        with qa_btn_col:
            if st.button(
                "Ask Helper",
                type="primary",
                key="ask_troubleshoot_btn",
                width="stretch",
            ):
                if user_question.strip():
                    _handle_troubleshoot_question(user_question, active_recipe, layer_label)
                    st.rerun()
                else:
                    st.warning("Type a quick cooking question or click one of the prompts above.")

        history = st.session_state.troubleshoot_history
        if history:
            for entry in reversed(history):
                q_html = html.escape(str(entry.get("question", "")))
                meta_html = html.escape(
                    f"{entry.get('source', 'Kitchen Helper')} · {entry.get('layer', layer_label)}"
                )
                st.markdown(f'<div class="as-qa-q">Q: {q_html}</div>', unsafe_allow_html=True)
                st.markdown(
                    f'<div class="as-qa-meta">{meta_html}</div>',
                    unsafe_allow_html=True,
                )
                with st.container():
                    st.markdown(entry.get("answer", ""))
                st.divider()
        else:
            st.caption("No mid-cook questions asked yet. Click a quick prompt above or type your own.")


def render_screen_4_final_recipe() -> None:
    """Screen 4: Two-Layer Digital Cookbook Recipe Card, Cook-Along Mode & Export."""
    original_recipe = _get_final_recipe()
    if original_recipe is None:
        st.title("Final Recipe")
        with st.container(border=True):
            st.info(
                "No recipe ready yet. Create a recipe from an audio recording to view "
                "your formatted cookbook page."
            )
            st.button(
                "Create a Recipe",
                type="primary",
                on_click=navigate_to,
                args=("Create Recipe", 1),
                key="empty_step4_create_btn",
            )
        return

    # --- Layer 1 <-> Layer 2 Clean Toggle Switch ---
    layer_options = [LAYER_ORIGINAL, LAYER_ADAPTED]
    default_layer = (
        st.session_state.active_recipe_layer
        if st.session_state.active_recipe_layer in layer_options
        else LAYER_ORIGINAL
    )
    selected_layer = st.radio(
        "Recipe View Layer",
        options=layer_options,
        index=layer_options.index(default_layer),
        horizontal=True,
        key="recipe_layer_toggle",
        label_visibility="collapsed",
    )
    st.session_state.active_recipe_layer = selected_layer
    is_adapted_view = selected_layer == LAYER_ADAPTED

    # Build Layer 2 dynamically from Layer 1 + current My Touch preferences
    adapted_recipe, changelog = backend_adapter.adapt_recipe(
        original_recipe,
        preferences=st.session_state.my_touch_prefs,
        use_mock=st.session_state.use_mock_backend,
    )
    active_recipe = adapted_recipe if is_adapted_view else original_recipe

    # --- Layer Context Banner ---
    if is_adapted_view:
        n_changes = len(changelog)
        badge_txt = f"{n_changes} change{'s' if n_changes != 1 else ''}" if n_changes else "Customize below"
        st.markdown(
            (
                '<div class="as-layer-banner as-layer-banner-adapted">'
                '<div><span class="as-layer-pill as-layer-pill-adapted">Layer 2 · My Touch</span> '
                'Adapted for your kitchen while keeping the creator’s original safely intact.</div>'
                f'<span class="as-badge as-badge-confirmed">{html.escape(badge_txt)}</span>'
                "</div>"
            ),
            unsafe_allow_html=True,
        )

        # Inline My Touch customization panel (auto-open when no preferences set yet)
        has_prefs = recipe_utils.has_active_preferences(st.session_state.my_touch_prefs)
        with st.expander(
            "✨ Customize My Touch Preferences (allergies, dietary tags, spice/oil/salt, servings, pantry)",
            expanded=not has_prefs,
        ):
            render_my_touch_preferences_panel(
                key_prefix="s4",
                base_servings=str(original_recipe.get("servings", "")),
                switch_to_adapted_hint=False,
            )

        # Recompute live if preferences changed inside the expander above
        adapted_recipe, changelog = backend_adapter.adapt_recipe(
            original_recipe,
            preferences=st.session_state.my_touch_prefs,
            use_mock=st.session_state.use_mock_backend,
        )
        active_recipe = adapted_recipe
    else:
        flagged_count = len(recipe_utils.collect_unclear_items(original_recipe))
        flag_note = f"{flagged_count} flagged item{'s' if flagged_count != 1 else ''}" if flagged_count else "All cues clear"
        st.markdown(
            (
                '<div class="as-layer-banner as-layer-banner-original">'
                '<div><span class="as-layer-pill as-layer-pill-original">Layer 1 · As Filmed</span> '
                'Honest original recipe from transcript &amp; visual notes — authentic '
                '<em>andaaz</em> measurements preserved.</div>'
                f'<span class="as-badge as-badge-estimated">{html.escape(flag_note)}</span>'
                "</div>"
            ),
            unsafe_allow_html=True,
        )

    # --- Cookbook Hero Header ---
    title_html = html.escape(active_recipe.get("title") or "Untitled Recipe")
    desc_html = html.escape(active_recipe.get("description") or "")
    eyebrow_text = (
        "Andaaz Se · Layer 2 My Touch Adapted Recipe"
        if is_adapted_view
        else "Andaaz Se · Layer 1 Honest Original (As Filmed)"
    )
    active_pills_html = ""
    if is_adapted_view:
        pills = active_recipe.get("active_preferences") or []
        if pills:
            active_pills_html = (
                "<div style='margin-top:0.65rem;'>"
                + "".join(f'<span class="as-pref-pill">{html.escape(p)}</span>' for p in pills)
                + "</div>"
            )
    st.markdown(
        (
            '<div class="as-cookbook-hero">'
            f'<div class="as-eyebrow">{html.escape(eyebrow_text)}</div>'
            f'<h1 class="as-recipe-title">{title_html}</h1>'
            f'<p class="as-recipe-desc">{desc_html}</p>'
            f"{active_pills_html}"
            "</div>"
        ),
        unsafe_allow_html=True,
    )

    # --- Layer 2 Diff Card (What Changed from Layer 1) ---
    if is_adapted_view:
        _render_layer_diff_card(changelog)

    # --- Large Recipe Image (when available) ---
    photos = st.session_state.uploaded_photos or []
    if photos:
        with st.container(border=True):
            st.image(
                photos[0]["bytes"],
                caption=f"Reference photo: {photos[0]['name']}",
                width="stretch",
            )
            if len(photos) > 1:
                extra_cols = st.columns(min(len(photos) - 1, 4))
                for idx, extra in enumerate(photos[1:]):
                    with extra_cols[idx % 4]:
                        st.image(extra["bytes"], caption=extra["name"], width="stretch")

    # --- Servings, Prep Time, Cook Time ---
    m1, m2, m3 = st.columns(3)
    with m1:
        ui_theme.render_info_card("Servings", str(active_recipe.get("servings", "Not specified")))
    with m2:
        ui_theme.render_info_card("Preparation Time", str(active_recipe.get("prep_time", "Not specified")))
    with m3:
        ui_theme.render_info_card("Cooking Time", str(active_recipe.get("cook_time", "Not specified")))

    # --- Layer 1 Honesty Flag Card (missing / unclear steps not guessed) ---
    if not is_adapted_view:
        _render_honest_flags_card(original_recipe)

    # --- Two-Column Cookbook Layout ---
    left_col, right_col = st.columns([1.0, 1.45], gap="large")

    with left_col:
        with st.container(border=True):
            st.subheader("Ingredients")
            ingredients = active_recipe.get("ingredients") or []
            if not ingredients:
                st.caption("No ingredients listed.")
            else:
                rows_html = []
                for item in ingredients:
                    qty = str(item.get("quantity", "")).strip()
                    unit = str(item.get("unit", "")).strip()
                    measure = " ".join(p for p in (qty, unit) if p) or "to taste"
                    name = html.escape(str(item.get("name", "")))
                    status_key, status_label = recipe_utils.get_ingredient_confidence_status(item)
                    badge = (
                        f' <span class="as-badge as-badge-{status_key}" '
                        f'style="font-size:0.68rem;padding:0.12rem 0.45rem;">{html.escape(status_label)}</span>'
                    )
                    adapted_tag = ""
                    if is_adapted_view and item.get("adapted_tag"):
                        adapted_tag = (
                            f'<span class="as-adapted-tag">{html.escape(str(item["adapted_tag"]))}</span>'
                        )
                    andaaz_html = ""
                    if not is_adapted_view and item.get("original_phrase"):
                        andaaz_html = (
                            f'<div class="as-andaaz-note">As filmed: “{html.escape(str(item["original_phrase"]))}”</div>'
                        )
                    elif is_adapted_view and item.get("note") and item.get("adapted_tag"):
                        andaaz_html = (
                            f'<div class="as-andaaz-note">{html.escape(str(item["note"]))}</div>'
                        )
                    rows_html.append(
                        f'<div class="as-ingredient-row">'
                        f'<span><strong>{name}</strong>{badge}{adapted_tag}{andaaz_html}</span>'
                        f'<span style="color:#234B35;font-weight:600;text-align:right;">{html.escape(measure)}</span>'
                        f"</div>"
                    )
                st.markdown("".join(rows_html), unsafe_allow_html=True)

    with right_col:
        with st.container(border=True):
            st.subheader("Cooking Instructions")
            steps = active_recipe.get("steps") or []
            if not steps:
                st.caption("No cooking steps listed.")
            else:
                steps_html = []
                for idx, step in enumerate(steps, start=1):
                    steps_html.append(
                        f'<div class="as-step-item">'
                        f'<span class="as-step-circle">{idx}</span>'
                        f'<div style="line-height:1.65;">{html.escape(str(step))}</div>'
                        f"</div>"
                    )
                st.markdown("".join(steps_html), unsafe_allow_html=True)

    # --- Cooking Tips & Notes Card ---
    tips = active_recipe.get("tips") or []
    if tips:
        tips_list = "".join(
            f"<li style='margin-bottom:0.35rem;line-height:1.6;'>{html.escape(str(tip))}</li>"
            for tip in tips
        )
        st.markdown(
            (
                '<div class="as-tips-card">'
                '<div class="as-tips-title">Cooking Tips &amp; Kitchen Notes</div>'
                f'<ul style="margin:0;padding-left:1.25rem;">{tips_list}</ul>'
                "</div>"
            ),
            unsafe_allow_html=True,
        )

    # --- Step-by-Step Cook-Along Mode + "What if?" Troubleshoot Q&A ---
    _render_cook_along_and_qa(active_recipe, selected_layer)

    st.write("")

    # --- Export & Save Actions (exports active layer; preserves 2 download buttons) ---
    with st.container(border=True):
        st.subheader("Save & Share")
        st.caption(f"Exporting: **{selected_layer}**")
        markdown_text = recipe_utils.recipe_to_markdown(active_recipe)
        json_text = recipe_utils.recipe_to_json(active_recipe)
        suffix = "my-touch" if is_adapted_view else "original"
        slug = f"{recipe_utils.safe_filename_slug(active_recipe.get('title', 'recipe'))}-{suffix}"

        d1, d2, s1 = st.columns(3)
        with d1:
            st.download_button(
                "Download Markdown",
                data=markdown_text,
                file_name=f"{slug}.md",
                mime="text/markdown",
                width="stretch",
                key="download_md_btn",
            )
        with d2:
            st.download_button(
                "Download JSON",
                data=json_text,
                file_name=f"{slug}.json",
                mime="application/json",
                width="stretch",
                key="download_json_btn",
            )
        with s1:
            if st.button(
                "Save Recipe",
                type="primary",
                width="stretch",
                key="save_recipe_btn",
            ):
                source_info = {
                    "audio_filename": st.session_state.audio_source_name or "unknown",
                    "visual_notes_text": st.session_state.visual_notes_value,
                    "image_filenames": [p["name"] for p in photos],
                    "layer": selected_layer,
                    "my_touch_prefs": st.session_state.my_touch_prefs if is_adapted_view else None,
                }
                try:
                    with st.spinner("Saving recipe..."):
                        saved_ref = backend_adapter.save_recipe(
                            active_recipe,
                            source_info,
                            use_mock=st.session_state.use_mock_backend,
                        )
                    st.session_state.saved_reference = saved_ref
                    st.session_state.saved_recipes_history.append(
                        {
                            "title": f"{active_recipe.get('title')} ({'My Touch' if is_adapted_view else 'Original'})",
                            "reference_id": saved_ref.get("reference_id"),
                            "saved_at": saved_ref.get("saved_at", ""),
                        }
                    )
                except Exception as exc:  # noqa: BLE001
                    st.error(f"Could not save recipe: {exc}")

        if st.session_state.saved_reference:
            ref = st.session_state.saved_reference
            st.success(
                f"{ref.get('message', 'Recipe saved!')} "
                f"(Reference ID: `{ref.get('reference_id')}`)"
            )

        with st.expander("Copyable Markdown Text", expanded=False):
            st.caption("Use the copy icon in the top-right corner of the code block below.")
            st.code(markdown_text, language="markdown")

    back_col, _ = st.columns([1, 2])
    with back_col:
        st.button(
            "← Back to Review Ingredients",
            width="stretch",
            on_click=navigate_to,
            args=("Create Recipe", 3),
            key="step4_back_btn",
        )


def render_create_recipe_workflow() -> None:
    """Route between the 4 guided screens of the recipe creation workflow."""
    step = st.session_state.workflow_step
    if step == 1:
        render_screen_1_upload_audio()
    elif step == 2:
        render_screen_2_transcript()
    elif step == 3:
        render_screen_3_review_ingredients()
    else:
        render_screen_4_final_recipe()


def render_my_recipes_page() -> None:
    """Render My Recipes / Recipe Results page."""
    render_screen_4_final_recipe()

    history = st.session_state.saved_recipes_history
    if history:
        ui_theme.render_botanical_divider("Saved in This Session")
        with st.container(border=True):
            for entry in reversed(history):
                st.markdown(
                    f"- **{entry['title']}** — Reference ID: `{entry['reference_id']}`"
                    + (f" ({entry['saved_at']})" if entry.get("saved_at") else "")
                )


def render_about_page() -> None:
    """Render the About page."""
    st.title("About Andaaz Se")
    with st.container(border=True):
        st.markdown(
            """
            ### Cook by feel, save with precision.

            Traditional home recipes are rarely measured in strict grams or millilitres —
            they live in spoken cues like *ek katori*, *a mutthi of dhaniya*, or
            *namak swaad anusaar*. **Andaaz Se** bridges conversational family wisdom
            and clean, repeatable digital cookbooks.

            **How the frontend connects to the backend:**
            1. `transcribe_audio(file)` converts spoken cooking clips into editable text.
            2. `generate_recipe(transcript, visual_notes)` structures ingredients,
               uncertain quantities, steps, and kitchen tips.
            3. `save_recipe(recipe, source_info)` persists your confirmed recipe and
               returns a saved reference ID.
            """
        )


def main() -> None:
    st.set_page_config(
        page_title="Andaaz Se — Digital Cookbook & Recipe Assistant",
        page_icon="🌿",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    ui_theme.inject_theme_css()
    init_session_state()
    render_sidebar()

    page = st.session_state.current_page
    if page == "My Recipes / Recipe Results":
        active_step = 4 if st.session_state.base_recipe else st.session_state.workflow_step
    elif page == "Create Recipe":
        active_step = st.session_state.workflow_step
    else:
        active_step = st.session_state.workflow_step

    ui_theme.render_step_progress(
        current_step=active_step,
        completed_steps=_get_completed_steps(),
    )

    if page == "Home":
        render_home_page()
    elif page == "Create Recipe":
        render_create_recipe_workflow()
    elif page == "My Recipes / Recipe Results":
        render_my_recipes_page()
    elif page == "About":
        render_about_page()


if __name__ == "__main__":
    main()
