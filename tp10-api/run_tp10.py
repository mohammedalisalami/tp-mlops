"""Execute les etapes 2 a 17 du TP 10 et enregistre chaque sortie dans reports/.
Lancement (depuis tp10-api) : ..\\.venv\\Scripts\\python.exe run_tp10.py"""
import os, secrets, subprocess, sys, time
from pathlib import Path

import requests

ICI = Path(__file__).resolve().parent
os.chdir(ICI)
PY = sys.executable
R = ICI / "reports"
R.mkdir(exist_ok=True)
for f in R.glob("etape*.txt"):
    if f.name != "etape05_tests.txt":
        f.unlink()
(R / "mesures.txt").unlink(missing_ok=True)
ENV = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
serveurs = {}


def ecrire(fichier, texte):
    with open(R / fichier, "a", encoding="utf-8") as f:
        f.write(texte)
    print(texte, end="", flush=True)


def run(fichier, cmd, titre=None, timeout=600):
    """Lance une commande, ecrit '$ titre' puis sa sortie dans reports/fichier."""
    titre = titre or " ".join(str(c) for c in cmd).replace(PY, "python")
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=ENV, timeout=timeout)
    ecrire(fichier, f"\n$ {titre}\n{p.stdout}{p.stderr}")
    return p.stdout + p.stderr


def py(fichier, *args, titre=None):
    return run(fichier, [PY, *args], titre=titre or "python " + " ".join(args))


def demarrer(nom, cmd, attendre=None):
    log = open(R / f"journal_{nom}.log", "w", encoding="utf-8")
    serveurs[nom] = (subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, env=ENV), log)
    if attendre:
        for _ in range(60):
            try:
                requests.get(attendre, timeout=1, verify="certs/client.pem"
                             if attendre.startswith("https") else True)
                return
            except requests.RequestException:
                time.sleep(0.5)
        print(f"!! {nom} ne repond pas sur {attendre}")
    else:
        time.sleep(1.5)


def arreter(nom):
    p, log = serveurs.pop(nom)
    subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
    p.wait()
    log.close()
    return (R / f"journal_{nom}.log").read_text(encoding="utf-8", errors="replace")


def uvicorn(app, port, *extra):
    return [PY, "-m", "uvicorn", app, "--port", str(port), *extra]


def mesure(label, sortie):
    with open(R / "mesures.txt", "a", encoding="utf-8") as f:
        f.write(f"{label} : {sortie.strip().splitlines()[-1]}\n")


try:
    # ---------- Etape 2 : Flask contre FastAPI ----------
    demarrer("flask", [PY, "-m", "flask", "--app", "flask_app", "run", "--port", "5000"],
             "http://127.0.0.1:5000/health")
    demarrer("fastapi", uvicorn("fastapi_app:app", 8000), "http://127.0.0.1:8000/health")
    F = "etape02_flask_fastapi.txt"
    py(F, "appel.py", "POST", "http://127.0.0.1:5000/predict")
    py(F, "appel.py", "POST", "http://127.0.0.1:5000/predict", "montant=abc")
    py(F, "appel.py", "POST", "http://127.0.0.1:8000/predict")
    py(F, "appel.py", "POST", "http://127.0.0.1:8000/predict", "montant=abc")
    ecrire(F, "\n--- terminal 1 (Flask) ---\n" + arreter("flask"))
    arreter("fastapi")

    # ---------- Etape 4 : l'API en six etapes ----------
    demarrer("api", uvicorn("api.main:app", 8000), "http://127.0.0.1:8000/health")
    F = "etape04_codes_http.txt"
    run(F, ["curl.exe", "-sv", "http://127.0.0.1:8000/health"])
    py(F, "appel.py", "GET", "http://127.0.0.1:8000/health")
    py(F, "appel.py", "GET", "http://127.0.0.1:8000/v1/model-info")
    py(F, "appel.py", "POST", "http://127.0.0.1:8000/v1/predict")
    py(F, "appel.py", "POST", "http://127.0.0.1:8000/v1/predict", "montant=-5")
    py(F, "appel.py", "POST", "http://127.0.0.1:8000/v1/predict", "pays=MA")
    py(F, "appel.py", "GET", "http://127.0.0.1:8000/v1/predict")
    py(F, "appel.py", "POST", "http://127.0.0.1:8000/predict")

    # ---------- Etape 6 : modele charge une fois ou a chaque requete ----------
    demarrer("lent", uvicorn("api.main_lent:app", 8001), "http://127.0.0.1:8001/health")
    F = "etape06_chargement.txt"
    mesure("Etape 6 - modele charge une seule fois", py(F, "tests/charge.py", "http://127.0.0.1:8000/v1/predict", "200", "1"))
    mesure("Etape 6 - modele recharge a chaque appel", py(F, "tests/charge.py", "http://127.0.0.1:8001/v1/predict", "200", "1"))
    arreter("lent")

    # ---------- Etape 7 : 1 puis 2 processus ----------
    F = "etape07_processus.txt"
    ecrire(F, "\n--- 1 processus ---")
    mesure("Etape 7 - 1 processus, 20 clients", py(F, "tests/charge.py", "http://127.0.0.1:8000/v1/predict", "400", "20"))
    ecrire(F, "\n--- terminal 1 (journal, 1 processus, dernieres lignes) ---\n"
           + "\n".join(arreter("api").splitlines()[-4:]) + "\n")
    demarrer("api2", uvicorn("api.main:app", 8000, "--workers", "2"), "http://127.0.0.1:8000/health")
    time.sleep(3)
    ecrire(F, "\n--- 2 processus ---")
    mesure("Etape 7 - 2 processus, 20 clients", py(F, "tests/charge.py", "http://127.0.0.1:8000/v1/predict", "400", "20"))
    journal = arreter("api2")
    ecrire(F, "\n--- terminal 1 (demarrage avec --workers 2) ---\n"
           + "\n".join(l for l in journal.splitlines() if "process" in l or "startup" in l) + "\n")

    # ---------- Etape 8 : brouillon et version securisee ----------
    F = "etape08_terrain.txt"
    Path(".env").write_text("API_KEY=" + secrets.token_urlsafe(32), encoding="ascii")
    CLE = Path(".env").read_text().split("=", 1)[1]
    ecrire(F, f"\n$ Get-Content .env\nAPI_KEY={CLE[:6]}... ({len(CLE)} caracteres, valeur complete dans .env)\n")
    Path("certs").mkdir(exist_ok=True)
    py(F, "-m", "trustme", "-d", "certs")
    demarrer("brouillon", uvicorn("api.brouillon:app", 8001), None)
    demarrer("securisee", uvicorn("api.main_securisee:app", 8443, "--env-file", ".env",
                                  "--ssl-certfile", "certs/server.pem", "--ssl-keyfile", "certs/server.key"),
             "https://127.0.0.1:8443/health")
    py(F, "appel.py", "GET", "https://127.0.0.1:8443/health")
    py(F, "appel.py", "POST", "https://127.0.0.1:8443/v1/predict", "--cle", CLE,
       titre="python appel.py POST https://127.0.0.1:8443/v1/predict --cle $CLE")
    py(F, "appel.py", "POST", "http://127.0.0.1:8001/v1/predict", "--cle", "admin")

    # ---------- Etape 9 : HTTPS contre l'espion ----------
    F = "etape09_https_espion.txt"
    demarrer("espion_http", [PY, "-u", "attaques/espion.py", "9001", "8001"])
    py(F, "appel.py", "POST", "http://127.0.0.1:9001/v1/predict", "--cle", "admin")
    time.sleep(1)
    ecrire(F, "\n--- terminal 4 : espion devant le brouillon (HTTP) ---\n" + arreter("espion_http"))
    demarrer("espion_https", [PY, "-u", "attaques/espion.py", "9443", "8443"])
    py(F, "appel.py", "POST", "https://127.0.0.1:9443/v1/predict", "--cle", CLE,
       titre="python appel.py POST https://127.0.0.1:9443/v1/predict --cle $CLE")
    time.sleep(1)
    ecrire(F, "\n--- terminal 4 : espion devant la version securisee (HTTPS) ---\n" + arreter("espion_https"))

    # ---------- Etape 10 : dictionnaire ----------
    F = "etape10_dictionnaire.txt"
    py(F, "attaques/deviner_cle.py", "http://127.0.0.1:8001/v1/predict")
    py(F, "attaques/deviner_cle.py", "https://127.0.0.1:8443/v1/predict")

    # ---------- Etape 11 : secrets dans le code et l'image ----------
    F = "etape11_secrets.txt"
    ecrire(F, "\n$ Select-String \"CLE_API =\" api\\brouillon.py, api\\main_securisee.py\n")
    for fic in ("api/brouillon.py", "api/main_securisee.py"):
        for n, l in enumerate(Path(fic).read_text().splitlines(), 1):
            if "CLE_API =" in l:
                ecrire(F, f"{fic}:{n}:{l}\n")
    sortie = run(F, ["docker", "build", "--progress=plain", "-f", "Dockerfile.mauvais", "-t", "fraude-api:mauvais", "."])
    sortie += run(F, ["docker", "build", "--progress=plain", "-t", "fraude-api:securisee", "."])
    for img in ("mauvais", "securisee"):
        h = subprocess.run(["docker", "history", "--no-trunc", f"fraude-api:{img}"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
        lignes = [l for l in h.splitlines() if "API_KEY" in l]
        ecrire(F, f"\n$ docker history --no-trunc fraude-api:{img} | Select-String API_KEY\n"
               + ("\n".join(lignes) if lignes else "(aucune ligne)") + "\n")
        run(F, ["docker", "run", "--rm", f"fraude-api:{img}", "printenv", "API_KEY"])
    ecrire(F, "\n--- avertissements de construction ---\n"
           + "\n".join(l for l in sortie.splitlines() if "arning" in l or "SecretsUsed" in l) + "\n")

    # ---------- Etape 12 : entrees piegees ----------
    F = "etape12_validation.txt"
    ecrire(F, "\n--- Brouillon ---")
    py(F, "attaques/entrees_piegees.py", "http://127.0.0.1:8001/v1/predict", "admin")
    ecrire(F, "\n--- Version securisee ---")
    py(F, "attaques/entrees_piegees.py", "https://127.0.0.1:8443/v1/predict", CLE,
       titre="python attaques/entrees_piegees.py https://127.0.0.1:8443/v1/predict $CLE")

    # ---------- Etape 13 : limite de debit ----------
    F = "etape13_debit.txt"
    py(F, "attaques/inonder.py", "http://127.0.0.1:8001/v1/predict", "admin", "100")
    py(F, "attaques/inonder.py", "https://127.0.0.1:8443/v1/predict", CLE, "100",
       titre="python attaques/inonder.py https://127.0.0.1:8443/v1/predict $CLE 100")
    py(F, "appel.py", "POST", "https://127.0.0.1:8443/v1/predict", "--cle", CLE,
       titre="python appel.py POST https://127.0.0.1:8443/v1/predict --cle $CLE")

    # ---------- Etape 14 : erreurs discretes ----------
    F = "etape14_erreurs.txt"
    py(F, "attaques/provoquer_erreur.py", "http://127.0.0.1:8001/v1/predict", "admin")
    py(F, "attaques/provoquer_erreur.py", "https://127.0.0.1:8443/v1/predict", CLE,
       titre="python attaques/provoquer_erreur.py https://127.0.0.1:8443/v1/predict $CLE")
    journal_brouillon = arreter("brouillon")
    b = Path("api/brouillon.py")
    b.write_text(b.read_text().replace("debug=True", "debug=False"), encoding="ascii")
    ecrire(F, "\n--- faille 6 corrigee (debug=False), brouillon relance ---")
    demarrer("brouillon_v2", uvicorn("api.brouillon:app", 8001), None)
    py(F, "attaques/provoquer_erreur.py", "http://127.0.0.1:8001/v1/predict", "admin")

    # ---------- Etape 15 : conteneur sans privileges ----------
    F = "etape15_privileges.txt"
    subprocess.run(["docker", "rm", "-f", "mauvais", "securisee"], capture_output=True)
    run(F, ["docker", "run", "-d", "--name", "mauvais", "-p", "8081:8000", "fraude-api:mauvais"])
    run(F, ["docker", "run", "-d", "--name", "securisee", "-p", "8082:8000", "--env-file", ".env",
            "fraude-api:securisee"])
    for _ in range(40):
        try:
            requests.get("http://127.0.0.1:8082/health", timeout=1); break
        except requests.RequestException:
            time.sleep(0.5)
    py(F, "appel.py", "POST", "http://127.0.0.1:8082/v1/predict", "--cle", CLE,
       titre="python appel.py POST http://127.0.0.1:8082/v1/predict --cle $CLE")
    for c in ("mauvais", "securisee"):
        run(F, ["docker", "exec", c, "whoami"])
        run(F, ["docker", "exec", c, "touch", "models/modele_pirate.pkl"])
        run(F, ["docker", "exec", c, "ls", "-l", "models"])

    # ---------- Etape 16 : journaux ----------
    F = "etape16_journaux.txt"
    journal_secu = arreter("securisee")
    journal_brouillon += arreter("brouillon_v2")
    ecrire(F, "\n--- Terminal 1 (brouillon) : lignes qui contiennent la cle ---\n"
           + "\n".join(l for l in journal_brouillon.splitlines() if "cle=" in l)[:1500] + "\n")
    ecrire(F, "\n--- Terminal 2 (version securisee) ---\n"
           + "\n".join(l for l in journal_secu.splitlines() if "prediction id=" in l)[:600] + "\n")
    for code in ("401", "422", "429"):
        n = sum(1 for l in journal_secu.splitlines() if f'HTTP/1.1" {code}' in l)
        ex = next((l for l in journal_secu.splitlines() if f'HTTP/1.1" {code}' in l), "")
        ecrire(F, f"{ex}\n   -> {n} lignes {code} au total\n")

    # ---------- Etape 17 : nettoyage ----------
    F = "etape17_nettoyage.txt"
    run(F, ["docker", "rm", "-f", "mauvais", "securisee"])
    run(F, ["docker", "rmi", "fraude-api:mauvais"])
finally:
    for nom in list(serveurs):
        arreter(nom)
print("\nTermine. Sorties dans tp10-api/reports")
