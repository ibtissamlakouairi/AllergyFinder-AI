import streamlit as st
from ai.assistant import answer_question
from ai.recommendation import analyze_restaurants
from ui.accueil import navigate
from ui.theme import disclaimer, page_header

SUGGESTIONS = [
    "Quels restaurants sont les mieux documentés ?",
    "Quels plats contiennent des allergènes de mon profil ?",
    "Quelle est la fiabilité des sources et quelles infos manquent ?",
    "Quel est mon profil allergique actif ?",
]


def render():
    page_header(
        "ALLERGYFINDER AI / ASSISTANT IA",
        "Assistant d'analyse des menus",
        "Posez vos questions sur les restaurants trouvés, les allergènes détectés et la fiabilité des sources. "
        "L'assistant répond exclusivement à partir des données analysées en session et signale chaque incertitude.",
    )

    search = st.session_state.search
    analyzed = (
        analyze_restaurants(
            search["restaurants"], search.get("menu_sources", {}), st.session_state.profile, search["radius_m"]
        )
        if search and search.get("restaurants")
        else []
    )

    if "assistant_history" not in st.session_state:
        st.session_state.assistant_history = []

    st.caption("Questions rapides :")
    scols = st.columns(2)
    for i, suggestion in enumerate(SUGGESTIONS):
        if scols[i % 2].button(suggestion, key=f"sugg_{i}", use_container_width=True):
            reply = answer_question(suggestion, analyzed, st.session_state.profile)
            st.session_state.assistant_history.append(("user", suggestion))
            st.session_state.assistant_history.append(("assistant", reply))
            st.rerun()

    for role, content in st.session_state.assistant_history:
        with st.chat_message(role):
            st.markdown(content)

    prompt = st.chat_input("Ex. Compare les restaurants analysés ou signale les plats avec du lait…")
    if prompt:
        reply = answer_question(prompt, analyzed, st.session_state.profile)
        st.session_state.assistant_history.append(("user", prompt))
        st.session_state.assistant_history.append(("assistant", reply))
        with st.chat_message("user"):
            st.markdown(prompt)
        with st.chat_message("assistant"):
            st.markdown(reply)

    if not analyzed:
        st.info("Aucune recherche active. Effectuez une recherche pour obtenir des réponses personnalisées.")
        st.button("Aller à la recherche", type="primary", on_click=navigate, args=("Recherche",))

    if st.session_state.assistant_history:
        if st.button("Effacer la conversation"):
            st.session_state.assistant_history = []
            st.rerun()

    st.caption(
        "Mode local déterministe et explicable (aucune clé API requise ; aucune donnée personnelle envoyée "
        "vers un service d'IA externe)."
    )
    disclaimer()
