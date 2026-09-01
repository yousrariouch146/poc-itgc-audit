"""
Suggestion d'hypothèse de cause pour les candidats au Problem Management.

Important — ce module ne fait PAS de RCA automatisée. Une vraie analyse de
cause racine nécessite l'expertise humaine des équipes concernées (c'est
explicitement le rôle du Gestionnaire de Problèmes : "s'assurer que les
analyses de cause sont réalisées AVEC LES EXPERTISES NÉCESSAIRES").

Ce que fait ce module : il utilise le LLM pour pré-catégoriser le candidat
selon les 4 familles de causes classiques (méthode Ishikawa/5M), à partir
des justifications déjà extraites — un point de départ pour accélérer la
revue de problèmes, jamais un verdict. Chaque suggestion est explicitement
marquée comme non-validée tant qu'un humain ne l'a pas confirmée.
"""

import json
import os
import re
import urllib.request
import urllib.error


SYSTEM_PROMPT = """Tu es un assistant qui aide un Gestionnaire de Problèmes IT
à démarrer une analyse de cause racine (RCA). Tu ne rends JAMAIS un verdict
définitif — tu proposes uniquement une hypothèse de catégorie de cause à
vérifier par un humain avec les équipes techniques concernées.

À partir de la description d'un problème récurrent (règle ITGC violée,
justifications des occurrences), catégorise l'hypothèse de cause la plus
probable selon la méthode Ishikawa (5M), et retourne UNIQUEMENT du JSON
valide, sans texte avant ni après :

{
  "hypothesis_category": "Méthode" | "Matériel" | "Main-d'oeuvre" | "Milieu" | "Indéterminé",
  "hypothesis_summary": "une phrase courte expliquant le raisonnement",
  "confidence": "high" | "medium" | "low",
  "recommended_rca_method": "5 Why" | "Ishikawa" | "Kepner-Tregoe",
  "rca_method_reason": "une phrase justifiant le choix de méthode"
}

Règles :
- "Méthode" = absence de procédure, process non suivi
- "Matériel" = défaillance ou obsolescence d'un composant technique
- "Main-d'oeuvre" = compétence, formation, effectif
- "Milieu" = environnement (charge, infrastructure partagée, conditions)
- Recommande "5 Why" si un seul type de cause semble évident et linéaire
- Recommande "Ishikawa" si plusieurs familles de causes semblent plausibles
- Recommande "Kepner-Tregoe" si les justifications sont insuffisantes pour
  trancher entre plusieurs hypothèses sans cadrage factuel supplémentaire
- Sois conservateur : si le texte ne donne pas assez d'indices, retourne
  "Indéterminé" avec confidence "low" plutôt que d'inventer une explication
"""


def suggest_cause_hypothesis(candidate: dict) -> dict:
    """
    Envoie le contexte d'un candidat Problem Management à Claude pour
    obtenir une hypothèse de catégorie de cause (à valider humainement).
    """
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        return _error_result("Missing API key", "ANTHROPIC_API_KEY non définie.")

    context = (
        f"Règle ITGC en échec récurrent : {candidate['rule_applied']}\n"
        f"Nombre d'occurrences : {candidate['occurrences']}\n"
        f"Tickets concernés : {', '.join(candidate['tickets_impacted'])}\n"
        f"Justifications observées :\n"
        + "\n".join(f"- {j}" for j in candidate["sample_justifications"])
    )

    payload = json.dumps({
        "model": "claude-sonnet-4-6",
        "max_tokens": 500,
        "system": SYSTEM_PROMPT,
        "messages": [{"role": "user", "content": context}]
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
            clean = re.sub(r"```(?:json)?|```", "", raw_content).strip()
            result = json.loads(clean)
            result["validated_by_human"] = False  # rappel explicite : hypothèse, pas verdict
            return result

    except urllib.error.HTTPError as e:
        return _error_result(f"HTTP {e.code}", e.read().decode("utf-8"))
    except json.JSONDecodeError as e:
        return _error_result("JSON parse error", str(e))


def _error_result(error: str, detail: str) -> dict:
    return {
        "error": error,
        "detail": detail,
        "hypothesis_category": "Indéterminé",
        "hypothesis_summary": None,
        "confidence": "low",
        "recommended_rca_method": None,
        "rca_method_reason": None,
        "validated_by_human": False,
    }
