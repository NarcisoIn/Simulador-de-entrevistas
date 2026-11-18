# Simulador de entrevistas técnicas. Las recetas corren en bash; los comandos para escribir a mano
# en la terminal (fish) están en `make help`.
SHELL := bash
.SHELLFLAGS := -eu -o pipefail -c
.ONESHELL:
.DEFAULT_GOAL := help

VOZ := es_MX-claude-high
WS_MAX := 10485760
KOKORO_URL := https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0

.PHONY: help setup dev test e2e smoke run ollama bench

help:
	@echo "make setup   instala dependencias, descarga la voz de Piper y genera los fixtures"
	@echo "make dev     backend :8000 con recarga + astro dev :4321"
	@echo "make test    pytest (backend) + astro check (frontend)"
	@echo "make e2e     Playwright con AI_MODE=mock"
	@echo "make smoke   prueba real contra Ollama y GPU; escribe docs/metricas.md"
	@echo "make run     compila Astro y sirve todo en http://localhost:8000"
	@echo "make ollama  lanza Ollama con un modelo y una petición a la vez (no es servicio de systemd)"
	@echo ""
	@echo "Ollama a mano en fish (otra terminal):"
	@echo "  OLLAMA_NUM_PARALLEL=1 OLLAMA_MAX_LOADED_MODELS=1 OLLAMA_FLASH_ATTENTION=1 ollama serve"
	@echo "Verificar GPU en fish:  ollama ps; and nvidia-smi"

setup:
	test -f .env || cp .env.example .env
	cd backend && uv sync
	if [ ! -f voces/$(VOZ).onnx ]; then uv run python -m piper.download_voices --download-dir voces $(VOZ); fi
	mkdir -p voces/kokoro
	for f in kokoro-v1.0.onnx voices-v1.0.bin; do [ -f voces/kokoro/$$f ] || curl -fL -o voces/kokoro/$$f $(KOKORO_URL)/$$f; done
	uv run python ../scripts/generar_cv_ejemplo.py || echo "Aviso: falta tests/fixtures/cv_ejemplo.txt"
	uv run python ../scripts/generar_audio_prueba.py
	cd ..
	if [ -f frontend/package.json ]; then cd frontend && npm install; else echo "frontend/ sin package.json: se omite npm install"; fi

dev:
	./scripts/dev.sh

test:
	cd backend && uv run pytest -q
	cd ..
	if [ -f frontend/package.json ]; then cd frontend && npx astro check; else echo "frontend/ sin package.json: se omite astro check"; fi

e2e:
	./scripts/e2e.sh

smoke:
	cd backend && AI_MODE=real uv run python ../scripts/smoke_real.py

bench:
	cd backend && uv run python ../scripts/bench_modelos.py qwen2.5:7b

run:
	if [ -f frontend/package.json ]; then (cd frontend && npm run build); fi
	cd backend && SERVE_FRONTEND=1 uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 --ws-max-size $(WS_MAX)

ollama:
	OLLAMA_NUM_PARALLEL=1 OLLAMA_MAX_LOADED_MODELS=1 OLLAMA_FLASH_ATTENTION=1 ollama serve
