"""
POC Neuro-symbolique — Audit ITGC automatisé par IA hybride
Autrice : Yousra Riouch
Description : Système hybride LLM + moteur de règles symboliques
              pour la vérification automatique de contrôles ITGC.
"""

import json
import sys
import os

# ── Imports des modules ────────────────────────────────────────────────────
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from llm.extractor import extract_ticket_info
from rules.itgc_rules import apply_rules
from engine.audit_engine import run_audit, save_log, print_summary
from problem_management.candidate_detector import detect_candidates, print_candidates
from problem_management.cause_hypothesis import suggest_cause_hypothesis
from problem_management.known_error_register import (
    generate_known_errors, save_known_errors, print_known_errors
)


def main():
    print("\n" + "="*55)
    print("  POC NEURO-SYMBOLIQUE — AUDIT ITGC")
    print("  + COUCHE PROBLEM MANAGEMENT")
    print("  LLM (Claude) + Moteur de règles symboliques")
    print("="*55)

    # ── Chargement des tickets ─────────────────────────────────────────────
    data_path = os.path.join(os.path.dirname(__file__), "data", "tickets.json")
    with open(data_path, "r", encoding="utf-8") as f:
        tickets = json.load(f)

    print(f"\n  {len(tickets)} tickets chargés.\n")
    print("  PHASE 1 — Extraction LLM + vérification des règles ITGC :")
    print("-"*55)

    # ── PHASE 1 : Audit ITGC (incident/change -> conformité) ───────────────
    audit_log = run_audit(
        tickets=tickets,
        extractor=extract_ticket_info,
        rule_engine=apply_rules
    )

    output_dir = os.path.join(os.path.dirname(__file__), "output")
    save_log(audit_log, os.path.join(output_dir, "audit_log.csv"))
    print_summary(audit_log)

    # ── PHASE 2 : Problem Management (candidats -> hypothèse -> KEDB) ──────
    print("\n" + "-"*55)
    print("  PHASE 2 — Détection des candidats au Problem Management :")
    print("-"*55)

    candidates = detect_candidates(audit_log)
    print_candidates(candidates)

    hypotheses = {}
    if candidates:
        print("\n" + "-"*55)
        print("  Génération des hypothèses de cause (LLM, non-décisionnel) :")
        print("-"*55)
        for c in candidates:
            print(f"  → Analyse de {c['candidate_id']}...", end=" ")
            hypothesis = suggest_cause_hypothesis(c)
            hypotheses[c["candidate_id"]] = hypothesis
            print(hypothesis.get("hypothesis_category", "?"))

    known_errors = generate_known_errors(candidates, hypotheses)
    save_known_errors(known_errors, os.path.join(output_dir, "known_errors.csv"))
    print_known_errors(known_errors)

    print("\n" + "="*55)
    print("  Projet : POC ITGC neuro-symbolique + Problem Management")
    print("  Stack  : Python · API Claude · Règles symboliques")
    print("  Autrice : Yousra Riouch — 2026")
    print("="*55 + "\n")


if __name__ == "__main__":
    main()
