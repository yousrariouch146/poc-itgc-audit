"""
Orchestrateur du POC neuro-symbolique ITGC.
Combine l'extraction LLM et le moteur de règles symboliques,
puis logue chaque décision avec sa justification.
"""

import csv
import json
import os
from datetime import datetime


def run_audit(tickets: list[dict], extractor, rule_engine) -> list[dict]:
    """
    Pour chaque ticket :
    1. Extraction LLM des informations structurées
    2. Application des règles ITGC symboliques
    3. Log de la décision avec traçabilité complète
    """
    audit_log = []

    for ticket in tickets:
        ticket_id = ticket.get("id", "UNKNOWN")
        raw_text = ticket.get("raw_text", "")

        print(f"  → Traitement {ticket_id}...", end=" ")

        # ── Couche 1 : Extraction LLM ──────────────────────────────────────
        extracted = extractor(raw_text)
        extraction_error = extracted.get("error")

        # ── Couche 2 : Règles symboliques ──────────────────────────────────
        if extraction_error:
            rule_results = [{
                "rule": "N/A",
                "verdict": None,
                "justification": f"Extraction LLM échouée : {extraction_error}"
            }]
        else:
            rule_results = rule_engine(extracted)

        # ── Couche 3 : Log de traçabilité ──────────────────────────────────
        for result in rule_results:
            log_entry = {
                "timestamp": datetime.now().isoformat(),
                "ticket_id": ticket_id,
                # Données brutes
                "raw_text_excerpt": raw_text[:80] + "..." if len(raw_text) > 80 else raw_text,
                # Extraction LLM
                "llm_ticket_type": extracted.get("ticket_type"),
                "llm_priority": extracted.get("priority"),
                "llm_resolution_hours": extracted.get("resolution_hours"),
                "llm_has_approval": extracted.get("has_approval"),
                "llm_confidence": extracted.get("extraction_confidence"),
                "llm_notes": extracted.get("notes"),
                # Règle appliquée
                "rule_applied": result.get("rule"),
                # Verdict
                "verdict": result.get("verdict"),
                "justification": result.get("justification"),
            }
            audit_log.append(log_entry)

        verdict_display = "✓" if all(
            r.get("verdict") for r in rule_results
        ) else "✗"
        print(f"{verdict_display}")

    return audit_log


def save_log(audit_log: list[dict], output_path: str) -> None:
    """Sauvegarde le log d'audit en CSV."""
    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    if not audit_log:
        print("Aucun résultat à sauvegarder.")
        return

    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=audit_log[0].keys())
        writer.writeheader()
        writer.writerows(audit_log)

    print(f"\n  Log sauvegardé : {output_path}")


def print_summary(audit_log: list[dict]) -> None:
    """Affiche un résumé des résultats d'audit."""
    total = len(audit_log)
    conformes = sum(1 for e in audit_log if e["verdict"] is True)
    non_conformes = sum(1 for e in audit_log if e["verdict"] is False)
    inconnus = sum(1 for e in audit_log if e["verdict"] is None)

    print("\n" + "="*55)
    print("  RÉSUMÉ DE L'AUDIT ITGC")
    print("="*55)
    print(f"  Contrôles effectués  : {total}")
    print(f"  Conformes            : {conformes} ✓")
    print(f"  Non conformes        : {non_conformes} ✗")
    print(f"  Non concluants       : {inconnus} ?")
    print("="*55)

    print("\n  DÉTAIL DES NON-CONFORMITÉS :")
    for entry in audit_log:
        if entry["verdict"] is False:
            print(f"  [{entry['ticket_id']}] {entry['rule_applied']} — {entry['justification']}")
