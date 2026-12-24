# TP 9 - execution complete des etapes 1 a 20, sorties enregistrees dans tp9\reports
# Lancement (depuis tp-mlops) : powershell -ExecutionPolicy Bypass -File tp9\run_tp9.ps1
$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $PSScriptRoot
$R = Join-Path $PSScriptRoot 'reports'
$api = Join-Path $root 'fraude-api'
New-Item -ItemType Directory -Force $R | Out-Null
Remove-Item (Join-Path $R '*.txt') -ErrorAction SilentlyContinue

function X([string]$c) { "`n`$ $c"; Invoke-Expression $c }
function Log([string]$f, [scriptblock]$sb) {
    Write-Host "`n===== $f =====" -ForegroundColor Cyan
    $txt = & $sb 2>&1 | ForEach-Object {
        if ($_ -is [System.Management.Automation.ErrorRecord]) { $_.Exception.Message } else { $_ }
    } | Out-String -Width 250
    Add-Content -Path (Join-Path $R $f) -Value $txt -Encoding utf8
    Write-Host $txt
}
function Build([string]$args_) { "`n`$ docker build $args_"; cmd /c "docker build $args_ 2>&1" }
function Mesure([string]$label, [string]$args_, [string]$f) {
    $script:out = $null
    $t = Measure-Command { $script:out = cmd /c "docker build $args_ 2>&1" }
    Add-Content -Path (Join-Path $R $f) -Value ("`n`$ docker build $args_`n" + ($script:out | Out-String)) -Encoding utf8
    $s = [math]::Round($t.TotalSeconds, 1)
    Add-Content -Path (Join-Path $R 'mesures.txt') -Value "$label : $s s" -Encoding utf8
    Write-Host "$label : $s s" -ForegroundColor Yellow
}
function Run-Client([int]$sec, [scriptblock]$during) {
    kubectl delete pod client --ignore-not-found 2>&1 | Out-Null
    "`n`$ kubectl run client --restart=Never --image=fraude-api:1.0 -- python api/client.py $sec"
    kubectl run client --restart=Never --image=fraude-api:1.0 -- python api/client.py $sec
    kubectl wait --for=condition=Ready pod/client --timeout=90s 2>&1 | Out-Null
    if ($during) { & $during }
    do { Start-Sleep 2; $ph = kubectl get pod client -o jsonpath='{.status.phase}' } while ($ph -ne 'Succeeded' -and $ph -ne 'Failed')
    "`n--- sortie du client ---"
    kubectl logs client
    kubectl delete pod client 2>&1 | Out-Null
}
function Pods { kubectl get pods -l app=fraude-api -o json | ConvertFrom-Json | Select-Object -ExpandProperty items }

# --- Docker demarre ? ---
docker info 2>$null | Out-Null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Demarrage de Docker Desktop..."
    Start-Process "C:\Program Files\Docker\Docker\Docker Desktop.exe"
    for ($i = 0; $i -lt 60; $i++) { Start-Sleep 5; docker info 2>$null | Out-Null; if ($LASTEXITCODE -eq 0) { break } }
    if ($LASTEXITCODE -ne 0) { Write-Host "Docker ne repond pas : arret." -ForegroundColor Red; exit 1 }
}

Set-Location $api
$sauvegarde = Join-Path $env:TEMP 'tp9_main.py.bak'
Copy-Item api\main.py $sauvegarde -Force
$corps = '{"montant": 1800, "anciennete": 30, "freq_24h": 4, "nuit": 1}'

# ===== Partie A =====
Log 'etape01_premiers_conteneurs.txt' {
    X '& "$root\.venv\Scripts\python.exe" --version'
    X 'docker run --rm python:3.12-slim python --version'
    "`n`$ docker run --rm python:3.12-slim python -c `"print('Bonjour depuis un conteneur')`""
    cmd /c "docker run --rm python:3.12-slim python -c `"print('Bonjour depuis un conteneur')`" 2>&1"
    docker rm -f essai 2>&1 | Out-Null
    X 'docker run --name essai python:3.12-slim python --version'
    X 'docker ps'; X 'docker ps -a'; X 'docker rm essai'; X 'docker images'
}
Log 'etape02_projet.txt' {
    X '& "$root\.venv\Scripts\python.exe" -c "import sklearn; print(sklearn.__version__)"'
    X 'Get-ChildItem -Recurse -Name -Exclude __pycache__'
}
Mesure 'Etape 6 - premiere construction (fraude-api:1.0)' '-t fraude-api:1.0 .' 'etape06_build.txt'
Log 'etape06_build.txt' { X 'docker images fraude-api' }

Log 'etape07_test_conteneur.txt' {
    docker rm -f fraude 2>&1 | Out-Null
    X 'docker run -d --name fraude -p 8000:8000 fraude-api:1.0'
    Start-Sleep 5
    X 'docker ps'
    X 'Invoke-RestMethod http://localhost:8000/health | ConvertTo-Json -Compress'
    X 'Invoke-RestMethod -Method Post -Uri http://localhost:8000/predict -ContentType "application/json" -Body $corps | ConvertTo-Json -Compress'
    "`n`$ (requete sans 'nuit') -> code HTTP"
    try { Invoke-RestMethod -Method Post -Uri http://localhost:8000/predict -ContentType "application/json" -Body '{"montant": 1800, "anciennete": 30, "freq_24h": 4}' }
    catch { $_.Exception.Response.StatusCode.value__ }
}
Log 'etape08_observer_nettoyer.txt' {
    X 'docker logs fraude'
    X 'docker exec fraude python -c "import sklearn; print(sklearn.__version__)"'
    X 'docker exec fraude ls /app /app/models'
    X 'docker stats --no-stream fraude'
    X 'docker stop fraude'; X 'docker ps -a'; X 'docker rm fraude'; X 'docker ps -a'
}

# Etape 9 : effet de l'ordre des instructions
Add-Content api\main.py "# modification"
Mesure 'Etape 9 - bon ordre, apres modification du code' '-t fraude-api:1.1 .' 'etape09_cache.txt'
@'
FROM python:3.12-slim
WORKDIR /app
COPY . .
RUN pip install --no-cache-dir -r requirements.txt
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
'@ | Set-Content -Encoding ascii Dockerfile.mauvais
Mesure 'Etape 9 - mauvais ordre, premiere fois' '-f Dockerfile.mauvais -t fraude-api:mauvais .' 'etape09_cache.txt'
Add-Content api\main.py "# modification 2"
Mesure 'Etape 9 - mauvais ordre, apres modification du code' '-f Dockerfile.mauvais -t fraude-api:mauvais .' 'etape09_cache.txt'
Copy-Item $sauvegarde api\main.py -Force
Remove-Item Dockerfile.mauvais
Log 'etape09_cache.txt' { X 'docker rmi fraude-api:1.1 fraude-api:mauvais' }

Log 'etape10_transport.txt' {
    X 'docker images fraude-api:1.0'
    X 'docker save -o fraude-api-1.0.tar fraude-api:1.0'
    X '[math]::Round((Get-Item fraude-api-1.0.tar).Length / 1MB, 1)'
    X 'docker rmi fraude-api:1.0'
    X 'docker load -i fraude-api-1.0.tar'
    X 'docker images fraude-api:1.0'
}

# ===== Partie B =====
Log 'etape11_cluster.txt' {
    if ((kind get clusters 2>$null) -contains 'tp-mlops') { "cluster tp-mlops deja present : suppression"; kind delete cluster --name tp-mlops 2>&1 }
    X 'kind create cluster --name tp-mlops'
    X 'kubectl wait --for=condition=Ready node --all --timeout=120s'
    X 'kubectl get nodes'
    X 'kind load docker-image fraude-api:1.0 --name tp-mlops'
}
Log 'etape13_deployer.txt' {
    X 'kubectl apply -f k8s/'
    Start-Sleep 2
    X 'kubectl get pods'
    X 'kubectl rollout status deployment/fraude-api --timeout=180s'
    X 'kubectl get deployments,services,pods'
    $p = (Pods | Select-Object -First 1).metadata.name
    "`n`$ kubectl describe pod $p (Events)"
    kubectl describe pod $p | Select-Object -Last 10
    X "kubectl logs $p"
}
Log 'etape14_service_cluster.txt' {
    "`$ kubectl port-forward service/fraude-api 8080:80   (en arriere-plan)"
    $pf = Start-Process kubectl -ArgumentList 'port-forward', 'service/fraude-api', '8080:80' -PassThru -WindowStyle Hidden
    Start-Sleep 4
    X 'Invoke-RestMethod http://localhost:8080/health | ConvertTo-Json -Compress'
    X 'Invoke-RestMethod -Method Post -Uri http://localhost:8080/predict -ContentType "application/json" -Body $corps | ConvertTo-Json -Compress'
    Stop-Process $pf -ErrorAction SilentlyContinue
}
Log 'etape15_repartition.txt' { Run-Client 10 $null }
Log 'etape16_scale4.txt' {
    X 'kubectl scale deployment fraude-api --replicas=4'
    X 'kubectl get pods'
    X 'kubectl rollout status deployment/fraude-api --timeout=180s'
    X 'kubectl get pods'
    Run-Client 6 $null
}
Log 'etape17_autoreparation.txt' {
    "--- AVANT ---"
    X 'kubectl get pods -l app=fraude-api'
    $p = (Pods | Select-Object -First 1).metadata.name
    X "kubectl delete pod $p"
    "--- APRES ---"
    X 'kubectl get pods -l app=fraude-api'
    Start-Sleep 10
    X 'kubectl get pods -l app=fraude-api'
    X 'kubectl scale deployment fraude-api --replicas=2'
    X 'kubectl rollout status deployment/fraude-api --timeout=120s'
}

# Etape 18 : mise a jour progressive vers 2.0
(Get-Content api\main.py) -replace 'VERSION = "1.0"', 'VERSION = "2.0"' | Set-Content -Encoding ascii api\main.py
Log 'etape18_mise_a_jour.txt' {
    Build '-t fraude-api:2.0 .' | Select-Object -Last 3
    X 'kind load docker-image fraude-api:2.0 --name tp-mlops'
    Run-Client 40 {
        Start-Sleep 5
        X 'kubectl set image deployment/fraude-api api=fraude-api:2.0'
        X 'kubectl rollout status deployment/fraude-api --timeout=120s'
        X 'kubectl rollout history deployment/fraude-api'
    }
}

# Etape 19 : version 2.1 en panne puis retour arriere
(Get-Content api\main.py) -replace 'VERSION = "2.0"', 'VERSION = "2.1"' -replace 'model.pkl', 'modele.pkl' | Set-Content -Encoding ascii api\main.py
Log 'etape19_panne_retour_arriere.txt' {
    Build '-t fraude-api:2.1 .' | Select-Object -Last 3
    X 'kind load docker-image fraude-api:2.1 --name tp-mlops'
    Run-Client 70 {
        Start-Sleep 5
        X 'kubectl set image deployment/fraude-api api=fraude-api:2.1'
        X 'kubectl rollout status deployment/fraude-api --timeout=40s'
        X 'kubectl get pods'
        $bad = (Pods | Where-Object { $_.spec.containers[0].image -eq 'fraude-api:2.1' } | Select-Object -First 1).metadata.name
        "`n`$ kubectl logs $bad | Select-Object -Last 4"
        $l = kubectl logs $bad 2>&1; if (-not $l) { $l = kubectl logs $bad --previous 2>&1 }
        $l | Select-Object -Last 4
        X 'kubectl rollout undo deployment/fraude-api'
        X 'kubectl rollout status deployment/fraude-api --timeout=120s'
        X 'kubectl get pods'
        X 'kubectl rollout history deployment/fraude-api'
    }
}
Copy-Item $sauvegarde api\main.py -Force

# Etape 20 : nettoyage
Log 'etape20_nettoyage.txt' {
    X 'kubectl delete -f k8s/'
    X 'kind delete cluster --name tp-mlops'
    X 'docker rmi fraude-api:2.0 fraude-api:2.1'
    X 'Remove-Item fraude-api-1.0.tar'
    X 'docker images fraude-api'
}
Set-Location $root
Write-Host "`nTermine. Sorties dans tp9\reports ; durees dans tp9\reports\mesures.txt" -ForegroundColor Green
