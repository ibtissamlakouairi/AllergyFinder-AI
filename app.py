"""Point d'entrée Streamlit : python -m streamlit run app.py."""
import streamlit as st
from ui import accueil, profil, recherche, resultats, details, dashboard, assistant
from ui.theme import inject_css, logo_svg, render_html

st.set_page_config(
    page_title="AllergyFinder AI — Discover More. Worry Less.",
    page_icon="🍃",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_css()

DEFAULTS = {
    "nav": "Accueil",
    "profile": {"allergens": [], "custom_allergens": ""},
    "search": None,
    "position": None,
    "selected_restaurant_id": None,
}
for key, value in DEFAULTS.items():
    if key not in st.session_state:
        st.session_state[key] = value

PAGES = {
    "Accueil": accueil.render,
    "Profil allergique": profil.render,
    "Recherche": recherche.render,
    "Résultats": resultats.render,
    "Détails du restaurant": details.render,
    "Tableau de bord": dashboard.render,
    "Assistant IA": assistant.render,
}


def _render_sidebar_stats(placeholder):
    selected = len(st.session_state.profile.get("allergens") or [])
    custom_raw = (st.session_state.profile.get("custom_allergens") or "").strip()
    if custom_raw:
        selected += len([x for x in custom_raw.split(",") if x.strip()])
    search_info = st.session_state.get("search")
    rest_count = len(search_info["restaurants"]) if search_info else 0
    menu_count = (
        sum(bool(v.get("records")) for v in search_info.get("menu_sources", {}).values())
        if search_info else 0
    )
    markup = (
        f'<div style="background:rgba(248,245,237,0.09);border:1px solid rgba(197,164,109,0.34);'
        f'border-radius:12px;padding:0.75rem 0.9rem;margin-bottom:0.8rem;">'
        f'<div style="font-size:0.68rem;letter-spacing:0.14em;color:#C5A46D;text-transform:uppercase;font-weight:600;">Session active</div>'
        f'<div style="font-size:0.83rem;margin-top:5px;">Allergènes suivis : <strong>{selected}</strong></div>'
        f'<div style="font-size:0.83rem;">Restaurants : <strong>{rest_count}</strong></div>'
        f'<div style="font-size:0.83rem;">Menus analysés : <strong>{menu_count}</strong></div>'
        f'</div>'
        f'<p class="af-sidebar-caption">Analyse textuelle assistée par IA des menus publics. '
        f'Aucun résultat ne remplace la confirmation directe auprès du restaurant.</p>'
    )
    placeholder.markdown(markup, unsafe_allow_html=True)


with st.sidebar:
    render_html(
        f"""
        <div style="display:flex;align-items:center;gap:12px;padding:0.35rem 0 0.75rem;">
        {logo_svg(size=42, dark=True)}
        <div>
        <div style="font-family:'Playfair Display',Georgia,serif;font-size:1.18rem;font-weight:700;color:#F8F5ED;line-height:1.15;">AllergyFinder AI</div>
        <div style="font-size:0.62rem;letter-spacing:0.18em;color:#C5A46D;font-weight:600;margin-top:2px;">DISCOVER MORE. WORRY LESS.</div>
        </div>
        </div>
        """
    )
    st.divider()
    page = st.radio("Navigation", list(PAGES), key="nav", label_visibility="collapsed")
    st.divider()
    sidebar_stats = st.empty()

PAGES[page]()
# Met à jour les compteurs de la barre latérale IMMÉDIATEMENT après toute action sur la page active
_render_sidebar_stats(sidebar_stats)
