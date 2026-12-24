import argparse, mlflow, mlflow.sklearn, pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import f1_score, precision_score, recall_score

p = argparse.ArgumentParser()
p.add_argument('--data', type=str)                       # chemin fourni par Azure
p.add_argument('--n_estimators', type=int, default=300)
p.add_argument('--max_depth', type=int, default=12)
a = p.parse_args()

mlflow.autolog()                                         # suivi automatique
df = pd.read_csv(a.data)
X, y = df.drop(columns='fraude'), df['fraude']
Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.25, random_state=42)
m = RandomForestClassifier(n_estimators=a.n_estimators,
                           max_depth=a.max_depth, random_state=42).fit(Xtr, ytr)
pred = m.predict(Xte)
mlflow.log_metrics({'f1': f1_score(yte, pred),
                    'precision': precision_score(yte, pred),
                    'recall': recall_score(yte, pred)})
# MLflow recent refuse par defaut de serialiser un RandomForest (format skops, type
# sklearn.tree._tree.Tree non approuve) : on garde le format classique cloudpickle,
# celui que le deploiement Azure sait charger. Le modele vient de nous : il est de confiance.
FORMAT = 'cloudpickle'
mlflow.sklearn.log_model(m, name='model', input_example=Xte[:3], serialization_format=FORMAT)
# Copie de securite : tout ce qui est ecrit dans ./outputs est joint au job par Azure.
# Utile si la version de MLflow range le modele ailleurs que dans artifacts/model.
mlflow.sklearn.save_model(m, 'outputs/model', input_example=Xte[:3], serialization_format=FORMAT)
print('F1 =', round(f1_score(yte, pred), 4))
