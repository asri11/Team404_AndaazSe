"""Custom Sage Green & Cream design system and reusable UI components for Andaaz Se."""

from __future__ import annotations

import html

import streamlit as st
import streamlit.components.v1 as components


PALETTE = {
    "primary": "#234B35",
    "secondary": "#8FAF8C",
    "accent": "#D6E8D3",
    "background": "#F8F6EA",
    "card": "#FFFDF8",
    "highlight": "#C6A36A",
    "text": "#26352B",
    "muted_text": "#536559",
}

BOTANICAL_SVG = (
    '<svg width="34" height="34" viewBox="0 0 36 36" fill="none" '
    'xmlns="http://www.w3.org/2000/svg" aria-hidden="true">'
    '<circle cx="18" cy="18" r="17" fill="#D6E8D3" stroke="#8FAF8C" stroke-width="1.2"/>'
    '<path d="M18 27C18 20.5 18 14.5 18 9" stroke="#234B35" stroke-width="1.6" stroke-linecap="round"/>'
    '<path d="M18 21.5C14.2 21.2 11.4 18.6 11.2 14.8C14.8 14.9 17.5 17.4 18 21.5Z" '
    'fill="#8FAF8C" stroke="#234B35" stroke-width="1.2" stroke-linejoin="round"/>'
    '<path d="M18 16.5C21.8 16.2 24.6 13.6 24.8 9.8C21.2 9.9 18.5 12.4 18 16.5Z" '
    'fill="#234B35" fill-opacity="0.85" stroke="#234B35" stroke-width="1.2" stroke-linejoin="round"/>'
    '<circle cx="18" cy="8.5" r="1.4" fill="#C6A36A"/>'
    "</svg>"
)


def inject_theme_css() -> None:
    """Inject custom CSS implementing the Sage Green + Cream cookbook theme."""
    st.markdown(
        """<style>
@import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,500;9..144,600;9..144,700&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap');

        :root {
            --as-primary: #234B35;
            --as-secondary: #8FAF8C;
            --as-accent: #D6E8D3;
            --as-bg: #F8F6EA;
            --as-card: #FFFDF8;
            --as-gold: #C6A36A;
            --as-text: #26352B;
            --as-muted: #536559;
        }

        html, body, [data-testid="stAppViewContainer"], .stApp {
            background-color: var(--as-bg) !important;
            color: var(--as-text) !important;
            font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
        }

        [data-testid="stHeader"] {
            background-color: rgba(248, 246, 234, 0.9) !important;
            backdrop-filter: blur(8px);
        }

        .block-container {
            max-width: 1120px;
            padding-top: 2rem;
            padding-bottom: 3.5rem;
        }

        h1, h2, h3, .as-serif {
            font-family: 'Fraunces', Georgia, 'Times New Roman', serif !important;
            color: var(--as-primary) !important;
            letter-spacing: -0.01em;
        }

        p, li, label, span, div {
            color: var(--as-text);
        }

        /* Sidebar styling */
        [data-testid="stSidebar"] {
            background: linear-gradient(180deg, #F3F2E5 0%, #EDF1E4 100%) !important;
            border-right: 1px solid rgba(143, 175, 140, 0.35);
        }

        [data-testid="stSidebar"] [data-testid="stRadio"] > div {
            gap: 0.35rem;
        }

        [data-testid="stSidebar"] [data-testid="stRadio"] label {
            background-color: transparent;
            border-radius: 10px;
            padding: 0.45rem 0.7rem;
            transition: background-color 0.15s ease, transform 0.12s ease;
            font-weight: 500;
        }

        [data-testid="stSidebar"] [data-testid="stRadio"] label:hover {
            background-color: rgba(214, 232, 211, 0.55);
        }

        [data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) {
            background-color: var(--as-accent) !important;
            border-left: 3px solid var(--as-primary);
            font-weight: 600;
        }

        /* Card containers (st.container(border=True)) */
        [data-testid="stVerticalBlockBorderWrapper"] {
            background-color: var(--as-card) !important;
            border: 1px solid rgba(143, 175, 140, 0.28) !important;
            border-radius: 16px !important;
            box-shadow: 0 6px 20px rgba(35, 75, 53, 0.05) !important;
            padding: 1.15rem 1.35rem !important;
        }

        /* Buttons */
        .stButton > button, .stDownloadButton > button {
            border-radius: 10px !important;
            font-weight: 600 !important;
            padding: 0.55rem 1.1rem !important;
            transition: all 0.16s ease !important;
        }

        .stButton > button[kind="primary"] {
            background-color: var(--as-primary) !important;
            border: 1px solid var(--as-primary) !important;
            color: #FFFDF8 !important;
            box-shadow: 0 4px 12px rgba(35, 75, 53, 0.18) !important;
        }

        .stButton > button[kind="primary"] p,
        .stButton > button[kind="primary"] span {
            color: #FFFDF8 !important;
        }

        .stButton > button[kind="primary"]:hover {
            background-color: #1B3B29 !important;
            transform: translateY(-1px);
        }

        .stButton > button[kind="secondary"],
        .stDownloadButton > button {
            background-color: var(--as-card) !important;
            border: 1px solid rgba(143, 175, 140, 0.55) !important;
            color: var(--as-primary) !important;
        }

        .stButton > button[kind="secondary"]:hover,
        .stDownloadButton > button:hover {
            background-color: var(--as-accent) !important;
            border-color: var(--as-primary) !important;
        }

        /* Drag & drop file uploader focus */
        [data-testid="stFileUploaderDropzone"] {
            background-color: #FAF9F0 !important;
            border: 2px dashed var(--as-secondary) !important;
            border-radius: 14px !important;
            padding: 1.5rem 1.1rem !important;
            transition: border-color 0.2s ease, background-color 0.2s ease;
        }

        [data-testid="stFileUploaderDropzone"]:hover {
            border-color: var(--as-primary) !important;
            background-color: rgba(214, 232, 211, 0.25) !important;
        }

        /* Inputs & Transcript TextArea */
        .stTextInput input, .stTextArea textarea, .stSelectbox [data-baseweb="select"] > div {
            background-color: #FFFDF8 !important;
            border: 1px solid rgba(143, 175, 140, 0.5) !important;
            border-radius: 10px !important;
            color: var(--as-text) !important;
        }

        .stTextArea textarea {
            line-height: 1.72 !important;
            padding: 0.9rem 1rem !important;
            font-size: 0.98rem !important;
        }

        .stTextInput input:focus, .stTextArea textarea:focus {
            border-color: var(--as-primary) !important;
            box-shadow: 0 0 0 2px rgba(214, 232, 211, 0.8) !important;
        }

        /* Custom components */
        .as-brand-box {
            display: flex;
            align-items: center;
            gap: 0.75rem;
            padding: 0.25rem 0 0.4rem 0;
        }

        .as-brand-title {
            font-family: 'Fraunces', Georgia, serif;
            font-size: 1.45rem;
            font-weight: 700;
            color: var(--as-primary);
            line-height: 1.1;
            margin: 0;
        }

        .as-brand-tagline {
            font-size: 0.82rem;
            color: var(--as-muted);
            margin-top: 0.18rem;
        }

        /* 4-step workflow progress indicator */
        .as-stepper {
            display: grid;
            grid-template-columns: repeat(4, minmax(0, 1fr));
            gap: 0.75rem;
            margin: 0.25rem 0 1.4rem 0;
            padding: 0.85rem 1rem;
            background-color: var(--as-card);
            border-radius: 16px;
            border: 1px solid rgba(143, 175, 140, 0.28);
            box-shadow: 0 4px 14px rgba(35, 75, 53, 0.04);
        }

        .as-step {
            display: flex;
            align-items: center;
            gap: 0.65rem;
            padding: 0.45rem 0.6rem;
            border-radius: 12px;
            background: transparent;
        }

        .as-step.is-active {
            background-color: var(--as-accent);
        }

        .as-step-num {
            width: 28px;
            height: 28px;
            border-radius: 999px;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            font-size: 0.82rem;
            font-weight: 700;
            flex-shrink: 0;
            border: 1.5px solid rgba(143, 175, 140, 0.65);
            color: var(--as-muted);
            background-color: #FAF9F0;
        }

        .as-step.is-active .as-step-num {
            background-color: var(--as-primary);
            border-color: var(--as-primary);
            color: #FFFDF8;
        }

        .as-step.is-done .as-step-num {
            background-color: var(--as-secondary);
            border-color: var(--as-secondary);
            color: #FFFDF8;
        }

        .as-step-label {
            font-size: 0.86rem;
            font-weight: 600;
            color: var(--as-muted);
            line-height: 1.25;
        }

        .as-step.is-active .as-step-label,
        .as-step.is-done .as-step-label {
            color: var(--as-primary);
        }

        .as-step-sub {
            display: block;
            font-size: 0.72rem;
            font-weight: 500;
            color: var(--as-muted);
        }

        /* Metric / Info cards */
        .as-info-card {
            background-color: var(--as-card);
            border: 1px solid rgba(143, 175, 140, 0.28);
            border-radius: 14px;
            padding: 0.9rem 1.1rem;
            box-shadow: 0 3px 12px rgba(35, 75, 53, 0.04);
            margin-bottom: 0.6rem;
        }

        .as-info-label {
            font-size: 0.75rem;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: var(--as-muted);
            font-weight: 600;
            margin-bottom: 0.25rem;
        }

        .as-info-value {
            font-family: 'Fraunces', Georgia, serif;
            font-size: 1.25rem;
            font-weight: 600;
            color: var(--as-primary);
        }

        /* Confidence badges */
        .as-badge {
            display: inline-block;
            padding: 0.22rem 0.65rem;
            border-radius: 999px;
            font-size: 0.76rem;
            font-weight: 600;
            letter-spacing: 0.01em;
            white-space: nowrap;
        }

        .as-badge-confirmed {
            background-color: #D6E8D3;
            color: #234B35;
        }

        .as-badge-estimated {
            background-color: #F6E6C9;
            color: #7D5517;
        }

        .as-badge-needs_confirmation {
            background-color: #F9DFDD;
            color: #8A2B26;
        }

        /* Table header strip */
        .as-table-head {
            font-size: 0.76rem;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: var(--as-muted);
            font-weight: 700;
            padding: 0.45rem 0.25rem;
            border-bottom: 1.5px solid rgba(143, 175, 140, 0.35);
            margin-bottom: 0.5rem;
        }

        /* Cookbook recipe header & tips */
        .as-cookbook-hero {
            background-color: var(--as-card);
            border: 1px solid rgba(143, 175, 140, 0.3);
            border-top: 4px solid var(--as-primary);
            border-radius: 18px;
            padding: 1.6rem 1.8rem;
            box-shadow: 0 8px 24px rgba(35, 75, 53, 0.06);
            margin-bottom: 1.25rem;
        }

        .as-eyebrow {
            font-size: 0.76rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.09em;
            color: var(--as-gold);
            margin-bottom: 0.35rem;
        }

        .as-recipe-title {
            font-family: 'Fraunces', Georgia, serif;
            font-size: 2.15rem;
            font-weight: 700;
            color: var(--as-primary);
            margin: 0 0 0.55rem 0;
            line-height: 1.18;
        }

        .as-recipe-desc {
            font-size: 1.03rem;
            line-height: 1.65;
            color: var(--as-muted);
            margin: 0;
        }

        .as-ingredient-row {
            display: flex;
            justify-content: space-between;
            align-items: baseline;
            gap: 0.75rem;
            padding: 0.55rem 0;
            border-bottom: 1px dashed rgba(143, 175, 140, 0.35);
        }

        .as-ingredient-row:last-child {
            border-bottom: none;
        }

        .as-step-item {
            display: flex;
            gap: 0.9rem;
            align-items: flex-start;
            padding: 0.65rem 0;
            border-bottom: 1px solid rgba(143, 175, 140, 0.18);
        }

        .as-step-item:last-child {
            border-bottom: none;
        }

        .as-step-circle {
            width: 28px;
            height: 28px;
            border-radius: 999px;
            background-color: var(--as-accent);
            color: var(--as-primary);
            font-weight: 700;
            font-size: 0.84rem;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            flex-shrink: 0;
            margin-top: 0.1rem;
        }

        .as-tips-card {
            background-color: #FAF4E6;
            border: 1px solid rgba(198, 163, 106, 0.4);
            border-left: 4px solid var(--as-gold);
            border-radius: 14px;
            padding: 1.15rem 1.35rem;
            margin-top: 1.1rem;
        }

        .as-tips-title {
            font-family: 'Fraunces', Georgia, serif;
            font-size: 1.15rem;
            font-weight: 600;
            color: var(--as-primary);
            margin-bottom: 0.55rem;
        }

        .as-hero-panel {
            background: linear-gradient(135deg, #FFFDF8 0%, #EEF4E9 100%);
            border: 1px solid rgba(143, 175, 140, 0.35);
            border-radius: 20px;
            padding: 2rem 2.1rem;
            box-shadow: 0 8px 26px rgba(35, 75, 53, 0.06);
            margin-bottom: 1.25rem;
        }

        .as-botanical-divider {
            display: flex;
            align-items: center;
            gap: 0.75rem;
            margin: 1rem 0;
            color: var(--as-gold);
            font-size: 0.8rem;
            letter-spacing: 0.08em;
            text-transform: uppercase;
        }

        .as-botanical-divider::before,
        .as-botanical-divider::after {
            content: "";
            flex: 1;
            height: 1px;
            background: linear-gradient(90deg, transparent, rgba(143, 175, 140, 0.55), transparent);
        }

        /* Two-Layer Recipe Architecture styles */
        .as-layer-banner {
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            justify-content: space-between;
            gap: 0.65rem;
            padding: 0.65rem 1rem;
            border-radius: 12px;
            margin-bottom: 0.85rem;
            font-size: 0.88rem;
            font-weight: 500;
        }

        .as-layer-banner-original {
            background-color: #F4F1E1;
            border: 1px solid rgba(198, 163, 106, 0.48);
            color: #5C461B;
        }

        .as-layer-banner-adapted {
            background-color: #E7F2E5;
            border: 1px solid rgba(35, 75, 53, 0.25);
            color: #234B35;
        }

        .as-layer-pill {
            display: inline-flex;
            align-items: center;
            gap: 0.35rem;
            padding: 0.2rem 0.65rem;
            border-radius: 999px;
            font-size: 0.72rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.05em;
        }

        .as-layer-pill-original {
            background-color: #C6A36A;
            color: #FFFDF8;
        }

        .as-layer-pill-adapted {
            background-color: #234B35;
            color: #FFFDF8;
        }

        .as-pref-pill {
            display: inline-block;
            padding: 0.2rem 0.6rem;
            margin: 0.15rem 0.28rem 0.15rem 0;
            border-radius: 999px;
            font-size: 0.75rem;
            font-weight: 600;
            background-color: #D6E8D3;
            color: #234B35;
            border: 1px solid rgba(35, 75, 53, 0.18);
        }

        .as-unclear-card {
            background-color: #FCF5EC;
            border: 1px solid rgba(188, 128, 56, 0.38);
            border-left: 4px solid #C6833A;
            border-radius: 14px;
            padding: 1rem 1.25rem;
            margin: 0.9rem 0 1rem 0;
        }

        .as-unclear-title {
            font-family: 'Fraunces', Georgia, serif;
            font-size: 1.05rem;
            font-weight: 600;
            color: #7D4A15;
            margin-bottom: 0.45rem;
        }

        .as-diff-row {
            display: flex;
            flex-wrap: wrap;
            align-items: baseline;
            justify-content: space-between;
            gap: 0.5rem;
            padding: 0.55rem 0.2rem;
            border-bottom: 1px dashed rgba(143, 175, 140, 0.4);
            font-size: 0.9rem;
        }

        .as-diff-row:last-child {
            border-bottom: none;
        }

        .as-diff-cat {
            display: inline-block;
            padding: 0.12rem 0.48rem;
            border-radius: 6px;
            font-size: 0.7rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            background-color: #EEF4E9;
            color: #234B35;
            margin-right: 0.45rem;
        }

        .as-diff-from {
            color: #8A4B45;
            text-decoration: line-through;
            font-size: 0.86rem;
        }

        .as-diff-to {
            color: #234B35;
            font-weight: 700;
            font-size: 0.88rem;
        }

        .as-adapted-tag {
            display: inline-block;
            margin-left: 0.35rem;
            padding: 0.08rem 0.42rem;
            border-radius: 999px;
            font-size: 0.66rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            background-color: #E7F2E5;
            color: #1F5B39;
            border: 1px solid rgba(31, 91, 57, 0.25);
        }

        .as-andaaz-note {
            font-size: 0.78rem;
            color: #7D5517;
            font-style: italic;
            margin-top: 0.12rem;
        }

        /* Cook-Along & Troubleshoot Q&A styles */
        .as-cue-chip {
            display: inline-block;
            padding: 0.18rem 0.6rem;
            margin: 0.2rem 0.35rem 0.2rem 0;
            border-radius: 999px;
            font-size: 0.76rem;
            font-weight: 600;
            background-color: #FAF4E6;
            color: #7D5517;
            border: 1px solid rgba(198, 163, 106, 0.45);
        }

        .as-step-done-text {
            text-decoration: line-through;
            color: var(--as-muted);
            opacity: 0.72;
        }

        .as-qa-q {
            background-color: #EEF4E9;
            border: 1px solid rgba(143, 175, 140, 0.4);
            border-radius: 12px 12px 4px 12px;
            padding: 0.65rem 0.95rem;
            margin: 0.5rem 0 0.25rem 0;
            font-weight: 600;
            color: #234B35;
        }

        .as-qa-meta {
            font-size: 0.7rem;
            color: var(--as-muted);
            text-transform: uppercase;
            letter-spacing: 0.05em;
            margin-bottom: 0.2rem;
        }

        .as-qa-a {
            background-color: #FFFDF8;
            border: 1px solid rgba(143, 175, 140, 0.35);
            border-left: 3px solid var(--as-gold);
            border-radius: 4px 12px 12px 12px;
            padding: 0.75rem 1rem;
            margin: 0.15rem 0 0.85rem 0;
            line-height: 1.58;
        }

        /* Segmented control polish */
        [data-testid="stSegmentedControl"] button {
            border-radius: 10px !important;
            font-weight: 600 !important;
        }

        @media (max-width: 768px) {
            .as-stepper {
                grid-template-columns: repeat(2, minmax(0, 1fr));
            }
            .as-recipe-title {
                font-size: 1.65rem;
            }
            .as-hero-panel, .as-cookbook-hero {
                padding: 1.25rem;
            }
        }
</style>""",
        unsafe_allow_html=True,
    )


def render_brand_header() -> None:
    """Render the Andaaz Se logo and tagline in the sidebar."""
    st.markdown(
        (
            '<div class="as-brand-box">'
            f"{BOTANICAL_SVG}"
            "<div>"
            '<div class="as-brand-title">Andaaz Se</div>'
            '<div class="as-brand-tagline">Cook by feel, save with precision.</div>'
            "</div>"
            "</div>"
        ),
        unsafe_allow_html=True,
    )


def render_step_progress(current_step: int, completed_steps: set[int]) -> None:
    """Render the 4-step workflow indicator at the top of the main content."""
    steps = [
        (1, "Upload Audio"),
        (2, "Transcript"),
        (3, "Review Ingredients"),
        (4, "Final Recipe"),
    ]
    items_html: list[str] = []
    for num, label in steps:
        if num == current_step:
            cls = "as-step is-active"
            marker = str(num)
            status_text = "Current step"
        elif num in completed_steps:
            cls = "as-step is-done"
            marker = "✓"
            status_text = "Completed"
        else:
            cls = "as-step"
            marker = str(num)
            status_text = "Upcoming"

        items_html.append(
            f'<div class="{cls}">'
            f'<span class="as-step-num">{marker}</span>'
            f'<div class="as-step-label">{html.escape(label)}'
            f'<span class="as-step-sub">{status_text}</span></div>'
            f"</div>"
        )

    st.markdown(
        f'<div class="as-stepper">{"".join(items_html)}</div>',
        unsafe_allow_html=True,
    )


def render_info_card(label: str, value: str) -> None:
    """Render a clean off-white card for metrics like Language, Confidence, Servings."""
    st.markdown(
        (
            '<div class="as-info-card">'
            f'<div class="as-info-label">{html.escape(label)}</div>'
            f'<div class="as-info-value">{html.escape(value)}</div>'
            "</div>"
        ),
        unsafe_allow_html=True,
    )


def render_confidence_badge(status_key: str, label: str) -> str:
    """Return HTML span for Green / Amber / Red confidence pill."""
    safe_key = status_key if status_key in {"confirmed", "estimated", "needs_confirmation"} else "estimated"
    return f'<span class="as-badge as-badge-{safe_key}">{html.escape(label)}</span>'


def render_botanical_divider(text: str = "Andaaz Se Kitchen") -> None:
    """Render a subtle botanical horizontal divider."""
    st.markdown(
        f'<div class="as-botanical-divider">{html.escape(text)}</div>',
        unsafe_allow_html=True,
    )


def render_inline_timer(
    seconds: int,
    label: str,
    cue: str = "",
    timer_id: str = "t0",
) -> None:
    """Render a self-contained live countdown timer (Start / Pause / Reset) with no page reruns."""
    safe_seconds = max(1, int(seconds))
    safe_label = html.escape(label)
    safe_cue = html.escape(cue)
    safe_id = "".join(c for c in timer_id if c.isalnum() or c == "_") or "t0"
    mins, secs = divmod(safe_seconds, 60)
    initial_display = f"{mins:02d}:{secs:02d}"
    cue_html = f'<span class="cue">· {safe_cue}</span>' if safe_cue else ""

    widget_html = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<style>
  * {{ box-sizing: border-box; font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif; }}
  body {{ margin: 0; padding: 0; background: transparent; }}
  .timer-pill {{
    display: flex; align-items: center; flex-wrap: wrap; gap: 8px;
    background: #FAF4E6; border: 1px solid rgba(198, 163, 106, 0.55);
    border-radius: 10px; padding: 6px 10px; color: #26352B; font-size: 13px;
  }}
  .clock {{
    font-variant-numeric: tabular-nums; font-weight: 700; font-size: 14px;
    color: #234B35; background: #FFFDF8; border: 1px solid rgba(143, 175, 140, 0.45);
    border-radius: 7px; padding: 2px 8px; min-width: 56px; text-align: center;
  }}
  .clock.done {{ background: #D6E8D3; color: #234B35; border-color: #234B35; }}
  .label {{ font-weight: 600; color: #5C461B; }}
  .cue {{ color: #7D5517; font-style: italic; font-size: 12px; }}
  .actions {{ margin-left: auto; display: flex; gap: 5px; }}
  button {{
    border: 1px solid rgba(35, 75, 53, 0.35); background: #FFFDF8; color: #234B35;
    border-radius: 7px; padding: 3px 9px; font-size: 12px; font-weight: 600;
    cursor: pointer; transition: background 0.12s ease;
  }}
  button:hover {{ background: #D6E8D3; }}
  button.primary {{ background: #234B35; color: #FFFDF8; border-color: #234B35; }}
  button.primary:hover {{ background: #1B3B29; }}
</style>
</head>
<body>
<div class="timer-pill">
  <span>⏱️</span>
  <span class="label">{safe_label}</span>
  {cue_html}
  <span id="clock_{safe_id}" class="clock">{initial_display}</span>
  <div class="actions">
    <button id="toggle_{safe_id}" class="primary" type="button">Start</button>
    <button id="reset_{safe_id}" type="button">Reset</button>
  </div>
</div>
<script>
(function() {{
  const total = {safe_seconds};
  let remaining = total;
  let interval = null;
  const clockEl = document.getElementById("clock_{safe_id}");
  const toggleBtn = document.getElementById("toggle_{safe_id}");
  const resetBtn = document.getElementById("reset_{safe_id}");

  function fmt(s) {{
    const m = Math.floor(s / 60);
    const sec = s % 60;
    return String(m).padStart(2, "0") + ":" + String(sec).padStart(2, "0");
  }}

  function render() {{
    clockEl.textContent = remaining <= 0 ? "Done!" : fmt(remaining);
    clockEl.classList.toggle("done", remaining <= 0);
  }}

  toggleBtn.addEventListener("click", function() {{
    if (interval) {{
      clearInterval(interval);
      interval = null;
      toggleBtn.textContent = "Resume";
    }} else {{
      if (remaining <= 0) remaining = total;
      toggleBtn.textContent = "Pause";
      interval = setInterval(function() {{
        remaining -= 1;
        render();
        if (remaining <= 0) {{
          clearInterval(interval);
          interval = null;
          toggleBtn.textContent = "Restart";
        }}
      }}, 1000);
    }}
  }});

  resetBtn.addEventListener("click", function() {{
    if (interval) {{ clearInterval(interval); interval = null; }}
    remaining = total;
    toggleBtn.textContent = "Start";
    render();
  }});
}})();
</script>
</body>
</html>"""
    if hasattr(st, "iframe"):
        st.iframe(widget_html, height=46, alt=f"Countdown timer for {label}")
    else:
        components.html(widget_html, height=46, scrolling=False)
