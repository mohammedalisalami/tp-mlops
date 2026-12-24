"""Execute les etapes verifiables du TP 11 et enregistre chaque sortie dans reports/.
Lancement (depuis tp11-projet) : ..\\.venv\\Scripts\\python.exe run_tp11.py
Les etapes qui demandent un navigateur ou un telephone (captures d'ecran) restent manuelles."""
import os, re, socket, subprocess, sys, time
from pathlib import Path

import requests

ICI = Path(__file__).resolve().parent
os.environ.setdefault("API_URL", "http://127.0.0.1:8000/v1/predict")  # evite le detour IPv6 de localhost sous Windows (~1 s par appel)
os.chdir(ICI)
PY = sys.executable
R = ICI / "reports"
R.mkdir(exist_ok=True)
for f in R.glob("*"):
    if f.name != "etape08_django_base.txt":
        f.unlink()
ENV = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
CLE = "cle-app-mobile-tp11"
BENALI = {"montant": "1800", "anciennete": "30", "freq_24h": "4"}
serveurs = {}


def ecrire(fichier, texte):
    with open(R / fichier, "a", encoding="utf-8") as f:
        f.write(texte)
    print(texte, end="", flush=True)


def run(fichier, cmd, titre=None, cwd=None, timeout=900, shell=False):
    titre = titre or (cmd if isinstance(cmd, str) else " ".join(cmd)).replace(PY, "python")
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env=ENV, cwd=cwd, timeout=timeout, shell=shell)
    ecrire(fichier, f"\n$ {titre}\n{p.stdout}{p.stderr}")
    return p.stdout + p.stderr


def demarrer(nom, cmd, attendre=None, cwd=None):
    log = open(R / f"journal_{nom}.log", "w", encoding="utf-8")
    serveurs[nom] = (subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, env=ENV, cwd=cwd), log)
    for _ in range(80 if attendre else 3):
        try:
            if attendre:
                requests.get(attendre, timeout=1)
                return
        except requests.RequestException:
            pass
        time.sleep(0.5)


def arreter(nom):
    p, log = serveurs.pop(nom)
    subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
    p.wait()
    log.close()
    return (R / f"journal_{nom}.log").read_text(encoding="utf-8", errors="replace")


def api_locale(nom, avec_env=True):
    cmd = [PY, "-m", "uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
    if avec_env:
        cmd += ["--env-file", ".env"]
    env_sans = None
    if not avec_env:                 # sans .env, la cle doit quand meme exister pour demarrer
        env_sans = dict(ENV, API_KEY=CLE)
        env_sans.pop("ORIGINES_WEB", None)
    log = open(R / f"journal_{nom}.log", "w", encoding="utf-8")
    serveurs[nom] = (subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT,
                                      env=env_sans or ENV, cwd=ICI / "api"), log)
    for _ in range(80):
        try:
            requests.get("http://127.0.0.1:8000/health", timeout=1); return
        except requests.RequestException:
            time.sleep(0.5)


def appel(fichier, *args, titre=None):
    return run(fichier, [PY, "appel.py", *args], cwd=ICI / "api", titre=titre)


def formulaire_flask(fichier, titre, **valeurs):
    corps = dict(BENALI, nuit="1", **valeurs)
    html = requests.post("http://127.0.0.1:5000/", data=corps, timeout=10).text
    m = re.search(r'<div class="(?:ok|alerte)">\s*(.*?)</div>', html, re.S)
    ecrire(fichier, f"{titre:22}: {' '.join(m.group(1).split()) if m else '(aucun message)'}\n")


def formulaire_django(fichier, titre, session, nuit=True, **valeurs):
    page = session.get("http://127.0.0.1:8080/", timeout=10).text
    jeton = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', page).group(1)
    corps = dict(BENALI, csrfmiddlewaretoken=jeton, **valeurs)
    if nuit:
        corps["nuit"] = "on"
    html = session.post("http://127.0.0.1:8080/", data=corps, timeout=15,
                        headers={"Referer": "http://127.0.0.1:8080/"}).text
    msgs = re.findall(r'<div class="(?:ok|alerte)">\s*(.*?)</div>', html, re.S)
    msgs += re.findall(r'<ul class="errorlist[^"]*"[^>]*>\s*<li>(.*?)</li>', html, re.S)
    texte = " | ".join(" ".join(m.split()) for m in msgs) or "(aucun message)"
    ecrire(fichier, f"{titre:22}: {texte}\n")
    ref = re.search(r"reference (\w+)", texte)
    return ref.group(1) if ref else None


try:
    # ---------- Etape 2 : API avec CORS ----------
    F = "etape02_api_cors.txt"
    ecrire(F, "$ Get-Content .env\n" + (ICI / "api/.env").read_text())
    api_locale("api")
    appel(F, "GET", "http://127.0.0.1:8000/health")
    appel(F, "POST", "http://127.0.0.1:8000/v1/predict", "--cle", CLE)
    run(F, [PY, "verifier_cors.py"], cwd=ICI / "api")
    ecrire(F, "\n--- terminal 1 (demarrage) ---\n" + "\n".join(
        l for l in (R / "journal_api.log").read_text().splitlines() if "origines" in l or "Uvicorn" in l) + "\n")
    # diagnostic : API lancee sans --env-file
    arreter("api")
    api_locale("api_sans_env", avec_env=False)
    ecrire(F, "\n--- diagnostic : API lancee sans --env-file .env ---")
    run(F, [PY, "verifier_cors.py"], cwd=ICI / "api")
    ecrire(F, "\n".join(l for l in arreter("api_sans_env").splitlines() if "origines" in l) + "\n")
    api_locale("api")

    # ---------- Etape 3 : adresse du poste ----------
    F = "etape03_adresse.txt"
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("192.0.2.1", 80)); ip = s.getsockname()[0]
    except OSError:
        ip = "127.0.0.1"
    s.close()
    ecrire(F, f"Adresse IPv4 du poste : {ip}\n")
    appel(F, "GET", f"http://{ip}:8000/health")

    # ---------- Etapes 4 et 5 : Flask v1 puis v2 ----------
    F = "etape04_05_flask.txt"
    demarrer("flask_v1", [PY, "-m", "flask", "--app", "web_flask/app_v1", "run", "--port", "5000"],
             "http://127.0.0.1:5000/")
    ecrire(F, "--- version 1 (seule verification : est-ce un nombre ?) ---\n")
    formulaire_flask(F, "Benali")
    formulaire_flask(F, "montant -5", montant="-5")
    formulaire_flask(F, "montant abc", montant="abc")
    ecrire(F, "\n--- terminal 3 (Flask) ---\n" + arreter("flask_v1")[:600] + "\n")
    demarrer("flask_v2", [PY, "-m", "flask", "--app", "web_flask/app", "run", "--port", "5000"],
             "http://127.0.0.1:5000/")
    ecrire(F, "\n--- version 2 (memes bornes que l'API) ---\n")
    formulaire_flask(F, "Benali")
    formulaire_flask(F, "montant -5", montant="-5")
    arreter("flask_v2")

    # ---------- Etape 9 : Django ----------
    F = "etape09_django.txt"
    demarrer("django", [PY, "manage.py", "runserver", "8080", "--noreload"],
             "http://127.0.0.1:8080/", cwd=ICI / "web_django")
    sess = requests.Session()
    ref_benali = formulaire_django(F, "Benali", sess)
    formulaire_django(F, "montant -5 (serveur)", sess, montant="-5")
    formulaire_django(F, "250, 84, 1, jour", sess, nuit=False, montant="250", anciennete="84", freq_24h="1")
    formulaire_django(F, "12000, 2, 15, nuit", sess, montant="12000", anciennete="2", freq_24h="15")
    journal_api = arreter("api")
    formulaire_django(F, "API arretee", sess)
    api_locale("api")
    run(F, [PY, "manage.py", "shell", "-c",
            "from fraude.models import Verification as V\n"
            "print('DATE                 MONTANT ANCIENNETE FREQ24H NUIT PROBA  FRAUDE ID_REQUETE')\n"
            "[print(v.date.strftime('%Y-%m-%d %H:%M:%S'), f'{v.montant:8}', f'{v.anciennete:6}', "
            "f'{v.freq_24h:7}', ' oui' if v.nuit else ' non', f'{v.probabilite:6}', "
            "' oui ' if v.fraude else ' non ', v.id_requete) for v in V.objects.order_by('-date')]"],
        cwd=ICI / "web_django", titre="historique (administration Django > Verifications)")
    ecrire(F, "\n--- terminal 1 (journal de l'API) ---\n"
           + "\n".join(l for l in journal_api.splitlines() if "prediction id=" in l) + "\n")

    # ---------- Etape 12 : couche service sans ecran ----------
    F = "etape12_service.txt"
    demarrer("muet", [PY, "-u", "muet.py"])
    run(F, ["node", "--no-warnings", "essai.mjs"], cwd=ICI / "app_mobile")

    # ---------- Etape 13/14 : l'ecran compile pour le web ----------
    F = "etape14_export_web.txt"
    sortie = run(F, "npx expo export --platform web --output-dir dist", cwd=ICI / "app_mobile",
                 shell=True, titre="npx expo export --platform web (verifie que l'ecran compile)")
    ecrire(F, "\n(resultat : " + ("compilation reussie" if "Exported" in sortie or "dist" in sortie
                                  else "voir la sortie ci-dessus") + ")\n")

    # ---------- Etape 15 : API dans un conteneur ----------
    F = "etape15_conteneur.txt"
    arreter("api")
    subprocess.run(["docker", "rm", "-f", "fraude-tp11", "sans-cors"], capture_output=True)
    sortie = run(F, ["docker", "build", "-t", "fraude-api:tp11", "."], cwd=ICI / "api", timeout=1800)
    ecrire(F, "(construction : " + ("reussie" if "naming to" in sortie else "ECHEC") + ")\n")
    run(F, ["docker", "run", "-d", "--name", "fraude-tp11", "-p", "8000:8000", "--env-file", ".env",
            "fraude-api:tp11"], cwd=ICI / "api")
    for _ in range(60):
        try:
            requests.get("http://127.0.0.1:8000/health", timeout=1); break
        except requests.RequestException:
            time.sleep(0.5)
    run(F, ["docker", "ps", "--filter", "name=fraude-tp11", "--format", "{{.Names}}  {{.Status}}  {{.Ports}}"])
    appel(F, "POST", "http://127.0.0.1:8000/v1/predict", "--cle", CLE)

    # ---------- Etape 16 : trace de bout en bout ----------
    F = "etape16_trace.txt"
    p = subprocess.run(["node", "--input-type=module", "-e",
                        "import {API} from './src/config.js'; import {predire} from './src/service.js';"
                        "const p = await predire(API,{montant:1800,anciennete:30,freq_24h:4,nuit:1});"
                        "console.log('application : modele '+p.version_modele+' - ref. '+p.id_requete)"],
                       capture_output=True, text=True, cwd=ICI / "app_mobile")
    ecrire(F, p.stdout + p.stderr)
    ref_django = formulaire_django(F, "Django", sess)
    ecrire(F, f"reference Django : {ref_django}\n")
    run(F, ["docker", "logs", "fraude-tp11"])

    # ---------- Etape 17 : plan de tests ----------
    F = "etape17_plan_de_tests.txt"
    node = lambda titre, api_expr, corps="benali": subprocess.run(
        ["node", "--input-type=module", "-e",
         "import {API} from './src/config.js'; import {predire} from './src/service.js';"
         "const benali={montant:1800,anciennete:30,freq_24h:4,nuit:1};"
         f"try {{ const p = await predire({api_expr}, {corps});"
         " console.log('verdict '+(p.fraude?'Fraude probable':'Transaction normale')+', '+p.probabilite+', modele '+p.version_modele+', ref. '+p.id_requete) }"
         " catch(e) { console.log(e.message) }"],
        capture_output=True, text=True, cwd=ICI / "app_mobile").stdout.strip()
    ecrire(F, f"1 Mme Benali          : {node('', 'API')}\n")
    ecrire(F, f"2 montant = -5        : {node('', 'API', '{...benali, montant:-5}')}\n")
    ecrire(F, f"3 mauvaise cle        : {node('', '{...API, cle:\"cle-perdue\"}')}\n")
    subprocess.run(["docker", "stop", "fraude-tp11"], capture_output=True)
    ecrire(F, f"4 conteneur arrete    : application -> {node('', 'API')}\n")
    formulaire_django(F, "4 conteneur arrete    : Django", sess)
    subprocess.run(["docker", "start", "fraude-tp11"], capture_output=True)
    time.sleep(4)
    t0 = time.time()
    msg = node('', '{...API, url:"http://localhost:8998"}')
    ecrire(F, f"5 API muette          : {msg} (apres {time.time() - t0:.1f} s)\n")
    subprocess.run(["docker", "rm", "-f", "fraude-tp11"], capture_output=True)
    subprocess.run(["docker", "run", "-d", "--name", "sans-cors", "-p", "8000:8000", "-e",
                    f"API_KEY={CLE}", "fraude-api:tp11"], capture_output=True)
    time.sleep(5)
    ecrire(F, "6 sans CORS (pre-verification du navigateur simulee) :")
    run(F, [PY, "verifier_cors.py"], cwd=ICI / "api")
    run(F, ["docker", "logs", "sans-cors"])
    subprocess.run(["docker", "rm", "-f", "sans-cors"], capture_output=True)
    subprocess.run(["docker", "run", "-d", "--name", "fraude-tp11", "-p", "8000:8000", "--env-file",
                    ".env", "fraude-api:tp11"], capture_output=True, cwd=ICI / "api")
    time.sleep(5)
    avant = subprocess.run(["docker", "logs", "fraude-tp11"], capture_output=True, text=True).stderr.count("prediction id=")
    formulaire_django(F, "7 Django montant -5", sess, montant="-5")
    apres = subprocess.run(["docker", "logs", "fraude-tp11"], capture_output=True, text=True).stderr.count("prediction id=")
    ecrire(F, f"   lignes 'prediction' dans le journal : {avant} avant, {apres} apres\n")
    ecrire(F, "8 mode avion (telephone) : non joue (pas de telephone sur ce poste)\n")
finally:
    for nom in list(serveurs):
        arreter(nom)
print("\nTermine. Sorties dans tp11-projet/reports")
