# Equivalente de `make dev` para Windows: backend :8000 con recarga + astro dev :4321. Ctrl+C detiene ambos.
# Uso, desde la raíz del repo:  powershell -ExecutionPolicy Bypass -File scripts\dev.ps1
# Ollama debe estar corriendo (la app de Ollama para Windows lo deja como servicio en :11434).
$ErrorActionPreference = "Stop"
$Raiz = Split-Path -Parent $PSScriptRoot
$backend = Start-Process uv -ArgumentList "run", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000",
    "--reload", "--reload-dir", "app", "--ws-max-size", "10485760" -WorkingDirectory "$Raiz\backend" -NoNewWindow -PassThru
Write-Host "La app queda en http://localhost:4321 (el puerto 8000 es solo la API)."
try {
    Set-Location "$Raiz\frontend"
    npm.cmd run dev -- --host 127.0.0.1 --port 4321
} finally {
    $ErrorActionPreference = "Continue"   # en PowerShell 5.1, stderr de taskkill con "Stop" lanzaría error
    taskkill /T /F /PID $backend.Id 2>&1 | Out-Null   # /T: también mata a python y al recargador
    Set-Location $Raiz
}
