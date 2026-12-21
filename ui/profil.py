import sqlite3
from html import escape
import streamlit as st
from database.db import save_profile, load_profile, delete_profile
from ui.accueil import navigate
from ui.theme import page_header, disclaimer, EMERALD, CHAMPAGNE, render_html

ALLERGEN_META = [
    ("Arachides", "🥜", "Cacahuètes, beurre d'arachide"),
    ("Lait", "🥛", "Fromages, beurre, crème, lactose"),
    ("Œufs", "🥚", "Mayonnaise, albumine, dorure"),
    ("Blé / céréales contenant du gluten", "🌾", "Blé, orge, seigle, avoine"),
    ("Soja", "🫘", "Tofu, sauce soja, edamame"),
    ("Fruits à coque", "🌰", "Amandes, noisettes, cajou, noix"),
    ("Poissons", "🐟", "Saumon, thon, anchois, cabillaud"),
    ("Crustacés", "🦐", "Crevettes, crabe, homard"),
    ("Mollusques", "🦪", "Moules, huîtres, calamar, poulpe"),
    ("Sésame", "🌿", "Tahini, huile et graines"),
    ("Moutarde", "🟡", "Graines et condiments"),
    ("Céleri", "🥬", "Céleri branche et rave"),
    ("Lupin", "🌼", "Farine et graines de lupin"),
    ("Sulfites", "🍷", "E220–E228, dioxyde de soufre"),
]
ALLERGENS = [name for name, _, _ in ALLERGEN_META]


def _toggle_allergen(name):
    current = list(st.session_state.get("profile_choices") or [])
    if name in current:
        current.remove(name)
    else:
        current.append(name)
    st.session_state.profile_choices = current


def _load():
    try:
        profile = load_profile()
        st.session_state.profile = profile
        st.session_state.profile_choices = [x for x in profile["allergens"] if x in ALLERGENS]
        st.session_state.profile_custom = profile["custom_allergens"]
        st.session_state.profile_notice = ("success", "Profil local chargé depuis SQLite.")
    except (sqlite3.Error, OSError, ValueError):
        st.session_state.profile_notice = ("error", "Impossible de charger le profil local.")


def _delete():
    try:
        delete_profile()
        st.session_state.profile = {"allergens": [], "custom_allergens": ""}
        st.session_state.profile_choices = []
        st.session_state.profile_custom = ""
        st.session_state.profile_notice = ("success", "Profil effacé de la base locale et de la session.")
    except (sqlite3.Error, OSError):
        st.session_state.profile_notice = ("error", "Impossible d’effacer le profil local.")


def render():
    page_header(
        "ALLERGYFINDER AI / PROFIL",
        "Mon profil allergique",
        "Sélectionnez vos sensibilités alimentaires sous forme de cartes interactives ou utilisez la sélection rapide. "
        "Vos préférences guident l’analyse textuelle sans jamais quitter cet ordinateur vers les sites tiers.",
    )

    if "profile_choices" not in st.session_state:
        st.session_state.profile_choices = [x for x in st.session_state.profile.get("allergens", []) if x in ALLERGENS]
    if "profile_custom" not in st.session_state:
        st.session_state.profile_custom = st.session_state.profile.get("custom_allergens", "")
    if "profile_notice" in st.session_state:
        kind, message = st.session_state.pop("profile_notice")
        getattr(st, kind)(message)

    # Grille de cartes interactives pour les 14 allergènes majeurs
    st.markdown(f"<h3 style='margin-top:0.4rem;'>1. Sélection visuelle des 14 allergènes majeurs</h3>", unsafe_allow_html=True)
    selected_set = set(st.session_state.profile_choices)
    cols_per_row = 4
    for start in range(0, len(ALLERGEN_META), cols_per_row):
        cols = st.columns(cols_per_row)
        for col, (name, icon, hint) in zip(cols, ALLERGEN_META[start:start + cols_per_row]):
            is_active = name in selected_set
            with col:
                border_color = EMERALD if is_active else "rgba(197,164,109,0.35)"
                bg_color = "linear-gradient(135deg,#EFF7F4 0%,#FFFFFF 100%)" if is_active else "#FFFFFF"
                short_name = "Blé / Gluten" if name.startswith("Blé") else name
                status_chip = f"<span style='color:{EMERALD};font-weight:700;font-size:0.72rem;'>✓ Sélectionné</span>" if is_active else "<span style='color:#8A948F;font-size:0.72rem;'>Cliquer pour ajouter</span>"
                render_html(
                    f"""
                    <div style="background:{bg_color};border:1.6px solid {border_color};border-radius:14px;
                    padding:0.78rem 0.9rem;margin-bottom:0.35rem;min-height:108px;display:flex;flex-direction:column;justify-content:space-between;
                    box-shadow:0 4px 14px rgba(16,61,50,{'0.10' if is_active else '0.04'});">
                    <div style="display:flex;justify-content:space-between;align-items:center;">
                    <span style="font-size:1.35rem;">{icon}</span>
                    {status_chip}
                    </div>
                    <div>
                    <div style="font-family:'Playfair Display',serif;font-weight:600;color:{EMERALD};font-size:0.96rem;margin-top:0.25rem;">{short_name}</div>
                    <div style="font-size:0.73rem;color:#5A6660;margin-top:2px;line-height:1.35;">{hint}</div>
                    </div>
                    </div>
                    """
                )
                st.button(
                    "Retirer" if is_active else "Sélectionner",
                    key=f"card_toggle_{name}",
                    on_click=_toggle_allergen,
                    args=(name,),
                    type="primary" if is_active else "secondary",
                    use_container_width=True,
                )

    st.markdown("<div style='height:0.9rem;'></div>", unsafe_allow_html=True)
    st.markdown("<h3>2. Vérification, allergènes personnalisés et sauvegarde</h3>", unsafe_allow_html=True)

    with st.form("allergy_profile"):
        choices = st.multiselect(
            "Allergènes à prendre en compte",
            ALLERGENS,
            key="profile_choices",
            placeholder="Sélectionnez vos allergies",
        )
        custom = st.text_input(
            "Autres allergènes (séparés par des virgules)",
            key="profile_custom",
            max_chars=250,
            placeholder="Ex. kiwi, ail, sarrasin, coriandre",
        )
        persist = st.checkbox(
            "Enregistrer sur cet ordinateur (SQLite)",
            help="Recommandé uniquement sur un ordinateur personnel.",
        )
        submitted = st.form_submit_button("Valider le profil", type="primary")

    if submitted:
        cleaned_custom = ", ".join(dict.fromkeys(part.strip() for part in custom.split(",") if part.strip()))
        valid_choices = [c for c in choices if c in ALLERGENS]
        st.session_state.profile = {"allergens": valid_choices, "custom_allergens": cleaned_custom}
        total = len(valid_choices) + (len([x for x in cleaned_custom.split(",") if x.strip()]) if cleaned_custom else 0)
        if total == 0:
            st.warning(
                "Aucun allergène n’est sélectionné. Vous pouvez continuer la recherche, mais l’analyse ne signalera "
                "pas de correspondances personnalisées tant que le profil reste vide."
            )
        if persist:
            try:
                save_profile(valid_choices, cleaned_custom)
                st.success(f"Profil actif ({total} allergène(s)) et sauvegardé localement.")
            except (sqlite3.Error, OSError):
                st.error("Profil actif en session, mais sauvegarde locale impossible.")
        elif total > 0:
            st.success(f"Profil actif pour cette session ({total} allergène(s) sélectionné(s)).")

    # Résumé du profil actif
    active = st.session_state.profile
    all_active = list(active.get("allergens") or [])
    if (active.get("custom_allergens") or "").strip():
        all_active += [x.strip() for x in active["custom_allergens"].split(",") if x.strip()]
    if all_active:
        chips = " ".join(
            f"<span style='display:inline-block;padding:4px 11px;margin:3px;border-radius:999px;"
            f"background:#103D32;color:#F8F5ED;border:1px solid {CHAMPAGNE};font-size:0.78rem;'>{escape(item)}</span>"
            for item in all_active
        )
        st.markdown(f"<div style='margin:0.7rem 0 1rem;'><strong>Profil actif :</strong> {chips}</div>", unsafe_allow_html=True)

    c1, c2, c3 = st.columns(3)
    c1.button("Charger le profil sauvegardé", on_click=_load, use_container_width=True)
    c2.button("Effacer le profil", on_click=_delete, use_container_width=True)
    c3.button("Passer à la recherche", type="primary", on_click=navigate, args=("Recherche",), use_container_width=True)

    disclaimer()
