from html import escape
import streamlit as st
import streamlit.components.v1 as components
from ai.allergen_detection import profile_terms
from ai.recommendation import SCORE_DESCRIPTION, analyze_restaurants
from database.db import save_analyzed_menu
from services.carte import make_map
from services.http_client import MenuClient
from services.menu_scraper import collect_menu, manual_menu
from ui.accueil import navigate
from ui.theme import EMERALD, badge, disclaimer, page_header, render_html

STATUS_LABELS = {
    "mention_detected": ("Allergène déclaré", "danger"),
    "uncertain_claim": ("Allergène potentiel à vérifier", "warn"),
    "not_mentioned": ("Aucun allergène sélectionné mentionné", "ok"),
    "insufficient": ("Informations insuffisantes", "info"),
    "no_profile": ("Profil non renseigné", "info"),
}


def _open_details(restaurant_id):
    st.session_state.selected_restaurant_id = restaurant_id
    st.session_state.nav = "Détails du restaurant"


def _persist_menu(restaurant, source, analyzed_row=None):
    try:
        items = analyzed_row["menu"] if analyzed_row else source.get("records", [])
        save_analyzed_menu(restaurant, source, items)
    except Exception:
        pass


def _collect(search, rows):
    sources = search.setdefault("menu_sources", {})
    lookup = {r["id"]: r for r in rows}

    st.caption(
        "Les liens de menus fournis par OpenStreetMap et les sites officiels publics sont consultés dans le respect "
        "de robots.txt. Votre profil allergique n'est jamais transmis aux sites."
    )
    if rows:
        selected = st.multiselect(
            "Restaurants dont rechercher les menus (10 maximum)",
            list(lookup),
            default=list(lookup)[:min(5, len(rows))],
            format_func=lambda key: f"{lookup[key]['name']} ({'web' if lookup[key].get('website') or lookup[key].get('menu_url') else 'sans lien'})",
            max_selections=10,
            key=f"menu_targets_{search.get('search_id', 'default')}",
        )
        if st.button("Rechercher et analyser les menus", type="primary", disabled=not selected):
            client = MenuClient()
            progress = st.progress(0, text="Recherche des menus publics…")
            for i, key in enumerate(selected, 1):
                progress.progress((i - 1) / len(selected), text=f"Analyse : {lookup[key]['name']}")
                sources[key] = collect_menu(lookup[key], client=client)
                _persist_menu(lookup[key], sources[key])
                progress.progress(i / len(selected), text=f"{i}/{len(selected)} restaurant(s) traité(s)")
            progress.empty()
            count = sum(bool(sources[key]["records"]) for key in selected)
            st.success(f"{count}/{len(selected)} menu(s) avec texte exploitable. Les autres sont signalés indisponibles.")

        with st.expander("Ajouter une URL officielle ou coller le texte d'un menu"):
            key = st.selectbox("Restaurant", list(lookup), format_func=lambda k: lookup[k]["name"], key="manual_menu_restaurant")
            url = st.text_input("URL publique du menu", placeholder="https://…", key="manual_menu_url")
            if st.button("Récupérer ce lien", disabled=not url.strip()):
                with st.spinner("Vérification de sécurité et extraction du menu…"):
                    sources[key] = collect_menu(lookup[key], override_url=url.strip())
                    _persist_menu(lookup[key], sources[key])
            text = st.text_area(
                "Ou collez le texte d'un menu",
                max_chars=15000,
                placeholder="Nom du plat | description des ingrédients\nAutre plat | description",
                key="manual_menu_text",
            )
            st.caption("Option : une ligne par plat, séparateur `|` entre nom et description. Les autres lignes restent des extraits.")
            if st.button("Analyser le texte saisi", disabled=not text.strip()):
                sources[key] = manual_menu(text)
                _persist_menu(lookup[key], sources[key])


def render():
    page_header(
        "ALLERGYFINDER AI / RÉSULTATS",
        "Résultats & carte interactive",
        "Explorez la carte synchronisée, filtrez par cuisine ou disponibilité du menu et ouvrez chaque fiche "
        "pour inspecter les ingrédients déclarés et estimés par l'IA.",
    )

    search = st.session_state.search
    if search is None:
        st.info("Aucune recherche n'a encore été effectuée dans cette session.")
        st.button("Lancer une recherche", type="primary", on_click=navigate, args=("Recherche",))
        return

    raw = sorted(search["restaurants"], key=lambda r: r["distance_km"])
    st.caption("Source des restaurants : © OpenStreetMap contributors via Overpass API / Nominatim.")

    chosen = profile_terms(st.session_state.profile)
    st.caption("Profil actif : " + (", ".join(chosen) if chosen else "aucun allergène renseigné"))
    if not chosen:
        st.info("Configurez votre profil allergique pour activer le rapprochement personnalisé des menus.")

    disclaimer()

    with st.container(border=True):
        st.markdown("### 1. Recherche et analyse automatique des menus")
        if raw:
            _collect(search, raw)

    rows = analyze_restaurants(raw, search.get("menu_sources", {}), st.session_state.profile, search["radius_m"])
    analyzed = sum(r["analysis_status"] == "analyzed" for r in rows)

    # IMPORTANT : conserver l'ordre des 3 premières métriques (Restaurants, Rayon, Menus analysés)
    k1, k2, k3 = st.columns(3)
    k1.metric("Restaurants", len(rows))
    k2.metric("Rayon", f"{search['radius_m'] / 1000:g} km")
    k3.metric("Menus analysés", analyzed)

    # Filtres et tri synchronisés avec la carte
    st.markdown("<div style='height:0.6rem;'></div>", unsafe_allow_html=True)
    fcol1, fcol2, fcol3 = st.columns([1.4, 1.4, 1.4])
    order = fcol1.radio("Trier les résultats", ["Priorité de consultation", "Distance"], horizontal=True)
    cuisines = sorted({r["cuisine"] for r in rows})
    cuisine_filter = fcol2.multiselect("Filtrer par cuisine", cuisines, default=[], placeholder="Toutes cuisines")
    status_filter = fcol3.selectbox(
        "Disponibilité du menu",
        ["Tous", "Menu analysé", "Avec alerte profil", "Menu indisponible / non analysé"],
    )

    filtered = list(rows)
    if cuisine_filter:
        filtered = [r for r in filtered if r["cuisine"] in cuisine_filter]
    if status_filter == "Menu analysé":
        filtered = [r for r in filtered if r["analysis_status"] == "analyzed"]
    elif status_filter == "Avec alerte profil":
        filtered = [r for r in filtered if (r.get("counts") or {}).get("mention_detected", 0) > 0]
    elif status_filter == "Menu indisponible / non analysé":
        filtered = [r for r in filtered if r["analysis_status"] != "analyzed"]

    if order == "Distance":
        filtered = sorted(filtered, key=lambda r: r["distance_km"])

    st.markdown("### 2. Carte interactive synchronisée")
    if filtered:
        map_ = make_map(search["latitude"], search["longitude"], filtered, search["radius_m"])
        map_html = map_.get_root().render()
        if hasattr(st, "iframe"):
            st.iframe(map_html, height=440)
        else:
            components.html(map_html, height=440, scrolling=False)
        st.caption(
            f"{len(filtered)} établissement(s) affiché(s) sur la carte. Les couleurs traduisent l'état "
            "des mentions textuelles, jamais une garantie de sécurité médicale."
        )
    else:
        st.info("Aucun restaurant ne correspond aux filtres sélectionnés.")

    st.markdown("### 3. Classement explicable des restaurants")
    st.caption(
        (SCORE_DESCRIPTION if chosen else "45 % complétude + 25 % fiabilité + 10 % fraîcheur + 20 % proximité (profil absent). ")
        + "Un restaurant sans menu disponible n'est jamais classé comme compatible par défaut."
    )

    for r in filtered:
        with st.container(border=True):
            left, right = st.columns([3.3, 1.6])
            with left:
                if r["analysis_status"] == "analyzed":
                    if r["counts"]["mention_detected"] > 0:
                        state_badge = badge("Allergène déclaré", "danger")
                    elif r["counts"]["uncertain_claim"] > 0:
                        state_badge = badge("Allergène potentiel à vérifier", "warn")
                    elif not chosen:
                        state_badge = badge("Menu analysé", "info")
                    else:
                        state_badge = badge("Aucun allergène sélectionné mentionné", "ok")
                elif r["analysis_status"] == "unavailable":
                    state_badge = badge("Menu indisponible", "info")
                else:
                    state_badge = badge("Menu non analysé", "info")

                render_html(
                    f"""
                    <div style="display:flex;align-items:center;flex-wrap:wrap;gap:6px;margin-bottom:0.25rem;">
                    <span style="font-family:'Playfair Display',serif;font-size:1.25rem;font-weight:700;color:{EMERALD};">{escape(r['name'])}</span>
                    {state_badge}
                    </div>
                    <div style="font-size:0.84rem;color:#5A6660;margin-bottom:0.55rem;">🍽️ {escape(r['cuisine'])} · 📍 {escape(r['address'])}</div>
                    """
                )

                if r["analysis_status"] == "analyzed":
                    comp = r["score_components"]
                    det_html = " ".join(badge(f"Déclaré : {a}", "danger") for a in r.get("detected_allergens", []))
                    est_html = " ".join(badge(f"Estimé : {a}", "warn") for a in r.get("estimated_allergens", []))
                    render_html(
                        f"<div style='font-size:0.84rem;margin-bottom:0.35rem;'>"
                        f"<strong>{len(r['menu'])}</strong> plat(s)/extrait(s) analysé(s) · "
                        f"Fiabilité : <strong>{escape(r['reliability_label'])}</strong> ({comp['reliability']:.0%}) · "
                        f"Fraîcheur : <strong>{comp['freshness']:.0%}</strong>"
                        f"</div>"
                        f"{det_html}{est_html}"
                    )
                    st.caption(comp["explanation"])
                elif r["analysis_status"] == "unavailable":
                    st.warning("Menu indisponible — ne jamais considérer cet établissement comme compatible par défaut.")
                else:
                    st.caption("Menu non encore recherché. Lancez l'analyse ci-dessus ou ajoutez une URL manuellement.")

                b1, b2, b3 = st.columns([2.1, 1.0, 1.0])
                b1.button(
                    "Consulter le menu analysé",
                    key=f"detail_btn_{r['id']}",
                    type="primary",
                    on_click=_open_details,
                    args=(r["id"],),
                    use_container_width=True,
                )
                if r.get("website"):
                    b2.link_button("Site officiel", r["website"], use_container_width=True)
                if r.get("menu_url"):
                    b3.link_button("Lien menu OSM", r["menu_url"], use_container_width=True)

            with right:
                st.metric("Distance", f"{r['distance_km']:.2f} km")
                if r["recommendation_score"] is not None:
                    st.metric("Score info", f"{r['recommendation_score']:.1f}/100")

    st.markdown("<div style='height:0.6rem;'></div>", unsafe_allow_html=True)
    n1, n2, n3 = st.columns(3)
    n1.button("Modifier la recherche", on_click=navigate, args=("Recherche",), use_container_width=True)
    n2.button("Voir le tableau de bord", on_click=navigate, args=("Tableau de bord",), use_container_width=True)
    n3.button("Poser une question à l'Assistant IA", on_click=navigate, args=("Assistant IA",), use_container_width=True)
