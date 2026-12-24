# TP 12 - Azure Machine Learning : execution des etapes 0 a 10, sorties dans tp12\reports
# Lancement (depuis tp-mlops) :
#     powershell -ExecutionPolicy Bypass -File tp12\run_tp12.ps1
# Options :
#     -Depuis 6               reprendre a l'etape 6 apres un echec (l'etat est garde dans tp12\etat.json)
#     -Region francecentral   si westeurope est refusee ou saturee
#     -Taille Standard_DS2_v2 si le quota de coeurs est depasse (Azure for Students)
# ATTENTION : tout se facture. L'etape 10 supprime tout ; en cas d'echec en cours de route,
# lancer  powershell -ExecutionPolicy Bypass -File tp12\supprimer_tp12.ps1
param([int]$Depuis = 0, [string]$Region = 'westeurope', [string]$Taille = 'Standard_DS3_v2')

$ErrorActionPreference = 'Continue'
Set-Location $PSScriptRoot
$R = Join-Path $PSScriptRoot 'reports'
New-Item -ItemType Directory -Force $R | Out-Null
$env:AZURE_CORE_ONLY_SHOW_ERRORS = '1'      # pas d'avertissements "preview" dans les rapports
$GROUPE = 'rg-tp-mlops'; $WS = 'mlw-tp'

# ---------- etat persistant (noms des jobs, nom unique du point de terminaison) ----------
$fEtat = Join-Path $PSScriptRoot 'etat.json'
if (Test-Path $fEtat) { $E = Get-Content $fEtat -Raw | ConvertFrom-Json } else { $E = [pscustomobject]@{} }
function Garder([string]$k, $v) { $E | Add-Member -NotePropertyName $k -NotePropertyValue $v -Force; $E | ConvertTo-Json | Set-Content $fEtat -Encoding ascii }
if (-not $E.endpoint) {
    # le nom d'un point de terminaison est unique dans toute la region Azure :
    # "endpoint-fraude-tp" est sans doute deja pris par un autre binome -> suffixe aleatoire
    $suffixe = -join ((48..57) + (97..122) | Get-Random -Count 5 | ForEach-Object { [char]$_ })
    Garder 'endpoint' "endpoint-fraude-tp-$suffixe"
}
$EP = $E.endpoint

# ---------- utilitaires ----------
function X([string]$c) { "`n`$ $c"; Invoke-Expression $c }
function Log([string]$f, [scriptblock]$sb) {
    Write-Host "`n===== $f =====" -ForegroundColor Cyan
    $fichier = Join-Path $R $f
    Set-Content -Path $fichier -Value '' -Encoding utf8
    # chaque ligne est ecrite au fil de l'eau : le rapport reste complet meme si l'etape echoue
    & $sb 2>&1 | ForEach-Object {
        $l = if ($_ -is [System.Management.Automation.ErrorRecord]) { $_.Exception.Message } else { $_ }
        $t = ($l | Out-String -Width 250).TrimEnd()
        Add-Content -Path $fichier -Value $t -Encoding utf8
        Write-Host $t
    }
}
function Ok([string]$quoi) {
    if ($LASTEXITCODE -ne 0) { throw "echec : $quoi (code $LASTEXITCODE)" }
}
function Etape([int]$n) { return ($n -ge $Depuis) }
function Pause-Capture([string]$texte) {
    Write-Host "`n>>> CAPTURE : $texte" -ForegroundColor Yellow
    Read-Host  ">>> Appuyez sur Entree une fois la capture faite (dossier tp12\captures)"
}

try {
# ===== Etape 0 - Installation et connexion =====
if (Etape 0) {
    if (-not (Get-Command az -ErrorAction SilentlyContinue)) {
        Write-Host "Azure CLI absente. Dans un PowerShell ADMINISTRATEUR :" -ForegroundColor Red
        Write-Host "    winget install -e --id Microsoft.AzureCLI" -ForegroundColor Red
        Write-Host "puis fermez et rouvrez PowerShell, et relancez ce script." -ForegroundColor Red
        exit 1
    }
    az account show -o none 2>$null
    if ($LASTEXITCODE -ne 0) { Write-Host "Connexion a Azure (le navigateur va s'ouvrir)..."; az login -o none; Ok 'az login' }
    Log 'etape00_installation.txt' {
        X 'az version'
        X 'az extension add -n ml -y --upgrade'
        X 'az extension list --query "[?name==''ml''].{extension:name, version:version}" -o table'
        X 'az account show --query "{abonnement:name, id:id}" -o table'
    }
}

# ===== Etape 1 - Groupe de ressources, espace de travail, cluster =====
if (Etape 1) {
    Log 'etape01_workspace_cluster.txt' {
        X "az group create -n $GROUPE -l $Region --query `"{nom:name, region:location, etat:properties.provisioningState}`" -o table"; Ok 'groupe de ressources (region refusee ? relancer avec -Region francecentral)'
        "`n(creation de l'espace de travail : 2 a 3 minutes)"
        X "az ml workspace create -n $WS -g $GROUPE --query `"{nom:name, region:location, stockage:storage_account, coffre:key_vault, insights:application_insights}`" -o yaml"; Ok 'espace de travail'
        X "az ml compute create -n cluster-cpu --type AmlCompute --min-instances 0 --max-instances 2 --size $Taille -w $WS -g $GROUPE --query `"{nom:name, taille:size, min:min_instances, max:max_instances}`" -o table"; Ok 'cluster (taille saturee ? relancer avec -Depuis 1 -Taille Standard_DS2_v2)'
        X "az configure --defaults workspace=$WS group=$GROUPE"
        "`n--- ressources creees dans le groupe (stockage, Key Vault, Application Insights...) ---"
        X "az resource list -g $GROUPE --query `"[].{type:type, nom:name}`" -o table"
    }
}
az configure --defaults workspace=$WS group=$GROUPE 2>$null

# ===== Etape 2 - Donnees et environnement versionnes =====
if (Etape 2) {
    Log 'etape02_donnees_environnement.txt' {
        X 'az ml data create -n transactions -v 1 --type uri_file --path ../data/transactions.csv --query "{nom:name, version:version, chemin:path}" -o yaml'
        X 'az ml environment create -f env.yml --query "{nom:name, version:version, image:image}" -o yaml'
        X 'az ml data list -o table'
        X 'az ml environment list --query "[?name==''sklearn-tp'']" -o table'
    }
}

# ===== Etape 3 - Script d'entrainement =====
if (Etape 3) {
    Log 'etape03_script.txt' { X 'Get-Content src\pipeline_azure.py' }
}

# ===== Etape 4 - Job d'entrainement sur le cluster =====
function Lancer-Job([string]$fichier, [string]$extra) {
    $nom = Invoke-Expression "az ml job create -f job.yml $extra --query name -o tsv"
    Ok 'creation du job'
    $nom = ($nom | Select-Object -Last 1).Trim()
    "`n`$ az ml job create -f job.yml $extra   ->   job $nom"
    "(premier lancement : le cluster demarre un noeud, comptez 5 a 10 minutes)"
    X "az ml job stream -n $nom"
    $statut = az ml job show -n $nom --query status -o tsv
    "`nStatut final : $statut"
    X "az ml job show -n $nom --query `"{nom:name, statut:status, experience:experiment_name, studio:services.Studio.endpoint}`" -o yaml"
    if ($statut -ne 'Completed') { throw "le job $nom a echoue : voir  az ml job show -n $nom" }
    $script:dernierJob = $nom
}
if (Etape 4) {
    Log 'etape04_job.txt' { Lancer-Job 'job.yml' '' }
    Garder 'job1' $dernierJob
}

# ===== Etape 5 - Modele au registre =====
function Enregistrer-Modele([string]$job, [int]$version) {
    az ml model show -n detection-fraude -v $version -o none 2>$null
    if ($LASTEXITCODE -eq 0) { "(modele detection-fraude:$version deja au registre)"; return }
    "`n`$ az ml model create -n detection-fraude -v $version --type mlflow_model --path azureml://jobs/$job/outputs/artifacts/model"
    az ml model create -n detection-fraude -v $version --type mlflow_model --path "azureml://jobs/$job/outputs/artifacts/model" --query "{nom:name, version:version}" -o table 2>&1
    if ($LASTEXITCODE -ne 0) {
        "(modele absent de artifacts/model avec cette version de MLflow : on prend la copie ecrite dans outputs/model)"
        X "az ml model create -n detection-fraude -v $version --type mlflow_model --path azureml://jobs/$job/outputs/artifacts/outputs/model --query `"{nom:name, version:version}`" -o table"
        Ok 'enregistrement du modele'
    }
}
if (Etape 5) {
    Log 'etape05_registre.txt' {
        X 'az ml job list --query "[].{nom:name, statut:status, experience:experiment_name}" -o table | Select-Object -First 5'
        Enregistrer-Modele $E.job1 1
        X 'az ml model list -o table'
    }
}

# ===== Etape 6 - Point de terminaison manage, deploiement bleu =====
if (Etape 6) {
    Log 'etape06_endpoint.txt' {
        "Nom du point de terminaison : $EP  (endpoint-fraude-tp + suffixe : le nom doit etre unique dans la region)"
        az ml online-endpoint show -n $EP -o none 2>$null
        if ($LASTEXITCODE -ne 0) {
            X "az ml online-endpoint create -f endpoint.yml -n $EP --query `"{nom:name, auth:auth_mode, etat:provisioning_state}`" -o table"; Ok 'point de terminaison'
        } else { "(point de terminaison $EP deja cree)" }
        "`n(deploiement : construction de l'image + instance, 5 a 15 minutes)"
        X "az ml online-deployment create -f deploy-bleu.yml --endpoint-name $EP --set instance_type=$Taille --all-traffic --query `"{nom:name, modele:model, instance:instance_type, etat:provisioning_state}`" -o table"; Ok 'deploiement bleu (quota ? relancer avec -Depuis 6 -Taille Standard_DS2_v2)'
        X "az ml online-endpoint show -n $EP --query traffic"
        X "az ml online-endpoint show -n $EP --query scoring_uri"
    }
}

# ===== Etape 7 - Appel du point de terminaison =====
function Uri { (az ml online-endpoint show -n $EP --query scoring_uri -o tsv) }
function Cle { (az ml online-endpoint get-credentials -n $EP -o tsv --query primaryKey) }
if (Etape 7) {
    Log 'etape07_appel.txt' {
        X 'Get-Content requete.json'
        X "az ml online-endpoint invoke -n $EP -r requete.json"
        "`n--- appel HTTP direct, comme le ferait une application ---"
        "`$ az ml online-endpoint get-credentials -n $EP -o tsv --query primaryKey"
        $cle = Cle
        "(cle de $($cle.Length) caracteres, non recopiee dans ce rapport)"
        $uri = Uri
        "`$ curl.exe -X POST $uri -H 'Content-Type: application/json' -H 'Authorization: Bearer VOTRE_CLE' -d '@requete.json'"
        $t = Measure-Command { $script:rep = curl.exe -s -X POST $uri -H 'Content-Type: application/json' -H "Authorization: Bearer $cle" -d '@requete.json' }
        $script:rep
        "(duree de l'appel vu du poste : $([math]::Round($t.TotalMilliseconds)) ms)"
    }
}

# ===== Etape 8 - Bascule progressive du trafic et retour arriere =====
if (Etape 8) {
    Log 'etape08_bascule.txt' {
        "--- variante max_depth=8, enregistree en version 2 ---"
        if (-not $E.job2) { Lancer-Job 'job.yml' '--set inputs.max_depth=8'; Garder 'job2' $dernierJob }
        Enregistrer-Modele $E.job2 2
        "`n--- deploiement vert : meme fichier, deux valeurs changees ---"
        (Get-Content deploy-bleu.yml) -replace 'name: bleu', 'name: vert' -replace 'detection-fraude:1', 'detection-fraude:2' |
            Set-Content deploy-vert.yml -Encoding ascii
        X 'Get-Content deploy-vert.yml'
        X "az ml online-deployment create -f deploy-vert.yml --endpoint-name $EP --set instance_type=$Taille --query `"{nom:name, modele:model, etat:provisioning_state}`" -o table"; Ok 'deploiement vert'
        X "az ml online-endpoint show -n $EP --query traffic"
        X "az ml online-endpoint update -n $EP --traffic 'bleu=90 vert=10' -o none"
        X "az ml online-endpoint show -n $EP --query traffic"
        "`n--- 50 requetes : quel deploiement a repondu ? (en-tete azureml-model-deployment) ---"
        $cle = Cle; $uri = Uri; $compte = @{}
        foreach ($i in 1..50) {
            $h = curl.exe -s -i -X POST $uri -H 'Content-Type: application/json' -H "Authorization: Bearer $cle" -d '@requete.json'
            $d = ($h | Select-String '^azureml-model-deployment:\s*(\S+)' | ForEach-Object { $_.Matches[0].Groups[1].Value } | Select-Object -First 1)
            if (-not $d) { $d = 'inconnu' }
            $compte[$d] = 1 + [int]$compte[$d]
        }
        $compte.GetEnumerator() | Sort-Object Name | ForEach-Object { "{0,-8} : {1} requetes sur 50" -f $_.Name, $_.Value }
        "`n--- retour arriere immediat ---"
        X "az ml online-endpoint update -n $EP --traffic 'bleu=100 vert=0' -o none"
        X "az ml online-endpoint show -n $EP --query traffic"
    }
    Pause-Capture "la repartition du trafic dans le portail (ml.azure.com > Endpoints > $EP)"
}

# ===== Etape 9 - Surveillance et cout =====
if (Etape 9) {
    Log 'etape09_surveillance.txt' {
        "--- 30 appels pour alimenter la supervision ---"
        $cle = Cle; $uri = Uri; $durees = @()
        foreach ($i in 1..30) {
            $t = Measure-Command { curl.exe -s -o NUL -X POST $uri -H 'Content-Type: application/json' -H "Authorization: Bearer $cle" -d '@requete.json' }
            $durees += $t.TotalMilliseconds
        }
        $tri = $durees | Sort-Object
        "Latence vue du poste (Internet compris) : mediane {0} ms, min {1} ms, max {2} ms" -f [math]::Round($tri[15]), [math]::Round($tri[0]), [math]::Round($tri[-1])
        X "az ml online-deployment get-logs -n bleu --endpoint $EP --lines 30"
        $id = az ml online-endpoint show -n $EP --query id -o tsv
        "`n`$ az monitor metrics list --resource <id du point de terminaison> --metric RequestsPerMinute,RequestLatency --interval PT1M -o table"
        az monitor metrics list --resource $id --metric RequestsPerMinute,RequestLatency --interval PT1M -o table 2>$null
        "`n`$ az monitor metrics list --resource <id du point de terminaison> --output table"
        az monitor metrics list --resource $id --output table 2>$null
    }
    Write-Host "`nDans le portail (ml.azure.com) : Jobs > tp12-detection-fraude (metriques f1/precision/recall)," -ForegroundColor Yellow
    Write-Host "puis Endpoints > $EP > Monitoring (requetes, latence, erreurs ; les courbes mettent 2 a 5 min a apparaitre)," -ForegroundColor Yellow
    Write-Host "puis portal.azure.com > Cost Management (cout de la seance)." -ForegroundColor Yellow
    Pause-Capture "job termine + metriques, supervision (latence, nombre de requetes), Cost Management"
}

# ===== Etape 10 - Suppression des ressources (obligatoire) =====
if (Etape 10) {
    Log 'etape10_suppression.txt' {
        X "az ml online-endpoint delete -n $EP --yes"
        X "az group delete -n $GROUPE --yes --no-wait"
        "`n(attente de la disparition du groupe, quelques minutes)"
        for ($i = 0; $i -lt 60; $i++) {
            if ((az group exists -n $GROUPE) -eq 'false') { break }
            Start-Sleep 20
        }
        X "az group exists -n $GROUPE"
        X 'az group list -o table'
        "`nSuppression terminee le $(Get-Date -Format 'dd/MM/yyyy HH:mm')."
    }
    Remove-Item $fEtat -ErrorAction SilentlyContinue
    Write-Host "`nToutes les ressources sont supprimees. Relevez le cout total dans Cost Management (il apparait avec 8 a 24 h de retard)." -ForegroundColor Green
}
}
catch {
    Write-Host "`n$($_.Exception.Message)" -ForegroundColor Red
    Write-Host "Corrigez puis reprenez avec :  powershell -ExecutionPolicy Bypass -File tp12\run_tp12.ps1 -Depuis N" -ForegroundColor Red
    Write-Host "Si vous arretez la : SUPPRIMEZ les ressources (elles se facturent) :" -ForegroundColor Red
    Write-Host "    powershell -ExecutionPolicy Bypass -File tp12\supprimer_tp12.ps1" -ForegroundColor Red
    exit 1
}
