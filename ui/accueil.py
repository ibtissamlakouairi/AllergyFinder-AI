import streamlit as st
from ui.theme import EMERALD, CHAMPAGNE, hero_image_data_uri, logo_svg, disclaimer, render_html


def navigate(page):
    st.session_state.nav = page


def render():
    # Barre de navigation supérieure élégante
    brand_col, nav_col = st.columns([1.45, 2.55])
    with brand_col:
        render_html(
            f"""
            <div style="display:flex;align-items:center;gap:12px;padding:0.2rem 0 0.7rem;">
            {logo_svg(size=44, dark=False)}
            <div>
            <div style="font-family:'Playfair Display',Georgia,serif;font-size:1.35rem;font-weight:700;color:{EMERALD};line-height:1.1;">AllergyFinder AI</div>
            <div style="font-size:0.65rem;letter-spacing:0.2em;color:{CHAMPAGNE};font-weight:600;margin-top:2px;">DISCOVER MORE. WORRY LESS.</div>
            </div>
            </div>
            """
        )
    with nav_col:
        c1, c2, c3, c4 = st.columns(4)
        c1.button("Profil", key="top_nav_profil", on_click=navigate, args=("Profil allergique",), use_container_width=True)
        c2.button("Recherche", key="top_nav_rech", on_click=navigate, args=("Recherche",), use_container_width=True)
        c3.button("Résultats", key="top_nav_res", on_click=navigate, args=("Résultats",), use_container_width=True)
        c4.button("Dashboard", key="top_nav_dash", on_click=navigate, args=("Tableau de bord",), use_container_width=True)

    # Grande section Hero avec photographie gastronomique
    hero_uri = hero_image_data_uri()
    bg_img = f'<img class="af-hero-bg" src="{hero_uri}" alt="Table gastronomique raffinée AllergyFinder AI" />' if hero_uri else ""
    render_html(
        f"""
        <section class="af-hero">
        {bg_img}
        <div class="af-hero-overlay"></div>
        <div class="af-hero-content">
        <span class="af-hero-pill">✦ Intelligence Artificielle &amp; Gastronomie Responsable</span>
        <h1 class="af-hero-title">AllergyFinder AI</h1>
        <div class="af-hero-slogan">DISCOVER MORE. WORRY LESS.</div>
        <p class="af-hero-text">Explorez sereinement les restaurants autour de vous. Notre moteur NLP multilingue recherche les menus publics, distingue les ingrédients déclarés des estimations culinaires et classe les établissements selon la transparence et la fiabilité des informations disponibles.</p>
        </div>
        </section>
        """
    )

    cta1, cta2, _ = st.columns([1.6, 1.5, 1.4])
    with cta1:
        st.button(
            "Explorer les restaurants",
            type="primary",
            on_click=navigate,
            args=("Recherche",),
            use_container_width=True,
        )
    with cta2:
        st.button(
            "Configurer mon profil",
            on_click=navigate,
            args=("Profil allergique",),
            use_container_width=True,
        )

    render_html("<div style='height:0.6rem;'></div>")
    disclaimer()
    render_html(
        "<p style='font-size:0.78rem;color:#5A6660;margin:0.3rem 0 0;'>"
        "🔒 Confidentialité : votre profil allergique reste local et n’est jamais transmis aux sites de restaurants."
        "</p>"
    )
