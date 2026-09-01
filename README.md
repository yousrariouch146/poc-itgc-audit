# POC Neuro-Symbolique — Audit ITGC & Problem Management Automatisés

**Autrice :** Yousra Riouch
**Année :** 2026
**Stack :** Python · API Claude (Anthropic) · Règles symboliques

## Contexte

Les contrôles généraux informatiques (**ITGC — IT General Controls**) sont au cœur de tout audit de conformité SI : respect des délais de résolution d'incidents (SLA), séparation des tâches sur les changements de production, traçabilité des décisions, etc. En pratique, ces contrôles s'appuient sur des tickets rédigés en texte libre (incidents, changements), dont l'analyse manuelle est chronophage et sujette à l'erreur humaine.

Le projet s'étend au-delà du simple contrôle de conformité : une fois une non-conformité détectée, encore faut-il savoir **laquelle mérite une investigation approfondie**. C'est le rôle du module `problem_management/`, qui applique le triage caractéristique du métier de Gestionnaire de Problèmes — identification des incidents "candidats" selon leur récurrence, leur sévérité et leur impact, plutôt qu'un traitement uniforme de chaque ticket pris isolément.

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

## Extension Problem Management — [`problem_management/`](problem_management/)

Cette couche s'exécute après l'audit ITGC et applique une logique inspirée directement de la pratique ITIL du Problem Management. Elle répond à une limite du POC initial : détecter une non-conformité est utile, mais un Gestionnaire de Problèmes doit aussi savoir **laquelle escalader** — toutes ne justifient pas une RCA.

### 1. Détection des candidats — [`candidate_detector.py`](problem_management/candidate_detector.py)

Regroupe les non-conformités du journal d'audit par règle violée, et calcule pour chacune :
- sa **récurrence** (nombre d'occurrences)
- sa **sévérité cumulée** (pondération par criticité — un manquement d'approbation CAB pèse plus qu'un dépassement de SLA P2 isolé)

Une règle devient "candidate" au Problem Management si elle dépasse un seuil de récurrence **ou** de sévérité — reflétant explicitement les critères réels de triage (récurrence, sévérité, impact). Cette étape reste **100 % symbolique, sans LLM** : le triage candidat/non-candidat doit rester déterministe et auditable.

### 2. Hypothèse de cause — [`cause_hypothesis.py`](problem_management/cause_hypothesis.py)

Pour chaque candidat, un second appel LLM propose une **hypothèse** de catégorie de cause (grille Ishikawa/5M : Méthode, Matériel, Main-d'œuvre, Milieu) et suggère la méthode de RCA la plus adaptée (5 Why / Ishikawa / Kepner-Tregoe) selon la clarté du signal.

**Point de conception important** : ce module ne rend jamais de verdict de cause racine. Une vraie RCA nécessite l'expertise humaine des équipes techniques concernées — le rôle du LLM se limite ici à accélérer le démarrage d'une revue de problèmes, jamais à s'y substituer. Chaque suggestion porte un champ `validated_by_human: false` explicite.

### 3. Registre Known Error (KEDB) — [`known_error_register.py`](problem_management/known_error_register.py)

Génère, pour chaque candidat, un brouillon d'entrée dans un registre de Known Errors (`output/known_errors.csv`) : cause hypothétique, méthode de RCA recommandée, et statut `DRAFT - à valider`. Le champ `workaround` est **toujours laissé vide** — sa rédaction reste un acte humain, jamais généré automatiquement.

## Suite de tests — [`tests/`](tests/)

Le pipeline (moteur de règles + détection de candidats + génération Known Error) est couvert par des tests unitaires et d'intégration, avec l'API LLM mockée pour ne dépendre ni de sa disponibilité ni de son coût :

```bash
python3 -m unittest tests.test_pipeline -v
```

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

- **Jeu de test réduit** : 8 tickets ne permettent aucune conclusion statistiquement significative sur la fiabilité de l'extraction LLM. Un jeu de validation plus large, avec vérité terrain annotée manuellement, est nécessaire. Les seuils de récurrence (`RECURRENCE_THRESHOLD = 2`) et de sévérité du module `candidate_detector.py` sont volontairement bas pour rester démontrables sur un petit jeu de test — ils devraient être recalibrés sur un historique réel avant tout usage en production.
- **Absence de validation automatisée de l'extraction** : les champs `expected_*` de `tickets.json` ne sont pas comparés programmatiquement à l'extraction réelle du LLM (seule la logique métier en aval — règles, candidats, Known Error — est couverte par `tests/`, avec extraction mockée).
- **Pas de gestion du non-déterminisme du LLM** : aucune mesure de stabilité de l'extraction (température, répétabilité) n'est en place, ni sur l'extraction initiale ni sur la suggestion d'hypothèse de cause.
- **Couverture de règles limitée** : seules deux familles de contrôles ITGC sont implémentées (SLA incidents, approbation des changements). La gestion des accès ou la ségrégation des environnements ne sont pas couvertes.
- **Robustesse des appels API** : le client HTTP reste minimal (`urllib`), sans retry ni gestion du rate-limiting — un point d'autant plus sensible que le pipeline effectue désormais deux passes LLM (extraction + hypothèse de cause) au lieu d'une.
- **Détection de candidats mono-critère** : le regroupement se fait uniquement par règle ITGC violée (`rule_applied`). Un regroupement croisé par équipe ou par composant technique (une fois ces champs fiabilisés) donnerait un triage plus fin.

### Perspectives

- Recalibrer les seuils de `candidate_detector.py` sur un historique réel, avec une vraie distribution d'incidents.
- Étendre le moteur de règles à d'autres contrôles ITGC (gestion des accès, séparation des environnements dev/prod, revues d'habilitations périodiques).
- Migrer vers le SDK officiel Anthropic (gestion native des retries, du streaming, des erreurs) plutôt qu'un appel `urllib` bas niveau — désormais prioritaire avec deux appels LLM par ticket candidat.
- Étendre `tests/` pour couvrir la fiabilité de l'extraction elle-même (comparaison automatique aux `expected_*`), pas seulement la logique métier en aval.
- Croiser la détection de candidats par équipe/composant technique, une fois ces champs d'extraction fiabilisés.
- Explorer un mode batch avec mise en cache des extractions pour réduire les coûts d'appel API sur de gros volumes de tickets.
