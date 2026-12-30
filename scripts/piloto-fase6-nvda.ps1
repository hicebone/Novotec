# Novotec Fase 6: piloto local seguro y temporal para NVDA (Windows).
# Ejecutar DESDE la raiz del repositorio: powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\piloto-fase6-nvda.ps1
# No utiliza Contabo, ni datos reales, ni abre puertos externos.
$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest
$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$cli = Join-Path $root "backend\novotec_comercial\cli.py"
if (-not (Test-Path $cli)) { throw "No se encuentra backend/novotec_comercial/cli.py. Ejecuta desde un checkout de la rama Fase 6." }

$pythonCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $pythonCmd) { throw "Python 3.11 o superior es obligatorio. Comprueba: python --version" }
$version = & python -c "import sys; print(sys.version_info.major * 100 + sys.version_info.minor)"
if ($LASTEXITCODE -ne 0 -or [int]$version -lt 311) { throw "Se necesita Python 3.11 o superior." }

function New-SyntheticSecret {
    $bytes = New-Object byte[] 24
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
    return ([BitConverter]::ToString($bytes) -replace "-", "")
}

$lab = Join-Path ([System.IO.Path]::GetTempPath()) ("novotec-fase6-nvda-" + [guid]::NewGuid().ToString("N"))
New-Item -Path $lab -ItemType Directory -Force | Out-Null
$oldUser = [Environment]::GetEnvironmentVariable("PANEL_USER", "Process")
$oldPass = [Environment]::GetEnvironmentVariable("PANEL_PASS", "Process")
$oldViewerUser = [Environment]::GetEnvironmentVariable("PANEL_VIEWER_USER", "Process")
$oldViewerPass = [Environment]::GetEnvironmentVariable("PANEL_VIEWER_PASS", "Process")
$oldCsrf = [Environment]::GetEnvironmentVariable("PANEL_CSRF_SECRET", "Process")
try {
    Set-Location $root
    $env:PANEL_USER = "admin_piloto"
    $env:PANEL_PASS = New-SyntheticSecret
    $env:PANEL_VIEWER_USER = "viewer_piloto"
    $env:PANEL_VIEWER_PASS = New-SyntheticSecret
    $env:PANEL_CSRF_SECRET = New-SyntheticSecret
    $db = Join-Path $lab "novotec_commercial.db"
    & python -m backend.novotec_comercial.cli init --db $db
    if ($LASTEXITCODE -ne 0) { throw "No fue posible crear la base temporal." }

    Write-Host ""
    Write-Host "PILOTO NOVOTEC FASE 6 - SOLO EN ESTA COMPUTADORA"
    Write-Host "URL: http://127.0.0.1:8075/comercial"
    Write-Host "Administrador: $($env:PANEL_USER)"
    Write-Host "Clave de administrador: $($env:PANEL_PASS)"
    Write-Host "Consulta: $($env:PANEL_VIEWER_USER)"
    Write-Host "Clave de consulta: $($env:PANEL_VIEWER_PASS)"
    Write-Host ""
    Write-Host "Con NVDA, abre la URL en un navegador de esta PC."
    Write-Host "Usa H para encabezados, T para tablas y Tab/Shift+Tab para controles."
    Write-Host "Para probar el otro rol, usa una ventana privada nueva sin la autenticacion anterior."
    Write-Host "Presiona Ctrl+C aqui para apagar el servidor y limpiar la base temporal."
    Write-Host "No compartas las claves aunque sean temporales."
    Write-Host ""
    & python -m backend.novotec_comercial.cli serve --db $db --host 127.0.0.1 --port 8075
} finally {
    Set-Location $root
    [Environment]::SetEnvironmentVariable("PANEL_USER", $oldUser, "Process")
    [Environment]::SetEnvironmentVariable("PANEL_PASS", $oldPass, "Process")
    [Environment]::SetEnvironmentVariable("PANEL_VIEWER_USER", $oldViewerUser, "Process")
    [Environment]::SetEnvironmentVariable("PANEL_VIEWER_PASS", $oldViewerPass, "Process")
    [Environment]::SetEnvironmentVariable("PANEL_CSRF_SECRET", $oldCsrf, "Process")
    if (Test-Path $lab) {
        Remove-Item -Path $lab -Recurse -Force -ErrorAction SilentlyContinue
    }
}
