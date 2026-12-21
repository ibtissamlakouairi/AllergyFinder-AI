"""Carte interactive Folium assortie à l'identité visuelle AllergyFinder AI.

Les marqueurs distinguent la disponibilité et la présence de mentions textuelles, jamais une sécurité médicale.
"""
from html import escape

_COLORS = {
    "mention_flagged": "#9B2C2C",   # Rouge profond accessible : allergène du profil déclaré
    "uncertain": "#B7791F",         # Ambre doré : traces/ambiguïté/estimation à vérifier
    "no_mention": "#103D32",        # Vert émeraude : analysé, aucune mention profil relevée
    "unavailable": "#64748B",       # Ardoise : menu indisponible ou non analysé
}


def _safe_text(val):
    return escape(str(val or "")).replace("`", "&#96;").replace("$", "&#36;")


def _marker_style(r):
    if r.get("analysis_status") != "analyzed":
        return "gray", _COLORS["unavailable"], "Menu indisponible" if r.get("analysis_status") == "unavailable" else "Menu non analysé"
    counts = r.get("counts") or {}
    if counts.get("mention_detected", 0) > 0:
        return "darkred", _COLORS["mention_flagged"], "Allergène(s) du profil déclaré(s)"
    if counts.get("uncertain_claim", 0) > 0:
        return "orange", _COLORS["uncertain"], "Mention / estimation à vérifier"
    return "darkgreen", _COLORS["no_mention"], "Analysé — aucun allergène profil mentionné"


def make_map(latitude, longitude, restaurants, radius_m):
    import folium

    map_ = folium.Map(
        location=[latitude, longitude],
        zoom_start=14,
        tiles="OpenStreetMap",
        control_scale=True,
    )

    folium.Circle(
        radius=radius_m,
        location=[latitude, longitude],
        color="#103D32",
        fill=True,
        fill_color="#103D32",
        fill_opacity=0.06,
        weight=2,
        dash_array="6,4",
        tooltip="Zone de recherche approximative",
    ).add_to(map_)

    folium.Marker(
        [latitude, longitude],
        tooltip="Votre position / centre de recherche",
        popup=folium.Popup(
            "<div style='font-family:Poppins,sans-serif;color:#202A25;'>"
            "<b style='color:#103D32;'>Centre de recherche</b><br>"
            f"<span style='font-size:12px;'>{latitude:.4f}, {longitude:.4f} · Rayon {radius_m/1000:g} km</span>"
            "</div>",
            max_width=230,
        ),
        icon=folium.Icon(color="cadetblue", icon="crosshairs", prefix="fa"),
    ).add_to(map_)

    for r in restaurants:
        name = _safe_text(r["name"])
        cuisine = _safe_text(r.get("cuisine", "Non renseignée"))
        demo = r.get("source") == "demo"
        label = "FICTIF — " if demo else ""
        folium_color, hex_color, state_text = _marker_style(r)
        score = r.get("recommendation_score")
        score_line = f"<br><span style='font-size:12px;'><b>Score info :</b> {score:.1f}/100</span>" if score is not None else ""
        detected = r.get("detected_allergens") or []
        allergen_line = (
            f"<br><span style='font-size:11px;color:#9B2C2C;'>Déclarés : {_safe_text(', '.join(detected))}</span>"
            if detected else ""
        )
        popup_html = (
            "<div style='font-family:Poppins,system-ui,sans-serif;color:#202A25;min-width:190px;'>"
            f"<div style='font-weight:700;font-size:13px;color:#103D32;'>{label}{name}</div>"
            f"<div style='font-size:11px;color:#5A6560;margin:2px 0 6px;'>{cuisine} · {r['distance_km']:.2f} km à vol d'oiseau</div>"
            f"<span style='display:inline-block;padding:2px 8px;border-radius:10px;background:{hex_color};color:#fff;font-size:11px;'>"
            f"{state_text}</span>"
            f"{score_line}{allergen_line}"
            "<div style='font-size:10px;color:#7A827E;margin-top:6px;'>Analyse textuelle — non garantie médicalement.</div>"
            "</div>"
        )
        folium.Marker(
            [r["latitude"], r["longitude"]],
            tooltip=f"{label}{name} ({r['distance_km']:.2f} km)",
            popup=folium.Popup(popup_html, max_width=270),
            icon=folium.Icon(color=folium_color, icon="cutlery", prefix="fa"),
        ).add_to(map_)

    # Légende intégrée en bas à droite (aucun chevauchement avec l'échelle Leaflet en bas à gauche)
    legend_html = """
    <div style="
        position: fixed; bottom: 32px; right: 16px; z-index: 9999;
        background: rgba(248, 245, 237, 0.96); border: 1px solid #C5A46D;
        border-radius: 10px; padding: 9px 12px; font-family: system-ui, sans-serif;
        font-size: 11px; color: #202A25; box-shadow: 0 4px 14px rgba(16,61,50,0.14);
    ">
      <div style="font-weight:700;color:#103D32;margin-bottom:4px;">Légende (mentions textuelles)</div>
      <div><span style="color:#103D32;">●</span> Aucune mention du profil (à confirmer)</div>
      <div><span style="color:#B7791F;">●</span> Ambiguïté / estimation à vérifier</div>
      <div><span style="color:#9B2C2C;">●</span> Allergène déclaré</div>
      <div><span style="color:#64748B;">●</span> Indisponible / non analysé</div>
    </div>
    """
    map_.get_root().html.add_child(folium.Element(legend_html))
    if restaurants:
        points = [[latitude, longitude]] + [[r["latitude"], r["longitude"]] for r in restaurants]
        if max(p[1] for p in points) - min(p[1] for p in points) < 180:
            map_.fit_bounds(points, padding=(40, 40), max_zoom=15)
    return map_
