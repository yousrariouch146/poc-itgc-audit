# POC Neuro-Symbolique — Audit ITGC Automatisé

**Auteur :** Yousra Riouch
**Année :** 2026
**Stack :** Python · API Claude (Anthropic) · Règles symboliques

## Contexte

Les contrôles généraux informatiques (**ITGC — IT General Controls**) sont au cœur de tout audit de conformité SI : respect des délais de résolution d'incidents (SLA), séparation des tâches sur les changements de production, traçabilité des décisions, etc. En pratique, ces contrôles s'appuient sur des tickets rédigés en texte libre (incidents, changements), dont l'analyse manuelle est chronophage et sujette à l'erreur humaine.

Ce POC explore une approche **neuro-symbolique** : combiner la capacité d'un LLM à comprendre du texte non structuré avec la rigueur d'un moteur de règles déterministe pour rendre un verdict de conformité. L'objectif n'est pas de laisser l'IA décider seule de la conformité, mais de l'utiliser uniquement comme **couche d'extraction d'information**, la décision de conformité restant entièrement pilotée par des règles explicites, auditables et modifiables sans réentraînement.

Cette séparation est le principe central du projet : un LLM est probabiliste et non déterministe — inadapté pour rendre un verdict d'audit fiable et reproductible. Un moteur de règles symboliques, lui, est déterministe, traçable et facilement justifiable devant un auditeur externe. Le neuro-symbolique combine les deux forces sans exposer leurs faiblesses respectives.

## Architecture en 3 couches

Le pipeline traite chaque ticket en trois étapes successives, orchestrées par [`engine/audit_engine.py`](engine/audit_engine.py) :

### 1. Extraction LLM — [`llm/extractor.py`](llm/extractor.py)

Le texte brut du ticket est envoyé à l'API Claude (`claude-sonnet-4-6`) avec un system prompt contraignant qui force une extraction JSON strict :

```json
{
  "ticket_type": "INCIDENT ou CHANGE",
  "priority": "P1, P2, P3 ou null",
  "resolution_hours": "nombre décimal ou null",
  "team": "nom de l'équipe ou null",
  "has_approval": "true, false ou null (pour les CHANGE uniquement)",
  "extraction_confidence": "high, medium ou low",
  "notes": "remarque en cas d'ambiguïté"
}
```

Le LLM ne fait ici que de la **compréhension de texte** (NLU) — il ne juge jamais la conformité. En cas d'échec (erreur API, JSON non parseable, absence de clé), la fonction retourne un dict d'erreur structuré plutôt que de faire planter le pipeline.

### 2. Moteur de règles symboliques — [`rules/itgc_rules.py`](rules/itgc_rules.py)

Les données extraites sont évaluées par des règles métier déterministes et 100 % explicites :

- **`check_sla`** : SLA de résolution selon la priorité — P1 ≤ 4h, P2 ≤ 8h
- **`check_change_approval`** : tout changement (CHANGE) doit disposer d'une approbation CAB/Change Board documentée (principe de séparation des tâches)

Chaque règle retourne un verdict (`True`/`False`/`None`) accompagné d'une justification textuelle explicite — aucune "boîte noire" à ce niveau.

### 3. Traçabilité — [`engine/audit_engine.py`](engine/audit_engine.py)

Chaque décision est journalisée avec l'intégralité de son contexte : horodatage, extrait du texte source, données extraites par le LLM (y compris son niveau de confiance), règle appliquée et justification du verdict. Le journal est exporté en CSV (`output/audit_log.csv`), ce qui permet une revue humaine et une piste d'audit complète — un point essentiel pour la défendabilité du système face à un auditeur.

## Comment lancer le projet

### Prérequis

- Python 3.11+
- Une clé API Anthropic valide avec du crédit disponible

### Installation

```bash
git clone <repo>
cd poc_itgc
cp .env.example .env
# éditer .env et renseigner ANTHROPIC_API_KEY
```

Le projet n'a pas de dépendance externe (uniquement la stdlib Python), `requirements.txt` est donc vide par convention.

### Exécution

```bash
set -a && source .env && set +a
python3 main.py
```

Le script charge les tickets depuis [`data/tickets.json`](data/tickets.json), lance l'extraction LLM + l'évaluation des règles pour chacun, affiche un résumé en console et sauvegarde le détail dans `output/audit_log.csv`.

## Résultats obtenus sur le jeu de test

Le jeu de test comprend 8 tickets (6 incidents + 2 changements). Résultat de l'audit :

| Contrôles effectués | Conformes | Non conformes | Non concluants |
|---|---|---|---|
| 8 | 3 ✓ | 5 ✗ | 0 ? |

**Détail des non-conformités détectées :**

| Ticket | Règle | Justification |
|---|---|---|
| INC002 | SLA_P2 | Résolution en 20.5h — SLA P2 (8h) dépassé |
| INC003 | SLA_P1 | Résolution en 6.5h — SLA P1 (4h) dépassé |
| INC005 | SLA_P1 | Incident non résolu — SLA non respecté (résolution manquante) |
| INC006 | SLA_P2 | Résolution en 50h — SLA P2 (8h) dépassé |
| CHG002 | CHANGE_APPROVAL | Changement déployé sans approbation documentée — violation ITGC |

Les 3 tickets conformes (INC001, INC004, CHG001) respectent respectivement leur SLA de priorité ou disposent d'une approbation CAB documentée. Sur ce jeu de test, les données extraites par le LLM correspondent aux valeurs attendues (`expected_priority`, `expected_resolution_hours`) définies dans [`data/tickets.json`](data/tickets.json), ce qui constitue un premier indice de fiabilité de la couche d'extraction — sans toutefois constituer une validation statistique rigoureuse (cf. limites ci-dessous).

## Limites et perspectives

### Limites actuelles

- **Jeu de test réduit** : 8 tickets ne permettent aucune conclusion statistiquement significative sur la fiabilité de l'extraction LLM. Un jeu de validation plus large, avec vérité terrain annotée manuellement, est nécessaire.
- **Absence de validation automatisée** : les champs `expected_*` présents dans `tickets.json` ne sont pas comparés programmatiquement aux résultats extraits — la vérification reste visuelle.
- **Pas de gestion du non-déterminisme du LLM** : aucune mesure de stabilité de l'extraction (température, répétabilité) n'est en place ; deux exécutions du même ticket pourraient théoriquement produire des extractions légèrement différentes.
- **Couverture de règles limitée** : seules deux familles de contrôles sont implémentées (SLA incidents, approbation des changements). De nombreux contrôles ITGC réels (gestion des accès, revues périodiques, ségrégation des environnements, etc.) ne sont pas couverts.
- **Robustesse de l'appel API** : le client HTTP est minimal (`urllib`), sans retry ni gestion du rate-limiting, ce qui le rend fragile en usage à volume plus élevé.
- **Confiance d'extraction non exploitée** : le champ `extraction_confidence` est capturé mais n'influence pas la décision (une extraction "low confidence" est traitée avec la même certitude qu'une extraction "high confidence").

### Perspectives

- Ajouter un jeu de validation annoté et une évaluation automatique (précision/rappel) de la couche d'extraction par rapport aux `expected_*`.
- Étendre le moteur de règles à d'autres contrôles ITGC (gestion des accès, séparation des environnements dev/prod, revues d'habilitations périodiques).
- Exploiter le score de confiance du LLM pour déclencher une revue humaine systématique sur les extractions incertaines (`low`/`medium`), à la manière d'un mécanisme *human-in-the-loop*.
- Migrer vers le SDK officiel Anthropic (gestion native des retries, du streaming, des erreurs) plutôt qu'un appel `urllib` bas niveau.
- Ajouter une suite de tests automatisés (mocks de l'API LLM) pour valider le moteur de règles indépendamment de la disponibilité/du coût de l'API.
- Explorer un mode batch avec mise en cache des extractions pour réduire les coûts d'appel API sur de gros volumes de tickets.
