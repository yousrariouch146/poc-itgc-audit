"""
Extraction structurée des informations ITGC
à partir de texte brut via l'API Claude.
"""

import json
import os
import re
import urllib.request
import urllib.error


SYSTEM_PROMPT = """Tu es un auditeur IT expert en contrôles ITGC.
À partir d'un texte brut décrivant un ticket d'incident ou de changement,
extrait les informations suivantes et retourne-les UNIQUEMENT en JSON valide,
sans texte avant ni après, sans balises markdown.

Format attendu :
{
  "ticket_type": "INCIDENT" ou "CHANGE",
  "priority": "P1", "P2", "P3" ou null,
  "resolution_hours": nombre décimal ou null si non résolu ou non applicable,
  "team": "nom de l'équipe" ou null,
  "has_approval": true, false ou null (uniquement pour les CHANGE),
  "extraction_confidence": "high", "medium" ou "low",
  "notes": "remarque si ambiguïté"
}

Règles :
- resolution_hours = durée entre ouverture et clôture, en heures décimales
- Si le ticket n'est pas résolu, resolution_hours = null
- Pour les CHANGE, has_approval = true si une approbation CAB/Change Board est mentionnée
- Sois conservateur : si l'information est absente, mets null
"""


def extract_ticket_info(raw_text: str) -> dict:
    """
    Envoie le texte brut à Claude et retourne
    les informations extraites sous forme de dict.
    """
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        return {
            "error": "Missing API key",
            "detail": "La variable d'environnement ANTHROPIC_API_KEY n'est pas définie.",
            "ticket_type": None,
            "priority": None,
            "resolution_hours": None,
            "has_approval": None,
            "extraction_confidence": "low",
            "notes": "Clé API manquante"
        }

    payload = json.dumps({
        "model": "claude-sonnet-4-6",
        "max_tokens": 1000,
        "system": SYSTEM_PROMPT,
        "messages": [
            {"role": "user", "content": f"Texte du ticket :\n{raw_text}"}
        ]
    }).encode("utf-8")

    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=payload,
        headers={
            "Content-Type": "application/json",
            "anthropic-version": "2023-06-01",
            "x-api-key": api_key
        },
        method="POST"
    )

    try:
        with urllib.request.urlopen(req) as response:
            data = json.loads(response.read().decode("utf-8"))
            raw_content = data["content"][0]["text"].strip()

            # Nettoyage des éventuelles balises markdown
            clean = re.sub(r"```(?:json)?|```", "", raw_content).strip()
            return json.loads(clean)

    except urllib.error.HTTPError as e:
        error_body = e.read().decode("utf-8")
        return {
            "error": f"HTTP {e.code}",
            "detail": error_body,
            "ticket_type": None,
            "priority": None,
            "resolution_hours": None,
            "has_approval": None,
            "extraction_confidence": "low",
            "notes": "Erreur API"
        }
    except json.JSONDecodeError as e:
        return {
            "error": "JSON parse error",
            "detail": str(e),
            "ticket_type": None,
            "priority": None,
            "resolution_hours": None,
            "has_approval": None,
            "extraction_confidence": "low",
            "notes": "Réponse LLM non parseable"
        }
