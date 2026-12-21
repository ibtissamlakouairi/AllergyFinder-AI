"""Assistant IA local explicable pour AllergyFinder AI.

Répond strictement à partir des données analysées en session (aucune invention de plat ni garantie médicale).
"""
from ai.allergen_detection import profile_terms
from ai.preprocessing import normalize

SAFETY_REMINDER = (
    "⚠️ *Rappel important : l'absence d'un allergène dans un texte ne prouve jamais son absence réelle "
    "en cuisine. Confirmez toujours auprès du restaurant (ingrédients cachés et contaminations croisées).*"
)


def answer_question(question, analyzed_restaurants, profile):
    """Produit une réponse structurée et vérifiable à partir des résultats disponibles."""
    q = normalize(question)
    chosen = profile_terms(profile)

    if not q:
        return "Posez-moi une question sur les restaurants trouvés, les menus analysés ou vos allergènes."

    if not analyzed_restaurants:
        return (
            "Aucune recherche de restaurants n'est encore chargée dans la session. "
            "Commencez par configurer votre profil puis lancer une recherche dans l'onglet **Recherche**.\n\n"
            + SAFETY_REMINDER
        )

    analyzed = [r for r in analyzed_restaurants if r["analysis_status"] == "analyzed"]
    unavailable = [r for r in analyzed_restaurants if r["analysis_status"] != "analyzed"]

    # Question sur le profil
    if any(k in q for k in ("profil", "allergie", "allergene selectionne", "mon compte")):
        if chosen:
            return (
                f"Votre profil actif contient **{len(chosen)} élément(s)** : "
                f"{', '.join(f'**{c}**' for c in chosen)}.\n\n"
                f"Sur {len(analyzed_restaurants)} restaurant(s) affiché(s), {len(analyzed)} disposent d'un menu analysé "
                f"et {len(unavailable)} ont un menu indisponible ou non encore analysé.\n\n"
                + SAFETY_REMINDER
            )
        return (
            "Votre profil allergique ne contient actuellement aucun allergène. "
            "Rendez-vous dans **Profil allergique** pour personnaliser l'analyse.\n\n"
            + SAFETY_REMINDER
        )

    # Question sur les menus manquants / indisponibles / fiabilité
    if any(k in q for k in ("indisponible", "manquant", "fiabil", "source", "incomplet", "incertain")):
        lines = [
            f"Sur **{len(analyzed_restaurants)}** restaurant(s) :\n",
            f"- **{len(analyzed)}** avec menu récupéré et analysé",
            f"- **{len(unavailable)}** avec menu indisponible ou non analysé (non considérés comme compatibles par défaut)",
        ]
        if analyzed:
            lines.append("\n**Fiabilité par établissement analysé :**")
            for r in analyzed[:8]:
                comp = r["score_components"]
                lines.append(
                    f"- **{r['name']}** : fiabilité {comp['reliability']:.0%} ({r['reliability_label']}), "
                    f"informations manquantes {comp['missing_ratio']:.0%}"
                )
        lines.append("\n" + SAFETY_REMINDER)
        return "\n".join(lines)

    # Question sur les plats/allergènes à éviter ou détectés
    if any(k in q for k in ("eviter", "danger", "risque", "alerte", "detecte", "contient", "trace")):
        flagged = []
        for r in analyzed:
            for item in r["menu"]:
                if item["status"] in ("mention_detected", "uncertain_claim"):
                    terms = ", ".join(sorted({f["allergene"] for f in item["profile_findings"]}))
                    est = ", ".join(sorted({f["allergene"] for f in item.get("estimated_profile_findings", [])}))
                    detail = f"déclaré : {terms}" if terms else ""
                    if est:
                        detail += (" | " if detail else "") + f"estimé : {est}"
                    flagged.append(f"- **{r['name']}** — *{item['plat']}* ({detail})")
        if not chosen:
            return "Sélectionnez d'abord au moins un allergène dans **Profil allergique**.\n\n" + SAFETY_REMINDER
        if not flagged:
            return (
                "Aucune mention explicite des allergènes de votre profil n'a été relevée dans les menus actuellement analysés. "
                "Cela ne signifie **pas** que les plats sont exempts d'allergènes.\n\n"
                + SAFETY_REMINDER
            )
        header = f"J'ai identifié **{len(flagged)}** plat(s) ou extrait(s) nécessitant une vigilance vis-à-vis de votre profil ({', '.join(chosen)}) :\n"
        return header + "\n".join(flagged[:12]) + (
            f"\n*(… et {len(flagged) - 12} autre(s) entrée(s) visibles dans Détails du restaurant.)*"
            if len(flagged) > 12 else ""
        ) + "\n\n" + SAFETY_REMINDER

    # Question sur un restaurant précis cité dans la question
    for r in analyzed_restaurants:
        if normalize(r["name"]) in q:
            if r["analysis_status"] != "analyzed":
                return (
                    f"Le menu de **{r['name']}** n'est actuellement pas disponible ou n'a pas encore été analysé. "
                    "Impossible d'évaluer ses plats.\n\n" + SAFETY_REMINDER
                )
            lines = [
                f"**{r['name']}** ({r['cuisine']} · {r['distance_km']:.2f} km) — Score info : **{r['recommendation_score']:.1f}/100**",
                f"Fiabilité : {r['reliability_label']} | Plats/extraits : {len(r['menu'])}",
                f"Répartition : {r['counts']['mention_detected']} alerte(s), {r['counts']['uncertain_claim']} à vérifier, "
                f"{r['counts']['not_mentioned']} sans mention profil, {r['counts']['insufficient']} info insuffisante.",
            ]
            if r.get("detected_allergens"):
                lines.append(f"Allergènes du profil **déclarés** : {', '.join(r['detected_allergens'])}.")
            if r.get("estimated_allergens"):
                lines.append(f"Allergènes du profil **estimés par l'IA** : {', '.join(r['estimated_allergens'])}.")
            lines.append("\n" + SAFETY_REMINDER)
            return "\n".join(lines)

    # Recommandation générale / comparaison / quel restaurant choisir
    if any(k in q for k in ("quel", "recommand", "meilleur", "choisir", "class", "compar", "plus proche")):
        if not analyzed:
            return (
                "Aucun menu n'a encore été récupéré et analysé pour comparer les établissements. "
                "Dans **Résultats**, lancez l'analyse des menus pour obtenir un classement explicable.\n\n"
                + SAFETY_REMINDER
            )
        top = analyzed[:3]
        lines = ["Voici les **restaurants les mieux documentés** selon votre profil et la fiabilité des données :\n"]
        for i, r in enumerate(top, 1):
            lines.append(
                f"{i}. **{r['name']}** — Score info **{r['recommendation_score']:.1f}/100** "
                f"({r['distance_km']:.2f} km · {r['reliability_label']}) : "
                f"{r['counts']['not_mentioned']} plat(s) sans mention du profil, "
                f"{r['counts']['mention_detected']} avec allergène déclaré."
            )
        lines.append(
            "\n*Le classement mesure la qualité documentaire et la correspondance textuelle, "
            "jamais une sécurité médicale.*"
        )
        lines.append("\n" + SAFETY_REMINDER)
        return "\n".join(lines)

    # Réponse générique utile
    return (
        f"Je dispose de **{len(analyzed_restaurants)}** restaurant(s) en session "
        f"(dont **{len(analyzed)}** avec menu analysé) pour le profil "
        f"**{', '.join(chosen) if chosen else 'non renseigné'}**.\n\n"
        "Vous pouvez me demander par exemple :\n"
        "- *« Quels restaurants sont les mieux documentés ? »*\n"
        "- *« Quels plats contiennent des allergènes de mon profil ? »*\n"
        "- *« Quelle est la fiabilité des sources et quelles infos manquent ? »*\n"
        "- *« Parle-moi de [Nom du restaurant] »*\n\n"
        + SAFETY_REMINDER
    )
