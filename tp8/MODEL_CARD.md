# Fiche modele - detection-fraude (foret du TP 3)
## Usage prevu
Signaler une transaction pour verification humaine. Le client recoit une raison et un contrefactuel.
## Usages exclus
Blocage definitif sans revue humaine (loi 09-08, art. 11). Octroi de credit.
## Donnees
transactions.csv, 5 000 lignes, 11,4 % de fraudes, version DVC du TP 4 (tag v1).
## Performances (test, 1 250 transactions)
F1 0.8636 - precision 0.8769 - rappel 0.8507.
## Explicabilite
SHAP (TreeExplainer) par decision ; graphiques globaux journalises dans MLflow.
Variables les plus influentes : montant, puis anciennete, nuit, freq_24h.
## Equite (groupe A/B fictif du TP)
Fausses alertes : A 1,08 % ; B 2,13 %. Variable proxy identifiee : anciennete.
## Alternatives interpretables mesurees
Logistique + log(montant) : F1 0.8593. EBM : F1 0.8538.
## Limites connues
- Donnees synthetiques (5 000 lignes, graine fixe) : les performances ne disent rien du comportement sur de vraies transactions.
- Sensibilite a l'echelle des montants : sur la version v2 des donnees (montants x 1,3), le meme dossier passe de P = 0,89 a P = 0,67. Le modele doit etre reentraine si la distribution des montants derive.
- Equite : l'anciennete agit comme variable proxy ; les clients honnetes du groupe B subissent deux fois plus de fausses alertes. A surveiller sur les vrais groupes proteges.
- Explications locales : LIME est instable sur anciennete et freq_24h (changement de signe selon la graine) ; seules les contributions stables (montant, nuit) sont communiquees au client.
- Le contrefactuel sur l'anciennete (92 mois) n'est pas actionnable par le client.
- Seuil de decision fixe a 0,5 sans prise en compte des couts metier (voir defi 2 du TP 2).
## Revue
Auteurs : Mohammed Ali Salami et binome - revue prevue dans 6 mois.
