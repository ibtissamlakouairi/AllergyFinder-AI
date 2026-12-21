from collections import Counter
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from ai.recommendation import analyze_restaurants
from database.db import database_stats
from ui.accueil import navigate
from ui.theme import CHAMPAGNE, EMERALD, disclaimer, page_header


def _style_fig(fig, title="", legend_top=False, left_margin=24, bottom_margin=36):
    legend_cfg = (
        dict(orientation="h", yanchor="bottom", y=1.04, xanchor="center", x=0.5)
        if legend_top
        else dict(orientation="h", yanchor="top", y=-0.08, xanchor="center", x=0.5)
    )
    fig.update_layout(
        title=dict(
            text=title,
            x=0.02,
            y=0.96,
            font=dict(family="Playfair Display, Georgia, serif", size=16, color=EMERALD),
        ),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Poppins, sans-serif", color="#202A25", size=12),
        margin=dict(l=left_margin, r=24, t=72 if legend_top else 52, b=bottom_margin),
        legend=legend_cfg,
    )
    return fig


def _short_allergen(name):
    return "Blé / Gluten" if str(name).startswith("Blé") else str(name)


def render():
    page_header(
        "ALLERGYFINDER AI / TABLEAU DE BORD",
        "Statistiques & transparence des menus",
        "Indicateurs calculés exclusivement à partir des données réelles de votre session et de la base locale.",
    )

    search = st.session_state.search
    if not search or not search.get("restaurants"):
        st.info("Aucune recherche active. Lancez une recherche OpenStreetMap pour alimenter les graphiques.")
        st.button("Lancer une recherche", type="primary", on_click=navigate, args=("Recherche",))
        try:
            stats = database_stats()
            st.caption(
                f"Base SQLite locale : {stats['searches']} recherche(s) · {stats['restaurants']} restaurant(s) · "
                f"{stats['menus']} menu(s) archivé(s) · {stats['menu_items']} plat(s)/extrait(s)."
            )
        except Exception:
            pass
        return

    rows = analyze_restaurants(
        search["restaurants"], search.get("menu_sources", {}), st.session_state.profile, search["radius_m"]
    )
    total_rest = len(rows)
    analyzed_rows = [r for r in rows if r["analysis_status"] == "analyzed"]
    menus_count = len(analyzed_rows)
    dishes = [item for r in analyzed_rows for item in r["menu"]]
    dishes_count = len(dishes)
    availability_rate = (menus_count / total_rest * 100.0) if total_rest else 0.0

    allergen_counter = Counter(
        _short_allergen(f["allergene"])
        for item in dishes
        for f in item["findings"]
        if f["contexte"] in ("mention", "trace")
    )
    total_allergen_mentions = sum(allergen_counter.values())

    # Libellés concis pour éviter toute troncature sur 1366px
    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("Restaurants", total_rest)
    k2.metric("Menus", menus_count)
    k3.metric("Plats / extraits", dishes_count)
    k4.metric("Mentions", total_allergen_mentions)
    k5.metric("Dispo. menus", f"{availability_rate:.0f}%")

    st.markdown("<div style='height:0.6rem;'></div>", unsafe_allow_html=True)

    c1, c2 = st.columns(2)
    with c1:
        with st.container(border=True):
            status_counts = Counter(item["status"] for item in dishes)
            label_map = {
                "mention_detected": "Déclaré",
                "uncertain_claim": "À vérifier",
                "not_mentioned": "Sans mention",
                "insufficient": "Insuffisant",
                "no_profile": "Sans profil",
            }
            color_map = {
                "Déclaré": "#9B2C2C",
                "À vérifier": "#C5A46D",
                "Sans mention": "#103D32",
                "Insuffisant": "#94A3B8",
                "Sans profil": "#64748B",
            }
            if status_counts:
                df_status = pd.DataFrame(
                    [{"Statut": label_map.get(k, k), "Nombre": v} for k, v in status_counts.items()]
                )
                fig_pie = px.pie(
                    df_status,
                    names="Statut",
                    values="Nombre",
                    hole=0.52,
                    color="Statut",
                    color_discrete_map=color_map,
                )
                fig_pie.update_traces(textposition="inside", textinfo="value+percent")
                fig_pie.update_layout(height=360)
                st.plotly_chart(_style_fig(fig_pie, "Statuts des plats", legend_top=False, left_margin=16, bottom_margin=56), use_container_width=True)
            else:
                st.info("Analysez au moins un menu pour visualiser la répartition des statuts.")

    with c2:
        with st.container(border=True):
            if allergen_counter:
                df_all = pd.DataFrame(
                    [{"Allergène": k, "Occurrences": v} for k, v in allergen_counter.most_common(12)]
                )
                fig_bar = px.bar(
                    df_all.sort_values("Occurrences"),
                    x="Occurrences",
                    y="Allergène",
                    orientation="h",
                    color_discrete_sequence=[EMERALD],
                )
                fig_bar.update_traces(marker_line_color=CHAMPAGNE, marker_line_width=0.8)
                fig_bar.update_yaxes(title_text="", automargin=True)
                fig_bar.update_xaxes(title_text="Occurrences", gridcolor="rgba(16,61,50,0.08)")
                fig_bar.update_layout(height=360)
                st.plotly_chart(_style_fig(fig_bar, "Allergènes déclarés", left_margin=20, bottom_margin=46), use_container_width=True)
            else:
                st.info("Aucune mention d'allergène détectée dans les menus analysés.")

    # Graphique 3 : scores explicables comparés (légende en haut, noms horizontaux propres)
    with st.container(border=True):
        scored = [r for r in rows if r["recommendation_score"] is not None]
        if scored:
            df_score = pd.DataFrame(
                [
                    {
                        "Restaurant": r["name"].replace("Restaurant ", ""),
                        "Complétude": round(r["score_components"]["coverage"] * 100, 1),
                        "Fiabilité": round(r["score_components"]["reliability"] * 100, 1),
                        "Proximité": round(r["score_components"]["proximity"] * 100, 1),
                    }
                    for r in scored
                ]
            )
            fig_comp = go.Figure()
            fig_comp.add_bar(name="Complétude (%)", x=df_score["Restaurant"], y=df_score["Complétude"], marker_color=EMERALD)
            fig_comp.add_bar(name="Fiabilité (%)", x=df_score["Restaurant"], y=df_score["Fiabilité"], marker_color=CHAMPAGNE)
            fig_comp.add_bar(name="Proximité (%)", x=df_score["Restaurant"], y=df_score["Proximité"], marker_color="#4D7C6E")
            fig_comp.update_layout(
                barmode="group",
                height=390,
                yaxis=dict(title="Indice (%)", range=[0, 108], gridcolor="rgba(16,61,50,0.08)"),
                xaxis=dict(title="", tickangle=0, automargin=True),
            )
            st.plotly_chart(_style_fig(fig_comp, "Décomposition du score par restaurant", legend_top=True, left_margin=48, bottom_margin=48), use_container_width=True)
        else:
            st.info("Aucun score calculé pour l'instant (menus non analysés ou indisponibles).")

    # Résumé base locale
    try:
        stats = database_stats()
        st.caption(
            f"Historique SQLite local : {stats['searches']} recherche(s) enregistrée(s) · "
            f"{stats['restaurants']} restaurant(s) · {stats['menus']} menu(s) · {stats['menu_items']} plat(s)/extrait(s)."
        )
    except Exception:
        pass

    disclaimer()
