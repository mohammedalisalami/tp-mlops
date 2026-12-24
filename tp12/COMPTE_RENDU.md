# TP 12 — Créer et déployer un modèle dans Azure Machine Learning

Ce TP reprend sur une plateforme managée la chaîne construite à la main pendant les TP 1 à 11 :
- des données versionnées ;
- un entraînement tracé ;
- un modèle au registre ;
- un point de terminaison avec bascule progressive du trafic ;
- la suppression des ressources à la fin.

## Fichiers

| Fichier | Rôle |
|---|---|
| `conda.yml`, `env.yml` | environnement versionné `sklearn-tp:1` |
| `src/pipeline_azure.py` | script d'entraînement : arguments en entrée, suivi MLflow |
| `job.yml` | job d'entraînement déclaratif (données `transactions:1`, cluster `cluster-cpu`) |
| `endpoint.yml`, `deploy-bleu.yml`, `deploy-vert.yml` | point de terminaison managé et ses deux déploiements |
| `requete.json` | transaction de test (8500 MAD, compte de 3 mois, 9 opérations, nuit) |
| `run_tp12.ps1` | exécute les étapes 0 à 10 et écrit les sorties dans `reports/` |
| `supprimer_tp12.ps1` | supprime toutes les ressources en cas d'arrêt en cours de route |

**Écarts avec l'énoncé, et leur raison :**
- **Image de base :** `openmpi4.1.0-ubuntu22.04` au lieu de `ubuntu20.04`. Ubuntu 20.04 n'est plus maintenu.
- **Format d'enregistrement du modèle :** `serialization_format='cloudpickle'` est indiqué explicitement.
  - Avec la version de MLflow installée par défaut (non fixée dans `conda.yml`), MLflow refuse d'enregistrer un RandomForest. Il passe par le format *skops* et le type `sklearn.tree._tree.Tree` n'y est pas approuvé.
  - Ce problème a été vu lors d'un essai en local avant le lancement sur Azure.
  - Une copie du modèle est aussi écrite dans `outputs/model`, au cas où MLflow 3 ne range pas le modèle dans `artifacts/model`.
- **Nom du point de terminaison :** `endpoint-fraude-tp-xxxxx`. Ce nom doit être unique dans toute la région Azure, et `endpoint-fraude-tp` est certainement déjà pris par un autre binôme.
- **Appel HTTP :** `curl.exe` au lieu de `curl`. Sous PowerShell 5.1, `curl` est un alias d'`Invoke-WebRequest`, qui n'accepte pas les options `-X`, `-H` et `-d`.

**Contrôle en local avant le lancement sur Azure** (même script, mêmes données, `random_state=42`) :

| Modèle | max_depth | F1 | Prédiction pour `requete.json` |
|---|---|---|---|
| version 1 | 12 | 0.8636 | `[1]` |
| version 2 | 8 | 0.8594 | `[1]` |

## Résultats sur Azure

> À compléter après `run_tp12.ps1`. Les valeurs se trouvent dans `reports/`.

| Élément | Valeur relevée | Source |
|---|---|---|
| Abonnement, région | … | `etape00`, `etape01` |
| Ressources créées automatiquement avec le workspace | stockage, Key Vault, Application Insights… | `etape01` |
| Job 1 : nom, statut, F1 | … / Completed / … | `etape04` |
| Modèles au registre | detection-fraude:1, detection-fraude:2 | `etape05`, `etape08` |
| Réponse du point de terminaison | … (attendu `"[1]"`) | `etape07` |
| Répartition bleu / vert sur 50 requêtes | … / … | `etape08` |
| Trafic après retour arrière | bleu 100, vert 0 | `etape08` |
| Latence vue du poste (médiane) | … ms | `etape09` |
| Latence moyenne dans le portail (Monitoring) | … ms | capture |
| Latence du TP 10 (API locale, `127.0.0.1`) | ≈ 20 ms | TP 10 |
| Coût total de la séance (Cost Management) | … € | capture |
| Suppression : `az group exists -n rg-tp-mlops` | `false` | `etape10` |

**Lecture des latences :** l'appel Azure inclut le trajet Internet jusqu'à la région, le HTTPS et la vérification de la clé. Une latence de l'ordre de 100 ms, contre environ 20 ms pour l'API locale du TP 10, est donc attendue. Le calcul du modèle lui-même ne représente que quelques millisecondes.

## Questions

### 1. Composants Azure ML et équivalents dans les TP précédents

| Azure ML | Équivalent dans les TP précédents |
|---|---|
| Groupe de ressources | dossier du projet ; aucun équivalent strict, c'est l'unité de facturation et de suppression |
| Espace de travail (workspace) | le projet `tp-mlops` avec son suivi MLflow (`mlflow.db`) |
| Ressource de données `transactions:1` | DVC (`data/transactions.csv.dvc`) |
| Environnement `sklearn-tp:1` | `requirements.txt` + `Dockerfile` (TP 9, TP 10) |
| Cluster de calcul `cluster-cpu` | le poste local ; les nœuds kind (TP 9) |
| Job (`job.yml`) | `python src/...py` lancé à la main, ou un flux Prefect / Node-RED |
| Suivi des métriques (MLflow intégré) | serveur MLflow local (TP 4) |
| Registre de modèles | registre MLflow ; `models/model.pkl` |
| Point de terminaison managé | API FastAPI + uvicorn (TP 10), Service Kubernetes (TP 9) |
| Déploiements bleu / vert | Deployment Kubernetes avec `rollout` et `rollout undo` (TP 9) |
| Clé d'authentification | en-tête `X-API-Key` lu depuis `.env` (TP 10) |
| Key Vault | fichier `.env` non commité, variable `API_KEY` (TP 10) |
| Application Insights / Monitoring | journaux uvicorn, `docker logs`, mesures de `charge.py` (TP 10) |

### 2. Pourquoi `min-instances 0` change complètement la facture

Un cluster Azure ML se facture à la minute **par nœud allumé**, qu'il calcule ou non.
- **Avec `min-instances 0`**, le cluster descend à zéro nœud après le délai d'inactivité. On ne paie que pendant les jobs : environ 10 minutes pour un entraînement.
- **Avec `min-instances 1`**, une machine Standard_DS3_v2 (4 cœurs, 14 Go) tourne 24 h/24, même la nuit et pendant les vacances. Pour quelques minutes de calcul utile, c'est environ 700 heures facturées par mois.

La contrepartie est un démarrage à froid : le premier job attend 5 à 10 minutes, le temps qu'un nœud s'allume. Pour de l'entraînement, ce délai est sans importance.

### 3. Point de terminaison en ligne et point de terminaison par lots

|  | En ligne (*online endpoint*) | Par lots (*batch endpoint*) |
|---|---|---|
| Fonctionnement | une requête HTTP, une réponse immédiate | un travail qui traite un fichier ou un dossier entier |
| Latence | quelques dizaines à quelques centaines de ms | minutes à heures |
| Infrastructure | instances allumées en permanence, facturées à l'heure | cluster démarré pour le travail, puis remis à zéro |
| Exemple | vérifier une transaction **pendant** le paiement : Mme Benali, ou l'application mobile du TP 11 | rescorer chaque nuit les 5 000 transactions de la veille pour le service conformité |

En résumé, on choisit l'online quand quelqu'un attend la réponse, et le batch quand on veut traiter un gros volume au coût le plus bas.

### 4. Ce qui se passe, requête par requête, avec `bleu=90 vert=10`

1. L'application appelle toujours **la même URL**, celle du point de terminaison, avec la même clé. Elle ne sait pas qu'il existe deux versions.
2. Pour chaque requête, le routeur d'Azure tire au sort le déploiement : environ 90 % de chances pour `bleu` (modèle v1) et 10 % pour `vert` (modèle v2).
3. Le tirage est indépendant d'une requête à l'autre. Sur 50 requêtes, on observe environ 45 / 5, sans ordre fixe et sans garantie exacte (voir `etape08`).
4. Le déploiement qui a répondu est indiqué dans l'en-tête de réponse `azureml-model-deployment`. Le script s'en sert pour compter.
5. Chaque déploiement a ses propres journaux et métriques. On peut donc comparer le taux d'erreur et la latence de `vert` à ceux de `bleu` sur un vrai trafic, en n'exposant que 10 % des clients.
6. Si `vert` se comporte mal, le retour arrière `bleu=100 vert=0` est immédiat : rien n'est reconstruit ni redéployé, seule la règle de routage change. Si `vert` est bon, on monte progressivement (25, 50, puis 100 %).

Un même client peut tomber une fois sur `bleu` et la fois suivante sur `vert`. Pour qu'un client garde toujours la même version, il faut un routage explicite avec l'en-tête `azureml-model-deployment`, ou un *mirror traffic* qui copie le trafic vers `vert` sans renvoyer ses réponses aux clients.

### 5. Ce qui resterait réutilisable si l'on quittait Azure demain

**Réutilisable tel quel :**
- **Les données** : `transactions.csv`, versionné avec DVC.
- **Le code d'entraînement** : `pipeline_azure.py` est du Python standard (pandas, scikit-learn). Il ne dépend d'Azure que par le chemin reçu en argument.
- **Le suivi MLflow et le format du modèle** : MLflow est open source. Le modèle au format MLflow (`MLmodel`, `model.pkl`, `conda.yaml`) se recharge partout avec `mlflow.pyfunc.load_model` et se sert avec `mlflow models serve`, ou dans l'API FastAPI du TP 10.
- **Les dépendances** : `conda.yml` et `requirements.txt` sont portables.
- **Le contrat d'API et la clé** : le schéma d'entrée (montant, ancienneté, freq_24h, nuit) et le principe de la clé en en-tête.
- **Les pratiques** : versionnement des données, de l'environnement et du modèle ; bascule progressive ; retour arrière ; secrets hors du code ; suppression des ressources inutilisées.

**Remplaçable par l'équivalent déjà construit dans les TP 9 à 11 :**
- l'image Docker de l'API (TP 9, TP 10) ;
- les manifestes Kubernetes, qui couvrent le déploiement, le scale et le `rollout undo` (TP 9) ;
- l'application web et l'application mobile, qui n'ont qu'une URL à changer (TP 11).

**Propre à Azure, donc à réécrire :**
- les YAML `az ml` (job, endpoint, deployment) ;
- le cluster managé ;
- la répartition du trafic par le routeur Azure ;
- la supervision Application Insights.

Le coût d'une sortie d'Azure est donc surtout un travail d'infrastructure. Le modèle, les données et la logique métier ne changent pas.

## Captures (dossier `captures/`)

1. Job terminé avec ses métriques f1, precision et recall (ml.azure.com > Jobs).
2. Point de terminaison : répartition du trafic 90 / 10, puis 100 / 0.
3. Monitoring : nombre de requêtes, latence, taux d'erreur.
4. Cost Management : coût total de la séance.
5. Preuve de suppression : `az group list` sans `rg-tp-mlops` (aussi dans `reports/etape10_suppression.txt`).
