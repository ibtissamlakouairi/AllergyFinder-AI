"""Système de design centralisé AllergyFinder AI : palette, typographie, logo SVG et composants."""
import base64
from html import escape
from pathlib import Path
import streamlit as st

# Palette officielle
EMERALD = "#103D32"
EMERALD_LIGHT = "#175244"
CHAMPAGNE = "#C5A46D"
CHAMPAGNE_SOFT = "#EFE6D4"
IVORY = "#F8F5ED"
IVORY_CARD = "#FFFFFF"
INK = "#202A25"
MUTED = "#5A6660"

# Couleurs d'alerte accessibles
ALERT_DANGER = "#9B2C2C"
ALERT_DANGER_BG = "#FDF2F2"
ALERT_DANGER_BORDER = "#E5B4B4"

ALERT_WARN = "#9A5B0A"
ALERT_WARN_BG = "#FEF8EA"
ALERT_WARN_BORDER = "#E6CA8E"

ALERT_OK = "#10523D"
ALERT_OK_BG = "#EFF7F4"
ALERT_OK_BORDER = "#A4CBB9"

ALERT_INFO = "#4B5563"
ALERT_INFO_BG = "#F3F4F6"
ALERT_INFO_BORDER = "#D1D5DB"

HERO_IMAGE_PATH = Path(__file__).resolve().parents[1] / "assets" / "hero_gastronomy.jpg"

# Logo vectoriel minimaliste : bouclier + feuille + nœud IA discret (sans promesse médicale)
LOGO_SVG = """
<svg width="{size}" height="{size}" viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg" aria-label="Logo AllergyFinder AI">
  <path d="M32 6L52 14V31C52 44.5 43.2 54.6 32 58C20.8 54.6 12 44.5 12 31V14L32 6Z"
        fill="{bg}" stroke="{accent}" stroke-width="2.4" stroke-linejoin="round"/>
  <path d="M32 18C24.5 23.5 22 33 25 41C29.5 42 36.5 39 40 31.5C42 27 40 21.5 32 18Z"
        fill="{leaf_fill}" stroke="{accent}" stroke-width="1.6" stroke-linejoin="round"/>
  <path d="M32 18V43" stroke="{accent}" stroke-width="1.5" stroke-linecap="round"/>
  <circle cx="44" cy="20" r="2.6" fill="{accent}"/>
  <circle cx="20" cy="22" r="1.9" fill="{accent}" opacity="0.85"/>
  <path d="M32 28L44 20" stroke="{accent}" stroke-width="1.1" stroke-dasharray="2 2" opacity="0.85"/>
</svg>
"""


def render_html(markup):
    """Envoie du HTML propre à Streamlit en supprimant l'indentation (>=4 espaces déclencherait un bloc code)."""
    cleaned = "\n".join(line.lstrip() for line in markup.splitlines() if line.strip())
    st.markdown(cleaned, unsafe_allow_html=True)


def logo_svg(size=40, dark=True):
    bg = EMERALD if dark else "#FFFFFF"
    accent = CHAMPAGNE
    leaf_fill = "rgba(197,164,109,0.22)" if dark else "rgba(16,61,50,0.12)"
    raw = LOGO_SVG.format(size=size, bg=bg, accent=accent, leaf_fill=leaf_fill)
    return " ".join(line.strip() for line in raw.splitlines())


def hero_image_data_uri():
    if not HERO_IMAGE_PATH.exists():
        return ""
    raw = base64.b64encode(HERO_IMAGE_PATH.read_bytes()).decode("ascii")
    return f"data:image/jpeg;base64,{raw}"


def inject_css():
    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Playfair+Display:ital,wght@0,500;0,600;0,700;1,500&family=Poppins:wght@300;400;500;600;700&display=swap');

        :root {{
          --af-emerald: {EMERALD};
          --af-emerald-light: {EMERALD_LIGHT};
          --af-champagne: {CHAMPAGNE};
          --af-ivory: {IVORY};
          --af-ink: {INK};
          --af-muted: {MUTED};
          --af-border: rgba(197, 164, 109, 0.35);
          --af-shadow: 0 10px 30px rgba(16, 61, 50, 0.06);
        }}

        html, body, [class*="css"] {{
          font-family: 'Poppins', -apple-system, BlinkMacSystemFont, sans-serif;
          color: var(--af-ink);
        }}

        .stApp {{
          background: radial-gradient(circle at top right, rgba(197,164,109,0.08), transparent 45%), {IVORY};
        }}

        .block-container {{
          max-width: 1180px;
          padding-top: 2.9rem;
          padding-bottom: 3rem;
        }}

        h1, h2, h3, .af-serif {{
          font-family: 'Playfair Display', Georgia, serif !important;
          color: var(--af-emerald) !important;
          letter-spacing: -0.01em;
        }}

        h1 {{ font-size: 2.35rem !important; font-weight: 700 !important; line-height: 1.18 !important; }}
        h2 {{ font-size: 1.55rem !important; font-weight: 600 !important; }}
        h3 {{ font-size: 1.2rem !important; font-weight: 600 !important; }}

        /* Sidebar raffinée vert émeraude */
        [data-testid="stSidebar"] {{
          background: linear-gradient(180deg, #0D3229 0%, {EMERALD} 58%, #0C2E25 100%) !important;
          border-right: 1px solid rgba(197, 164, 109, 0.35) !important;
        }}
        [data-testid="stSidebar"] * {{
          color: {IVORY} !important;
        }}
        [data-testid="stSidebar"] [data-testid="stRadio"] label {{
          padding: 0.42rem 0.7rem;
          border-radius: 10px;
          transition: background 0.2s ease, transform 0.15s ease;
          margin-bottom: 2px;
        }}
        [data-testid="stSidebar"] [data-testid="stRadio"] label:hover {{
          background: rgba(197, 164, 109, 0.16);
          transform: translateX(2px);
        }}
        [data-testid="stSidebar"] hr {{
          border-color: rgba(197, 164, 109, 0.28) !important;
        }}
        [data-testid="stSidebar"] .af-sidebar-caption {{
          color: rgba(248, 245, 237, 0.78) !important;
          font-size: 0.76rem;
          line-height: 1.45;
        }}

        /* Boutons principaux et secondaires */
        .stButton > button, .stFormSubmitButton > button, .stLinkButton > a {{
          border-radius: 10px !important;
          font-family: 'Poppins', sans-serif !important;
          font-weight: 500 !important;
          font-size: 0.84rem !important;
          padding: 0.48rem 0.72rem !important;
          white-space: normal !important;
          word-break: keep-all !important;
          overflow-wrap: normal !important;
          line-height: 1.28 !important;
          min-height: 2.5rem !important;
          height: auto !important;
          transition: all 0.22s ease !important;
        }}
        .stButton > button p, .stFormSubmitButton > button p, .stLinkButton > a p {{
          white-space: normal !important;
          word-break: keep-all !important;
          overflow-wrap: normal !important;
          overflow: visible !important;
          text-overflow: clip !important;
          line-height: 1.28 !important;
        }}
        .stButton > button[kind="primary"], .stFormSubmitButton > button[kind="primary"] {{
          background: linear-gradient(135deg, {EMERALD} 0%, {EMERALD_LIGHT} 100%) !important;
          color: {IVORY} !important;
          border: 1px solid rgba(197, 164, 109, 0.45) !important;
          box-shadow: 0 6px 18px rgba(16, 61, 50, 0.18) !important;
        }}
        .stButton > button[kind="primary"]:hover, .stFormSubmitButton > button[kind="primary"]:hover {{
          transform: translateY(-1px);
          box-shadow: 0 10px 24px rgba(16, 61, 50, 0.25) !important;
          border-color: {CHAMPAGNE} !important;
        }}
        .stButton > button[kind="secondary"], .stLinkButton > a {{
          background: #FFFFFF !important;
          color: {EMERALD} !important;
          border: 1px solid rgba(16, 61, 50, 0.22) !important;
        }}
        .stButton > button[kind="secondary"]:hover, .stLinkButton > a:hover {{
          background: #F4EFE3 !important;
          border-color: {CHAMPAGNE} !important;
          color: {EMERALD} !important;
        }}

        /* Cartes KPI / Metrics */
        [data-testid="stMetric"] {{
          background: #FFFFFF;
          border: 1px solid rgba(197, 164, 109, 0.35);
          border-radius: 14px;
          padding: 0.85rem 0.95rem;
          box-shadow: var(--af-shadow);
          overflow: visible;
        }}
        [data-testid="stMetricLabel"] {{
          color: {MUTED} !important;
          font-size: 0.65rem !important;
          font-weight: 600 !important;
          text-transform: uppercase;
          letter-spacing: 0.02em;
          white-space: normal !important;
          word-break: normal !important;
          overflow-wrap: normal !important;
        }}
        [data-testid="stMetricLabel"] p {{
          white-space: normal !important;
          overflow: visible !important;
          text-overflow: clip !important;
          word-break: normal !important;
          overflow-wrap: normal !important;
        }}
        [data-testid="stMetricValue"] {{
          font-family: 'Playfair Display', Georgia, serif !important;
          color: {EMERALD} !important;
          font-size: 1.48rem !important;
          font-weight: 700 !important;
          white-space: nowrap !important;
        }}
        [data-testid="stMetricValue"] > div {{
          overflow: visible !important;
          text-overflow: clip !important;
        }}

        /* Containers bordés élégants */
        [data-testid="stVerticalBlockBorderWrapper"] {{
          background: #FFFFFF;
          border: 1px solid rgba(197, 164, 109, 0.32) !important;
          border-radius: 16px !important;
          box-shadow: var(--af-shadow);
          transition: box-shadow 0.25s ease, border-color 0.25s ease;
        }}
        [data-testid="stVerticalBlockBorderWrapper"]:hover {{
          border-color: rgba(197, 164, 109, 0.65) !important;
          box-shadow: 0 14px 34px rgba(16, 61, 50, 0.09);
        }}

        /* Eyebrow & en-têtes */
        .af-eyebrow {{
          display: inline-flex;
          align-items: center;
          gap: 8px;
          font-size: 0.72rem;
          font-weight: 600;
          letter-spacing: 0.18em;
          text-transform: uppercase;
          color: {CHAMPAGNE};
          margin-bottom: 0.35rem;
        }}
        .af-subtitle {{
          color: {MUTED};
          font-size: 0.97rem;
          line-height: 1.65;
          max-width: 780px;
          margin-bottom: 1.1rem;
        }}

        /* Hero section */
        .af-hero {{
          position: relative;
          border-radius: 22px;
          overflow: hidden;
          min-height: 410px;
          display: flex;
          align-items: center;
          padding: 3.1rem 3rem;
          background: #0B2922;
          border: 1px solid rgba(197, 164, 109, 0.55);
          box-shadow: 0 22px 52px rgba(16, 61, 50, 0.18);
          margin-bottom: 1.5rem;
        }}
        .af-hero-bg {{
          position: absolute;
          top: 0;
          left: 0;
          right: 0;
          bottom: 0;
          width: 100% !important;
          max-width: none !important;
          height: 100% !important;
          object-fit: cover;
          object-position: center;
          z-index: 0;
          filter: brightness(0.88) saturate(1.06);
        }}
        .af-hero-overlay {{
          position: absolute;
          inset: 0;
          background: linear-gradient(96deg, rgba(8, 30, 25, 0.94) 0%, rgba(16, 61, 50, 0.80) 46%, rgba(16, 61, 50, 0.18) 100%);
          z-index: 1;
        }}
        .af-hero-content {{
          position: relative;
          z-index: 2;
          max-width: 580px;
          color: {IVORY};
        }}
        .af-hero-title {{
          font-family: 'Playfair Display', Georgia, serif !important;
          font-size: 3.15rem !important;
          font-weight: 700 !important;
          line-height: 1.08 !important;
          color: #F8F5ED !important;
          text-shadow: 0 2px 14px rgba(0, 0, 0, 0.35);
          margin: 0.45rem 0 0.65rem !important;
        }}
        .af-hero-slogan {{
          font-size: 0.86rem;
          letter-spacing: 0.28em;
          text-transform: uppercase;
          color: {CHAMPAGNE};
          font-weight: 600;
          margin-bottom: 1rem;
        }}
        .af-hero-text {{
          font-size: 1rem;
          line-height: 1.7;
          color: rgba(248, 245, 237, 0.90);
          margin-bottom: 1.4rem;
        }}
        .af-hero-pill {{
          display: inline-block;
          padding: 0.34rem 0.9rem;
          border-radius: 999px;
          border: 1px solid rgba(197, 164, 109, 0.6);
          background: rgba(16, 61, 50, 0.55);
          color: {CHAMPAGNE};
          font-size: 0.72rem;
          font-weight: 600;
          letter-spacing: 0.14em;
          text-transform: uppercase;
        }}

        /* Badges de statuts accessibles */
        .af-badge {{
          display: inline-flex;
          align-items: center;
          gap: 5px;
          padding: 0.22rem 0.68rem;
          border-radius: 999px;
          font-size: 0.74rem;
          font-weight: 600;
          border: 1px solid transparent;
          margin: 2px 4px 2px 0;
          white-space: nowrap;
        }}
        .af-badge-danger {{ background: {ALERT_DANGER_BG}; color: {ALERT_DANGER}; border-color: {ALERT_DANGER_BORDER}; }}
        .af-badge-warn   {{ background: {ALERT_WARN_BG}; color: {ALERT_WARN}; border-color: {ALERT_WARN_BORDER}; }}
        .af-badge-ok     {{ background: {ALERT_OK_BG}; color: {ALERT_OK}; border-color: {ALERT_OK_BORDER}; }}
        .af-badge-info   {{ background: {ALERT_INFO_BG}; color: {ALERT_INFO}; border-color: {ALERT_INFO_BORDER}; }}
        .af-badge-gold   {{ background: {CHAMPAGNE_SOFT}; color: {EMERALD}; border-color: {CHAMPAGNE}; }}

        /* Bandeau de prudence non intrusif */
        .af-disclaimer {{
          background: {ALERT_WARN_BG};
          border-left: 4px solid {CHAMPAGNE};
          border-top: 1px solid rgba(197, 164, 109, 0.35);
          border-right: 1px solid rgba(197, 164, 109, 0.35);
          border-bottom: 1px solid rgba(197, 164, 109, 0.35);
          border-radius: 10px;
          padding: 0.78rem 1.05rem;
          color: #5C3D0E;
          font-size: 0.84rem;
          line-height: 1.5;
          margin: 0.9rem 0;
        }}

        /* Responsive mobile / tablette */
        @media (max-width: 768px) {{
          .af-hero {{ padding: 2rem 1.5rem; min-height: 320px; }}
          .af-hero-title {{ font-size: 2.1rem; }}
          h1 {{ font-size: 1.8rem !important; }}
          .block-container {{ padding-left: 1rem; padding-right: 1rem; }}
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def page_header(eyebrow, title, subtitle=""):
    sub_html = f"<p class='af-subtitle'>{escape(subtitle)}</p>" if subtitle else ""
    render_html(
        f"""
        <div style="margin-bottom:0.6rem;">
        <div class="af-eyebrow">✦ {escape(eyebrow)}</div>
        <h1 style="margin:0.1rem 0 0.35rem;">{escape(title)}</h1>
        {sub_html}
        </div>
        """
    )


def badge(text, kind="info"):
    css = {
        "danger": "af-badge-danger",
        "warn": "af-badge-warn",
        "ok": "af-badge-ok",
        "gold": "af-badge-gold",
        "info": "af-badge-info",
    }.get(kind, "af-badge-info")
    return f"<span class='af-badge {css}'>{escape(str(text))}</span>"


def disclaimer(text=None):
    msg = text or (
        "Information de prudence : AllergyFinder AI réalise une analyse textuelle assistée par IA des menus publics. "
        "L’absence de mention ne garantit jamais l’absence réelle d’un allergène. Confirmez toujours auprès du restaurant "
        "les ingrédients exacts et les risques de contamination croisée."
    )
    render_html(f"<div class='af-disclaimer'>🛡️ {escape(msg)}</div>")
