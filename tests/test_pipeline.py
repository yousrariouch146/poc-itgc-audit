"""
Suite de tests du POC — valide la logique métier (règles ITGC + détection
de candidats + génération de Known Error) indépendamment de la
disponibilité ou du coût de l'API Claude, via des mocks de la couche LLM.

Lancer avec : python3 -m unittest tests.test_pipeline -v
"""

import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from rules.itgc_rules import apply_rules, check_sla, check_change_approval
from engine.audit_engine import run_audit
from problem_management.candidate_detector import detect_candidates
from problem_management.known_error_register import generate_known_errors


def load_tickets():
    path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "data", "tickets.json"
    )
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def mock_extractor_factory(tickets):
    """Simule l'extraction LLM à partir des champs expected_* du jeu de test."""
    def mock_extractor(raw_text: str) -> dict:
        for t in tickets:
            if t["raw_text"] == raw_text:
                is_change = "has_approval" in t
                return {
                    "ticket_type": "CHANGE" if is_change else "INCIDENT",
                    "priority": None if is_change else t["expected_priority"],
                    "resolution_hours": t.get("expected_resolution_hours"),
                    "team": "Mock Team",
                    "has_approval": t.get("has_approval"),
                    "extraction_confidence": "high",
                    "notes": "Mock extraction pour test.",
                }
        return {"error": "ticket introuvable dans le mock"}
    return mock_extractor


class TestRulesEngine(unittest.TestCase):
    """Tests unitaires du moteur de règles symboliques (aucune dépendance API)."""

    def test_sla_p1_respecte(self):
        result = check_sla("P1", 3.5)
        self.assertTrue(result["verdict"])

    def test_sla_p1_depasse(self):
        result = check_sla("P1", 6.5)
        self.assertFalse(result["verdict"])

    def test_sla_non_resolu_est_non_conforme(self):
        result = check_sla("P1", None)
        self.assertFalse(result["verdict"])

    def test_change_avec_approbation(self):
        result = check_change_approval(True)
        self.assertTrue(result["verdict"])

    def test_change_sans_approbation(self):
        result = check_change_approval(False)
        self.assertFalse(result["verdict"])

    def test_change_approbation_non_renseignee_est_non_conforme(self):
        # Principe de prudence : une absence d'info sur l'approbation
        # ne doit jamais être traitée comme conforme par défaut.
        result = check_change_approval(None)
        self.assertFalse(result["verdict"])


class TestFullPipeline(unittest.TestCase):
    """Tests d'intégration du pipeline complet, avec extraction LLM mockée."""

    @classmethod
    def setUpClass(cls):
        cls.tickets = load_tickets()
        mock_extractor = mock_extractor_factory(cls.tickets)
        cls.audit_log = run_audit(
            tickets=cls.tickets, extractor=mock_extractor, rule_engine=apply_rules
        )
        cls.candidates = detect_candidates(cls.audit_log)

    def test_nombre_de_controles_egal_au_nombre_de_tickets(self):
        self.assertEqual(len(self.audit_log), len(self.tickets))

    def test_non_conformites_attendues_sur_jeu_de_test(self):
        non_conformes = {e["ticket_id"] for e in self.audit_log if e["verdict"] is False}
        self.assertEqual(non_conformes, {"INC002", "INC003", "INC005", "INC006", "CHG002"})

    def test_candidats_detectes_sur_jeu_de_test(self):
        ids = {c["candidate_id"] for c in self.candidates}
        self.assertEqual(ids, {"PRB-SLA_P1", "PRB-SLA_P2", "PRB-CHANGE_APPROVAL"})

    def test_chaque_candidat_respecte_les_seuils(self):
        for c in self.candidates:
            self.assertTrue(
                c["occurrences"] >= 2 or c["severity_score"] >= 3,
                f"{c['candidate_id']} ne respecte aucun seuil de déclenchement."
            )

    def test_known_errors_generes_en_statut_draft(self):
        hypotheses = {c["candidate_id"]: {} for c in self.candidates}
        known_errors = generate_known_errors(self.candidates, hypotheses)
        self.assertEqual(len(known_errors), len(self.candidates))
        for ke in known_errors:
            self.assertIn("DRAFT", ke["status"])

    def test_known_errors_ne_prerempissent_jamais_le_workaround(self):
        # Principe human-in-the-loop : le contournement doit toujours
        # être validé/rédigé par un humain, jamais généré automatiquement.
        hypotheses = {c["candidate_id"]: {} for c in self.candidates}
        known_errors = generate_known_errors(self.candidates, hypotheses)
        for ke in known_errors:
            self.assertEqual(ke["workaround"], "")


if __name__ == "__main__":
    unittest.main()
