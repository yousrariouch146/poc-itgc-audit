"""
Détection des incidents "candidats" au processus de gestion des problèmes.

Principe (aligné sur la pratique ITIL Problem Management) : un incident
individuel ne justifie pas systématiquement une RCA. Un ticket devient
"candidat" quand il atteint un seuil de récurrence, de sévérité ou
d'impact business — c'est ce triage qui est modélisé ici, de façon
100% symbolique et déterministe (pas de LLM à cette étape : le triage
candidat/non-candidat doit rester auditable et reproductible).
"""

from collections import defaultdict


# ─── Pondération de sévérité par règle ITGC ────────────────────────────────
# Reflète l'impact business si le contrôle échoue, pas seulement la priorité
# technique du ticket source.
SEVERITY_WEIGHTS = {
    "SLA_P1": 3,             # Incident critique : impact fort par occurrence
    "SLA_P2": 2,             # Incident majeur
    "CHANGE_APPROVAL": 3,    # Violation de séparation des tâches : risque élevé
                             # même sur une seule occurrence
}

# Seuil de récurrence à partir duquel une règle devient candidate
# même à sévérité modérée (ex : SLA_P2 répété plusieurs fois)
RECURRENCE_THRESHOLD = 2

# Seuil de sévérité cumulée à partir duquel une règle devient candidate
# même sur une seule occurrence (ex : CHANGE_APPROVAL, jamais tolérable)
SEVERITY_THRESHOLD = 3


def detect_candidates(audit_log: list[dict]) -> list[dict]:
    """
    Analyse le journal d'audit ITGC et identifie les règles non conformes
    qui constituent des "candidats" au Problem Management.

    Critères (cumulatifs, reflétant explicitement la fiche de poste
    "récurrence, sévérité, impact") :
      - récurrence >= RECURRENCE_THRESHOLD, OU
      - sévérité cumulée >= SEVERITY_THRESHOLD

    Retourne une liste de candidats, triée par sévérité décroissante.
    """
    non_conformites = [e for e in audit_log if e.get("verdict") is False]

    grouped = defaultdict(list)
    for entry in non_conformites:
        grouped[entry["rule_applied"]].append(entry)

    candidates = []
    for rule, entries in grouped.items():
        occurrences = len(entries)
        weight = SEVERITY_WEIGHTS.get(rule, 1)
        severity_score = occurrences * weight

        is_recurrent = occurrences >= RECURRENCE_THRESHOLD
        is_severe = severity_score >= SEVERITY_THRESHOLD

        if not (is_recurrent or is_severe):
            continue  # ticket isolé, faible impact -> reste un simple incident

        triggers = []
        if is_recurrent:
            triggers.append(f"récurrence ({occurrences} occurrences)")
        if is_severe:
            triggers.append(f"sévérité cumulée ({severity_score})")

        candidates.append({
            "candidate_id": f"PRB-{rule}",
            "rule_applied": rule,
            "occurrences": occurrences,
            "severity_score": severity_score,
            "trigger_criteria": " + ".join(triggers),
            "tickets_impacted": [e["ticket_id"] for e in entries],
            "sample_justifications": [e["justification"] for e in entries],
        })

    candidates.sort(key=lambda c: c["severity_score"], reverse=True)
    return candidates


def print_candidates(candidates: list[dict]) -> None:
    """Affiche un résumé lisible des candidats détectés."""
    print("\n" + "=" * 55)
    print("  CANDIDATS AU PROBLEM MANAGEMENT")
    print("=" * 55)

    if not candidates:
        print("  Aucun candidat détecté sur ce lot de tickets.")
        print("  (seuils : récurrence >= {} ou sévérité >= {})".format(
            RECURRENCE_THRESHOLD, SEVERITY_THRESHOLD
        ))
        return

    for c in candidates:
        print(f"\n  [{c['candidate_id']}] Règle : {c['rule_applied']}")
        print(f"    Déclencheur   : {c['trigger_criteria']}")
        print(f"    Tickets liés  : {', '.join(c['tickets_impacted'])}")
        print(f"    Score sévérité: {c['severity_score']}")
