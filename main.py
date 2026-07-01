"""
POC Neuro-symbolique — Audit ITGC automatisé par IA hybride
Auteur : Yousra Riouch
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


def main():
    print("\n" + "="*55)
    print("  POC NEURO-SYMBOLIQUE — AUDIT ITGC")
    print("  LLM (Claude) + Moteur de règles symboliques")
    print("="*55)

    # ── Chargement des tickets ─────────────────────────────────────────────
    data_path = os.path.join(os.path.dirname(__file__), "data", "tickets.json")
    with open(data_path, "r", encoding="utf-8") as f:
        tickets = json.load(f)

    print(f"\n  {len(tickets)} tickets chargés.\n")
    print("  Extraction LLM + vérification des règles ITGC :")
    print("-"*55)

    # ── Lancement de l'audit ───────────────────────────────────────────────
    audit_log = run_audit(
        tickets=tickets,
        extractor=extract_ticket_info,
        rule_engine=apply_rules
    )

    # ── Sauvegarde du log ─────────────────────────────────────────────────
    output_path = os.path.join(
        os.path.dirname(__file__), "output", "audit_log.csv"
    )
    save_log(audit_log, output_path)

    # ── Résumé ────────────────────────────────────────────────────────────
    print_summary(audit_log)

    print("\n  Projet : POC ITGC neuro-symbolique")
    print("  Stack  : Python · API Claude · Règles symboliques")
    print("  Auteur : Yousra Riouch — 2026\n")


if __name__ == "__main__":
    main()
