# TP 8 — Synthèse : le dossier de Mme Benali, cinq outils

Dossier : 1 800 MAD, de nuit, 30 mois d'ancienneté, 4 transactions en 24 h.

| Outil | P(fraude) | Deux causes principales | Forme de l'explication | Exacte ou approchée | Code nécessaire |
|---|---|---|---|---|---|
| Forêt + SHAP (Python) | 0,890 | nuit +0,37, montant +0,36 | probabilité (écart à la moyenne 0,115) | exacte (TreeExplainer) | Python |
| Forêt + LIME (Python) | 0,890 | montant +0,46, nuit +0,24 (graine 0, 500 voisins) | règles locales (montant > 1007, nuit > 0) | approchée, instable sur anciennete et freq_24h | Python |
| EBM (InterpretML) | 0,984 | montant +5,68, nuit +4,36 | log-cote (constante −7,71) | exacte (modèle additif) | Python |
| Orange, Explain | 0,91 (valeur du cours) | montant +0,38, nuit +0,36 (0,18 + 0,17) | probabilité | approchée (SHAP échantillonné) | sans code |
| H2O, meilleur GBM | 0,968 | montant +4,41, nuit +3,65 | log-cote (BiasTerm −5,846) | exacte (contributions des arbres) | Python + plateforme Java |

Ce qu'on retient : les cinq outils désignent les deux mêmes causes, **le montant et le paiement de nuit**. Les valeurs, elles, ne sont pas comparables directement. SHAP et Orange s'expriment en probabilité, l'EBM et H2O en log-cote. LIME donne des poids de régression locale qui varient selon la graine.

Écarts avec la fiche :

- **Modèle H2O.** XGBoost n'est pas disponible dans H2O sous Windows. On explique donc le meilleur GBM de la même recherche (`GBM_1_AutoML_1`), au lieu de `XGBoost_2`. Vérification à la main : −5,846 + 4,407 + 1,327 − 0,128 + 3,648 = 3,408, et 1 / (1 + e^−3,408) = 0,968.
- **Ligne Orange.** Elle reprend les valeurs du cours, à remplacer par vos relevés une fois le workflow `workflows/explication-tp8.ows` construit.
