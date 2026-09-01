"""
Génération de brouillons de Known Error à partir des candidats détectés.

Un Known Error documente une cause identifiée (même provisoirement) pour
qu'un support N1 puisse réagir vite si le même symptôme réapparaît, sans
réinvestiguer de zéro — c'est le principe de la KEDB.

Ce module NE CLÔTURE PAS le cycle : chaque entrée générée a le statut
"DRAFT - à valider" et un champ workaround vide. La validation humaine
(confirmation de la cause, rédaction du contournement) reste un point de
passage obligé avant qu'un Known Error ne soit considéré comme fiable —
conformément au principe déjà appliqué dans engine/audit_engine.py où le
LLM n'est jamais seul décisionnaire.
"""

import csv
import os
from datetime import datetime


def generate_known_errors(candidates: list[dict], hypotheses: dict) -> list[dict]:
    """
    Pour chaque candidat, génère une entrée de brouillon Known Error,
    enrichie de l'hypothèse de cause associée (voir cause_hypothesis.py).

    `hypotheses` est un dict {candidate_id: hypothesis_dict}.
    """
    known_errors = []

    for candidate in candidates:
        cid = candidate["candidate_id"]
        hypothesis = hypotheses.get(cid, {})

        known_errors.append({
            "known_error_id": f"KE-{cid}",
            "created_at": datetime.now().isoformat(),
            "status": "DRAFT - à valider par un Gestionnaire de Problèmes",
            "linked_candidate": cid,
            "rule_applied": candidate["rule_applied"],
            "occurrences": candidate["occurrences"],
            "tickets_impacted": ", ".join(candidate["tickets_impacted"]),
            "cause_hypothesis_category": hypothesis.get("hypothesis_category", "Non renseigné"),
            "cause_hypothesis_summary": hypothesis.get("hypothesis_summary", ""),
            "hypothesis_confidence": hypothesis.get("confidence", "low"),
            "recommended_rca_method": hypothesis.get("recommended_rca_method", ""),
            "hypothesis_validated_by_human": hypothesis.get("validated_by_human", False),
            "workaround": "",  # à compléter lors de la revue de problèmes
        })

    return known_errors


def save_known_errors(known_errors: list[dict], output_path: str) -> None:
    """Sauvegarde le registre de Known Errors en CSV (format KEDB simplifié)."""
    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    if not known_errors:
        print("  Aucun Known Error à générer sur ce lot.")
        return

    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=known_errors[0].keys())
        writer.writeheader()
        writer.writerows(known_errors)

    print(f"  Registre Known Error sauvegardé : {output_path}")


def print_known_errors(known_errors: list[dict]) -> None:
    """Affiche un résumé lisible des Known Errors générés."""
    print("\n" + "=" * 55)
    print("  BROUILLONS KNOWN ERROR (KEDB)")
    print("=" * 55)

    if not known_errors:
        print("  Aucun brouillon généré.")
        return

    for ke in known_errors:
        print(f"\n  [{ke['known_error_id']}] Statut : {ke['status']}")
        print(f"    Cause (hypothèse) : {ke['cause_hypothesis_category']}"
              f" — confiance {ke['hypothesis_confidence']}")
        print(f"    Résumé            : {ke['cause_hypothesis_summary']}")
        print(f"    Méthode RCA conseillée : {ke['recommended_rca_method']}")
        print(f"    Workaround        : (à compléter en revue de problèmes)")
