import numpy as np, pandas as pd, joblib
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import FunctionTransformer, StandardScaler
from sklearn.model_selection import cross_val_predict
from sklearn.metrics import f1_score
# la regle du TP 1 est lineaire en log10(montant), anciennete, freq_24h, nuit :
# une regression logistique sur ces variables est quasi optimale, minuscule et rapide
tr = pd.read_csv('data/prepare/train.csv')
X, y = tr.drop(columns='fraude'), tr['fraude']
log_montant = ColumnTransformer([('log', FunctionTransformer(np.log10), ['montant'])],
                                remainder='passthrough')
m = make_pipeline(log_montant, StandardScaler(), LogisticRegression(C=100, max_iter=1000))
# seuil de decision choisi par validation croisee sur le TRAIN uniquement (le test reste vierge)
proba = cross_val_predict(m, X, y, cv=5, method='predict_proba')[:, 1]
seuils = np.arange(0.20, 0.80, 0.01)
seuil = seuils[np.argmax([f1_score(y, proba >= s) for s in seuils])]
m.fit(X, y)
m[-1].intercept_ -= np.log(seuil / (1 - seuil))       # decale la frontiere : predict() applique le seuil
joblib.dump(m, 'models/model.pkl')
print(f'entrainement defi : regression logistique, seuil {seuil:.2f} -> models/model.pkl')
