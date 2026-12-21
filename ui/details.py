from html import escape
import streamlit as st
from ai.allergen_detection import profile_terms
from ai.recommendation import analyze_restaurants
from ui.accueil import navigate
from ui.theme import EMERALD, badge, disclaimer, page_header, render_html

STATUS_DISPLAY = {
    "mention_detected": ("Allergène déclaré", "danger"),
    "uncertain_claim": ("Allergène potentiel à vérifier", "warn"),
    "not_mentioned": ("Aucun allergène sélectionné mentionné", "ok"),
    "insufficient": ("Informations insuffisantes", "info"),
    "no_profile": ("Profil non renseigné", "info"),
}

CONTEXT_FR = {
    "mention": "mention explicite",
    "trace": "traces possibles",
    "absence_claim": "déclaration d'absence (à vérifier)",
    "ambiguous": "terme ambigu (ex. végétal)",
    "estimated": "estimation plat composé",
}


def render():
    page_header(
        "ALLERGYFINDER AI / DÉTAILS",
        "Analyse détaillée du restaurant",
        "Consultation transparente des plats, des ingrédients explicitement déclarés, des estimations IA "
        "et des informations manquantes ou à confirmer sur place.",
    )

    search = st.session_state.search
    if not search or not search.get("restaurants"):
        st.info("Aucun restaurant disponible. Lancez d'abord une recherche.")
        st.button("Aller à la recherche", type="primary", on_click=navigate, args=("Recherche",))
        return

    analyzed = analyze_restaurants(
        search["restaurants"], search.get("menu_sources", {}), st.session_state.profile, search["radius_m"]
    )
    lookup = {r["id"]: r for r in analyzed}
    default_id = st.session_state.get("selected_restaurant_id")
    ids = list(lookup)
    default_idx = ids.index(default_id) if default_id in ids else 0

    chosen_id = st.selectbox(
        "Choisir un établissement",
        ids,
        index=default_idx,
        format_func=lambda k: f"{lookup[k]['name']} ({lookup[k]['distance_km']:.2f} km)",
    )
    st.session_state.selected_restaurant_id = chosen_id
    r = lookup[chosen_id]
    chosen_profile = profile_terms(st.session_state.profile)

    # En-tête établissement
    with st.container(border=True):
        c_left, c_right = st.columns([3.3, 1.7])
        with c_left:
            render_html(
                f"""
                <h2 style="margin:0 0 0.3rem;">{escape(r['name'])}</h2>
                <div style="font-size:0.9rem;color:#5A6660;line-height:1.7;">
                🍽️ <strong>Cuisine :</strong> {escape(r['cuisine'])}<br>
                📍 <strong>Adresse :</strong> {escape(r['address'])}<br>
                📏 <strong>Distance :</strong> {r['distance_km']:.2f} km à vol d'oiseau
                {f"<br>📞 <strong>Téléphone :</strong> {escape(r['phone'])}" if r.get('phone') else ""}
                {f"<br>🕒 <strong>Horaires :</strong> {escape(r['opening_hours'])}" if r.get('opening_hours') else ""}
                </div>
                """
            )
            links = st.columns(2)
            if r.get("website"):
                links[0].link_button("Ouvrir le site officiel", r["website"], use_container_width=True)
            if r.get("menu_url"):
                links[1].link_button("Lien de menu OpenStreetMap", r["menu_url"], use_container_width=True)
        with c_right:
            if r["recommendation_score"] is not None:
                st.metric("Score info", f"{r['recommendation_score']:.1f}/100")
                st.caption(f"Fiabilité : **{r['reliability_label']}**")
                st.caption(f"Complétude : {r['score_components']['coverage']:.0%} · Fraîcheur : {r['score_components']['freshness']:.0%}")
            else:
                st.metric("Statut du menu", "Indisponible" if r["analysis_status"] == "unavailable" else "Non analysé")

    disclaimer()

    source = r.get("menu_source")
    if not source or not r["menu"]:
        with st.container(border=True):
            st.markdown(badge("Menu indisponible", "info"), unsafe_allow_html=True)
            st.markdown("### Menu indisponible ou non encore analysé")
            st.write(
                (source.get("note") if source else "Aucune tentative d'extraction n'a encore été lancée pour ce restaurant.")
                + " **Aucun allergène ne peut être exclu.**"
            )
            st.info(
                "Recommandation : retournez sur **Résultats** pour lancer la recherche automatique ou coller le menu officiel, "
                "et demandez directement la liste des allergènes au personnel."
            )
        st.button("← Retour aux résultats", on_click=navigate, args=("Résultats",))
        return

    # Métadonnées de source & fraîcheur
    with st.container(border=True):
        st.markdown("### Source & traçabilité du menu")
        st.markdown(
            f"- **Note de collecte :** {escape(source.get('note', ''))}\n"
            f"- **Date de récupération (UTC) :** `{source.get('retrieved_at', 'Inconnue')}`\n"
            f"- **Type de source :** `{source.get('kind', 'web')}`\n"
            f"- **Profil actif comparé :** {', '.join(chosen_profile) if chosen_profile else 'Aucun allergène renseigné'}"
        )
        for i, url in enumerate(source.get("urls") or [], 1):
            st.link_button(f"Consulter la source officielle #{i}", url)

    # Récapitulatif chiffré
    counts = r["counts"]
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Allergène déclaré", counts["mention_detected"])
    m2.metric("Potentiel à vérifier", counts["uncertain_claim"])
    m3.metric("Sans mention profil", counts["not_mentioned"])
    m4.metric("Infos insuffisantes", counts["insufficient"])

    # Fiches détaillées plat par plat
    st.markdown("### Détail des plats et extraits analysés")
    for idx, item in enumerate(r["menu"], 1):
        label, kind = STATUS_DISPLAY.get(item["status"], ("Informations insuffisantes", "info"))
        type_chip = badge("Plat structuré", "gold") if item["record_type"] == "dish" else badge("Extrait non attribué", "info")

        declared_html = "".join(
            badge(
                f"{f['allergene']} ({f['terme']} — {CONTEXT_FR.get(f['contexte'], f['contexte'])})",
                "danger" if f["profil"] and f["contexte"] in ("mention", "trace") else ("warn" if f["profil"] else "info"),
            )
            for f in item["findings"]
        ) or "<span style='color:#6B7280;font-size:0.83rem;'>Aucun terme d'allergène explicitement détecté dans le texte.</span>"

        estimated_html = "".join(
            badge(
                f"Estimé : {f['allergene']} (via « {f['terme']} »)",
                "warn" if f["profil"] else "info",
            )
            for f in item.get("estimated_findings", [])
        ) or "<span style='color:#6B7280;font-size:0.83rem;'>Aucune estimation supplémentaire sur plat composé.</span>"

        missing_note = ""
        if not item.get("informative"):
            missing_note = (
                "<div style='margin-top:0.55rem;font-size:0.8rem;color:#9A5B0A;'>"
                "⚠ Description courte, absente ou non attribuée à un plat : informations insuffisantes pour évaluer les risques."
                "</div>"
            )

        with st.container(border=True):
            render_html(
                f"""
                <div style="display:flex;justify-content:space-between;align-items:flex-start;flex-wrap:wrap;gap:6px;">
                <div>
                <span style="font-family:'Playfair Display',serif;font-size:1.12rem;font-weight:700;color:{EMERALD};">{idx}. {escape(item['plat'])}</span>
                {type_chip}
                </div>
                <div>{badge(label, kind)}</div>
                </div>
                <p style="font-size:0.88rem;color:#3A4540;margin:0.45rem 0 0.7rem;line-height:1.55;">{escape(item['description'] or 'Description manquante sur la source.')}</p>
                <div style="border-top:1px solid rgba(197,164,109,0.28);padding-top:0.55rem;display:grid;grid-template-columns:1fr;gap:0.4rem;">
                <div>
                <span style="font-size:0.75rem;font-weight:600;text-transform:uppercase;letter-spacing:0.06em;color:{EMERALD};">Ingrédients / allergènes explicitement déclarés :</span><br>{declared_html}
                </div>
                <div>
                <span style="font-size:0.75rem;font-weight:600;text-transform:uppercase;letter-spacing:0.06em;color:#9A5B0A;">Ingrédients potentiels estimés par l'IA (non déclarés) :</span><br>{estimated_html}
                </div>
                </div>
                {missing_note}
                """
            )

    # Recommandations pratiques
    with st.container(border=True):
        st.markdown("### Recommandations de vérification auprès du restaurant")
        st.markdown(
            "- Demandez si les allergènes de votre profil entrent dans la composition **des sauces, huiles, marinades ou garnitures**.\n"
            "- Vérifiez le risque de **contamination croisée** (ustensiles, friteuses, plans de travail partagés).\n"
            "- Les mentions **« sans… »** sur un menu ne valent pas certification médicale : exigez une confirmation en cuisine.\n"
            "- Les **estimations IA** concernent des recettes traditionnelles et doivent toujours être vérifiées."
        )

    c1, c2 = st.columns(2)
    c1.button("← Retour aux résultats", on_click=navigate, args=("Résultats",), use_container_width=True)
    c2.button("Interroger l'Assistant IA", type="primary", on_click=navigate, args=("Assistant IA",), use_container_width=True)
