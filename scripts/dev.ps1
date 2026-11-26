# Equivalente de `make dev` para Windows: backend :8000 con recarga + astro dev :4321. Ctrl+C detiene ambos.
# Uso, desde la raíz del repo:  powershell -ExecutionPolicy Bypass -File scripts\dev.ps1
# Ollama debe estar corriendo (la app de Ollama para Windows lo deja como servicio en :11434).
$ErrorActionPreference = "Stop"
$Raiz = Split-Path -Parent $PSScriptRoot
$backend = Start-Process uv -ArgumentList "run", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000",
    "--reload", "--ws-max-size", "10485760" -WorkingDirectory "$Raiz\backend" -NoNewWindow -PassThru
try {
    Set-Location "$Raiz\frontend"
    npm run dev -- --host 127.0.0.1 --port 4321
} finally {
    taskkill /T /F /PID $backend.Id 2>$null | Out-Null   # /T: también mata a python y al recargador
    Set-Location $Raiz
}
