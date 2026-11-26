# Equivalente de `make setup` para Windows (PowerShell 5.1 o 7).
# Uso, desde la raíz del repo:  powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
# Requisitos: uv (https://docs.astral.sh/uv/), Node 20+ y Ollama para Windows.
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"   # Invoke-WebRequest es muy lento con la barra de progreso
$Raiz = Split-Path -Parent $PSScriptRoot
$Voz = "es_MX-claude-high"
$KokoroUrl = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0"

foreach ($cmd in "uv", "node", "npm") {
    if (-not (Get-Command $cmd -ErrorAction SilentlyContinue)) { throw "Falta '$cmd' en el PATH. Instálalo y abre otra terminal." }
}
function Ejecutar { & $args[0] $args[1..($args.Count - 1)]; if ($LASTEXITCODE -ne 0) { throw "Falló: $args" } }

Set-Location $Raiz
if (-not (Test-Path .env)) { Copy-Item .env.example .env }

Set-Location backend
Ejecutar uv sync
if (-not (Test-Path "voces\$Voz.onnx")) { Ejecutar uv run python -m piper.download_voices --download-dir voces $Voz }
New-Item -ItemType Directory -Force voces\kokoro | Out-Null
foreach ($f in "kokoro-v1.0.onnx", "voices-v1.0.bin") {
    if (-not (Test-Path "voces\kokoro\$f")) { Invoke-WebRequest "$KokoroUrl/$f" -OutFile "voces\kokoro\$f" }
}
uv run python ..\scripts\generar_cv_ejemplo.py
if ($LASTEXITCODE -ne 0) { Write-Warning "Falta tests/fixtures/cv_ejemplo.txt" }
Ejecutar uv run python ..\scripts\generar_audio_prueba.py

Set-Location ..\frontend
Ejecutar npm.cmd install   # npm.cmd, no npm: npm.ps1 truena si se le pasan argumentos desde una función
Set-Location $Raiz
Write-Host "Listo. Para abrir la app: dev.cmd"
