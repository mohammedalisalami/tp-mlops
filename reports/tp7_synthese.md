# TP 7 — Synthèse : Prefect, Node-RED et intégration continue

| Critère | Prefect (orchestrateur) | Node-RED (low-code) | Chaîne CI (GitHub Actions, GitLab CI) |
|---|---|---|---|
| Ce qui déclenche l'exécution | Une planification cron (lundi 6 h), un Quick run dans l'interface, un appel à l'API | Un événement : clic sur un bouton, minuterie, erreur interceptée, requête HTTP, message reçu | Un événement Git : push, pull request, tag, ou une planification |
| Qui peut la modifier | Un développeur Python : le flux est du code (`flow_mlops.py`) | Toute personne qui a accès à l'éditeur web, sans écrire de code | Toute personne qui peut pousser dans le dépôt ; les changements passent en revue de code |
| En cas d'échec | Réessais automatiques par tâche, état `Failed` en rouge, tâche fautive et journaux identifiés dans l'interface | Le nœud `catch` intercepte l'erreur et la route vers une alerte (debug, fichier, e-mail…) ; sans `catch`, l'erreur est seulement affichée | Le pipeline passe en rouge, la fusion est bloquée, l'auteur du commit est notifié |
| Comment on la versionne | Naturellement : c'est un fichier Python dans Git | Export manuel en JSON (`nodered/flows.json`) puis commit ; une modification dans l'interface non exportée est perdue | Naturellement : un fichier YAML dans le dépôt (`.github/workflows/`) |
| Type de tâche adaptée | Traitements récurrents et longs écrits en Python : réentraînement, pipeline de données | Brancher des traitements sur des événements, petites automatisations et surveillance, sans code | Valider le code à chaque modification : tests, qualité, construction, déploiement |

**Conclusion.** Prefect exécute et surveille des **traitements** récurrents écrits en Python. Node-RED branche ces traitements sur des **événements** (un bouton, une minuterie, une erreur) sans écrire de code. Une chaîne CI valide le **code** à chaque modification. Les trois outils sont complémentaires.

Ce qu'on a observé en pratique :

- **Prefect.** La règle de qualité arrête le workflow : `max_depth: 2` donne F1 0.2013 < 0.82, le run est `Failed` et la tâche `valider` est désignée comme fautive. Quand on revient à 12, DVC ressert le modèle depuis son cache, sans réentraîner.
- **Node-RED, flux 1.** Un clic crée l'exécution `able-vicugna`, qui passe de `Scheduled` à `Completed` grâce au worker.
- **Node-RED, flux 2.** Quand on arrête le service du modèle, une alerte horodatée part toutes les 10 s dans `reports/alertes.log`. Elles cessent dès qu'on relance le service.
