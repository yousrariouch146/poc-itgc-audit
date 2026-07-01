"""
Moteur de règles ITGC symboliques.
Chaque règle retourne : (verdict: bool, règle_appliquée: str, justification: str)
"""

# ─── Seuils SLA (en heures) ───────────────────────────────────────────────
SLA_RULES = {
    "P1": 4.0,   # Incident critique : résolution < 4h
    "P2": 8.0,   # Incident majeur   : résolution < 8h
}


def check_sla(priority: str, resolution_hours: float | None) -> dict:
    """Vérifie le respect du SLA selon la priorité."""
    rule = f"SLA_{priority}"

    if priority not in SLA_RULES:
        return {
            "rule": rule,
            "verdict": None,
            "justification": f"Priorité '{priority}' non couverte par les règles SLA."
        }

    seuil = SLA_RULES[priority]

    if resolution_hours is None:
        return {
            "rule": rule,
            "verdict": False,
            "justification": f"Incident {priority} non résolu — SLA de {seuil}h non respecté (résolution manquante)."
        }

    conforme = resolution_hours <= seuil
    return {
        "rule": rule,
        "verdict": conforme,
        "justification": (
            f"Résolution en {resolution_hours}h — SLA {priority} ({seuil}h) {'respecté ✓' if conforme else 'dépassé ✗'}."
        )
    }


def check_change_approval(has_approval: bool | None) -> dict:
    """Vérifie qu'un changement dispose d'une approbation documentée."""
    rule = "CHANGE_APPROVAL"

    if has_approval is None:
        return {
            "rule": rule,
            "verdict": False,
            "justification": "Statut d'approbation non renseigné — contrôle non concluant."
        }

    return {
        "rule": rule,
        "verdict": has_approval,
        "justification": (
            "Approbation documentée ✓" if has_approval
            else "Changement déployé sans approbation documentée ✗ — violation ITGC (séparation des tâches)."
        )
    }


def apply_rules(extracted: dict) -> list[dict]:
    """
    Applique toutes les règles ITGC pertinentes
    en fonction des données extraites par le LLM.
    Retourne une liste de résultats de contrôle.
    """
    results = []
    priority = extracted.get("priority")
    resolution_hours = extracted.get("resolution_hours")
    ticket_type = extracted.get("ticket_type", "INCIDENT")
    has_approval = extracted.get("has_approval")

    if ticket_type == "CHANGE":
        results.append(check_change_approval(has_approval))
    elif priority in ("P1", "P2"):
        results.append(check_sla(priority, resolution_hours))
    else:
        results.append({
            "rule": "UNKNOWN",
            "verdict": None,
            "justification": f"Type ou priorité non reconnu(e) : type={ticket_type}, priority={priority}."
        })

    return results
