# TP 12 - suppression d'urgence de TOUTES les ressources Azure du TP (tout se facture).
# Lancement (depuis tp-mlops) : powershell -ExecutionPolicy Bypass -File tp12\supprimer_tp12.ps1
Set-Location $PSScriptRoot
$fEtat = Join-Path $PSScriptRoot 'etat.json'
if (Test-Path $fEtat) {
    $ep = (Get-Content $fEtat -Raw | ConvertFrom-Json).endpoint
    if ($ep) { az ml online-endpoint delete -n $ep -g rg-tp-mlops -w mlw-tp --yes 2>$null }
}
if ((az group exists -n rg-tp-mlops) -eq 'true') {
    az group delete -n rg-tp-mlops --yes --no-wait
    Write-Host "Suppression du groupe rg-tp-mlops lancee (quelques minutes)."
    for ($i = 0; $i -lt 60; $i++) { if ((az group exists -n rg-tp-mlops) -eq 'false') { break }; Start-Sleep 20 }
}
az group list -o table
Remove-Item $fEtat -ErrorAction SilentlyContinue
Write-Host "Le groupe rg-tp-mlops n'existe plus." -ForegroundColor Green
