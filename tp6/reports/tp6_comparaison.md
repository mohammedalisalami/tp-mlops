| Critere              | Manuel (TP 3)         | H2O AutoML                 | FLAML          |
|----------------------|-----------------------|----------------------------|----------------|
| F1 sur le jeu test   | 0.8669                | 0.8623                     | 0.8359         |
| Modele retenu        | foret 500 arbres (v1) | Stacked Ensemble (11 mod.) | LightGBM       |
| Latence mediane      | 64 ms                 | 53 a 70 ms                 | 8.7 ms         |
| Latence p95          | 79 ms                 | 277 a 285 ms               | 10.8 ms        |
| Taille du modele     | 21.2 Mo (skops)       | 5.1 Mo (binaire H2O)       | 43 Ko          |
| Dependances en prod  | Python                | Python + Java              | Python         |
|                      |                       | + serveur H2O demarre      | + lightgbm     |
| Explicabilite        | bonne : importances   | faible : meta-modele sur   | bonne : un     |
|                      | des variables         | 10 modeles de base         | seul modele    |

Mesures : 50 appels HTTP sur `mlflow models serve` en local (src/client.py), trois series pour H2O.

Commentaire :

- Le F1 ne departage presque pas les trois approches (ecart de 3 points). Les autres criteres, eux, separent nettement.
- H2O : le meilleur modele est un ensemble. Il est presque aussi bon que la foret, mais sa latence p95 est la plus mauvaise (environ 280 ms), il est difficile a expliquer, et le service depend d'un serveur Java dont la memoire contient le modele.
- FLAML : le modele est 500 fois plus petit que la foret et repond 7 fois plus vite, au prix de 3 points de F1. Pour autoriser un paiement en temps reel, c'est le candidat le plus solide.
- Ecarts avec la fiche : XGBoost n'est pas disponible dans H2O sous Windows, donc le classement ne contient que des GBM. Sur ce poste, H2O est plus rapide que les 260 a 450 ms annoncees par la fiche, d'ou un ecart avec FLAML de 7 fois et non de 50 fois.
