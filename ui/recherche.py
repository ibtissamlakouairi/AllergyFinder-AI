from uuid import uuid4
import streamlit as st
from database.db import save_search
from services.geolocation import CITY_PRESETS, RABAT_EXEMPLE, geocode_city, gps_widget, validate_coordinates
from services.restaurants import RestaurantSearchError, search_nearby
from ui.accueil import navigate
from ui.theme import disclaimer, page_header


def render():
    page_header(
        "ALLERGYFINDER AI / RECHERCHE",
        "Localiser & rechercher des restaurants",
        "Utilisez votre position GPS, recherchez une ville (Rabat, Casablanca, Marrakech, Paris…) ou ajustez "
        "les coordonnées manuellement pour explorer les restaurants à proximité.",
    )

    if "latitude_input" not in st.session_state:
        position = st.session_state.position
        st.session_state.latitude_input = position["latitude"] if position else RABAT_EXEMPLE[0]
    if "longitude_input" not in st.session_state:
        position = st.session_state.position
        st.session_state.longitude_input = position["longitude"] if position else RABAT_EXEMPLE[1]
    if "location_label" not in st.session_state:
        st.session_state.location_label = "Rabat (exemple par défaut)"

    # 1. Localisation
    with st.container(border=True):
        st.markdown("### 1. Position de recherche")
        loc_col1, loc_col2 = st.columns([1.2, 1.8])
        with loc_col1:
            st.caption("📍 **Option A — Géolocalisation GPS**")
            result = gps_widget()
            if isinstance(result, dict) and result.get("request_id") != st.session_state.get("gps_last_request"):
                st.session_state.gps_last_request = result.get("request_id")
                if result.get("ok"):
                    try:
                        lat, lon = validate_coordinates(result["latitude"], result["longitude"])
                        st.session_state.latitude_input = lat
                        st.session_state.longitude_input = lon
                        acc = result.get("accuracy")
                        label = f"Position GPS (±{acc} m)" if acc else "Position GPS"
                        st.session_state.location_label = label
                        st.session_state.position = {"latitude": lat, "longitude": lon, "source": "GPS", "accuracy": acc}
                        st.success(f"Position GPS récupérée : {lat:.5f}, {lon:.5f}")
                    except (KeyError, ValueError, TypeError):
                        st.warning("Position GPS non valide. Utilisez la recherche par ville.")
                else:
                    st.warning(result.get("error", "Position GPS indisponible."))

        with loc_col2:
            st.caption("🏙️ **Option B — Recherche par ville (secours instantané)**")
            c_sel, c_btn = st.columns([2.2, 1])
            city_query = c_sel.text_input(
                "Rechercher une ville",
                placeholder="Ex. Rabat, Casablanca, Marrakech, Fès, Paris…",
                label_visibility="collapsed",
                key="city_search_input",
            )
            if c_btn.button("Localiser la ville", use_container_width=True):
                try:
                    lat, lon, display, source = geocode_city(city_query)
                    st.session_state.latitude_input = lat
                    st.session_state.longitude_input = lon
                    st.session_state.location_label = display
                    st.session_state.position = {"latitude": lat, "longitude": lon, "source": source, "label": display}
                    st.success(f"Ville localisée : {display} ({lat:.4f}, {lon:.4f})")
                except ValueError as exc:
                    st.error(str(exc))

            # Raccourcis rapides villes pilotes (2 lignes propres sur largeur réduite)
            st.caption("Raccourcis rapides :")
            row1 = st.columns(3)
            for col, city in zip(row1, ["Rabat", "Rabat — Agdal", "Paris"]):
                short = city.replace("Rabat — ", "")
                if col.button(short, key=f"quick_city_{city}", use_container_width=True):
                    lat, lon = CITY_PRESETS[city]
                    st.session_state.latitude_input = lat
                    st.session_state.longitude_input = lon
                    st.session_state.location_label = city
                    st.session_state.position = {"latitude": lat, "longitude": lon, "source": "preset", "label": city}
                    st.rerun()
            row2 = st.columns(2)
            for col, city in zip(row2, ["Casablanca", "Marrakech"]):
                if col.button(city, key=f"quick_city_{city}", use_container_width=True):
                    lat, lon = CITY_PRESETS[city]
                    st.session_state.latitude_input = lat
                    st.session_state.longitude_input = lon
                    st.session_state.location_label = city
                    st.session_state.position = {"latitude": lat, "longitude": lon, "source": "preset", "label": city}
                    st.rerun()

        st.markdown("<div style='height:0.4rem;'></div>", unsafe_allow_html=True)
        a, b = st.columns(2)
        latitude = a.number_input("Latitude", min_value=-90.0, max_value=90.0, step=0.0001, format="%.6f", key="latitude_input")
        longitude = b.number_input("Longitude", min_value=-180.0, max_value=180.0, step=0.0001, format="%.6f", key="longitude_input")
        st.caption(
            f"Point de départ actuel : **{st.session_state.location_label}** ({latitude:.4f}, {longitude:.4f}). "
            "Les valeurs initiales correspondent à Rabat (exemple pilote), pas à votre position réelle."
        )

    # 2. Paramètres
    with st.container(border=True):
        st.markdown("### 2. Paramètres & filtres")
        radius = st.slider(
            "Rayon de recherche (mètres)",
            min_value=250,
            max_value=5000,
            value=1500,
            step=250,
            key="search_radius",
        )
        f1, f2 = st.columns(2)
        include_cafes = f1.checkbox("Inclure cafés & restauration rapide", value=False)
        max_results = f2.slider("Nombre maximal d'établissements", min_value=5, max_value=30, value=20, step=5)
        st.caption(
            "Source : OpenStreetMap (Overpass API avec repli automatique sur plusieurs miroirs et Nominatim). "
            "Aucune clé API requise ; votre profil allergique n'est jamais envoyé."
        )

        launch = st.button("Lancer la recherche", type="primary")
        if launch:
            try:
                lat, lon = validate_coordinates(latitude, longitude)
                with st.spinner("Recherche des restaurants à proximité…"):
                    restaurants = search_nearby(lat, lon, radius, include_cafes=include_cafes, limit=max_results)
                search_id = str(uuid4())
                st.session_state.position = {
                    "latitude": lat,
                    "longitude": lon,
                    "source": st.session_state.position.get("source", "manuel") if st.session_state.position else "manuel",
                    "label": st.session_state.location_label,
                }
                st.session_state.search = {
                    "search_id": search_id,
                    "label": st.session_state.location_label,
                    "latitude": lat,
                    "longitude": lon,
                    "radius_m": radius,
                    "mode": "real",
                    "restaurants": restaurants,
                    "menu_sources": {},
                }
                try:
                    save_search(search_id, lat, lon, radius, "real", len(restaurants), st.session_state.location_label)
                except Exception:
                    pass  # La recherche en session reste pleinement exploitable même si le disque est en lecture seule
                if restaurants:
                    st.success(f"{len(restaurants)} restaurant(s) trouvé(s) dans un rayon de {radius / 1000:g} km.")
                else:
                    st.info("Aucun établissement trouvé dans ce rayon. Essayez d'élargir le rayon ou de changer de ville.")
            except (ValueError, RestaurantSearchError) as exc:
                st.session_state.search = None
                st.error(str(exc))

    if st.session_state.search is not None:
        saved = st.session_state.search
        st.markdown(
            f"**Dernière recherche prête :** {len(saved['restaurants'])} restaurant(s) · "
            f"rayon {saved['radius_m'] / 1000:g} km · source *OpenStreetMap (réel)*."
        )
        st.button("Voir les résultats", type="primary", on_click=navigate, args=("Résultats",))

    disclaimer()
