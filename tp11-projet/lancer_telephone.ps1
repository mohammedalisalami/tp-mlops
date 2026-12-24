# TP11 - lancer l'API + le serveur Expo pour tester l'application sur un telephone (Expo Go).
# Usage, depuis tp11-projet :  powershell -ExecutionPolicy Bypass -File lancer_telephone.ps1
# Ne pas lancer en meme temps que run_tp11.py (memes ports et meme conteneur).
$ErrorActionPreference = 'Continue'
Set-Location $PSScriptRoot

# 1. L'API dans son conteneur, publiee sur toutes les interfaces (le telephone doit la joindre)
docker image inspect fraude-api:tp11 *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Image fraude-api:tp11 absente : construction (quelques minutes la premiere fois)..."
    docker build -t fraude-api:tp11 api
}
docker rm -f fraude-tp11 *> $null
docker run -d --name fraude-tp11 -p 8000:8000 --env-file api/.env fraude-api:tp11 | Out-Null

$ok = $false
foreach ($i in 1..30) {
    try { Invoke-RestMethod http://127.0.0.1:8000/health -TimeoutSec 2 | Out-Null; $ok = $true; break }
    catch { Start-Sleep 1 }
}
if (-not $ok) { Write-Host "L'API ne repond pas : voir  docker logs fraude-tp11"; exit 1 }

# 2. Adresse du poste sur le wifi : c'est celle que l'application utilisera
$ip = (Get-NetIPAddress -AddressFamily IPv4 |
       Where-Object { $_.InterfaceAlias -notmatch 'vEthernet|Loopback|WSL' -and $_.IPAddress -notmatch '^(127|169\.254)' } |
       Select-Object -First 1).IPAddress
Write-Host ""
Write-Host "API prete : http://${ip}:8000/health  (ouvrir cette adresse dans le navigateur du telephone pour verifier)"
Write-Host "Telephone sur le MEME wifi que ce poste, application Expo Go installee."
Write-Host "Scanner le QR code ci-dessous (Android : depuis Expo Go ; iPhone : appareil photo)."
Write-Host "Ctrl+C pour arreter Expo, puis :  docker rm -f fraude-tp11"
Write-Host ""

# 3. Serveur Expo : affiche le QR code
Set-Location app_mobile
npx expo start --lan
