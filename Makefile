# Simulador de entrevistas técnicas. Las recetas corren en bash; los comandos para escribir a mano
# en la terminal (fish) están en `make help`.
SHELL := bash
.SHELLFLAGS := -eu -o pipefail -c
.ONESHELL:
.DEFAULT_GOAL := help

VOZ := es_MX-claude-high
WS_MAX := 10485760
KOKORO_URL := https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0

.PHONY: help setup dev test e2e smoke run lan ollama bench

help:
	@echo "make setup   instala dependencias, descarga la voz de Piper y genera los fixtures"
	@echo "make dev     backend :8000 con recarga + astro dev :4321"
	@echo "make test    pytest (backend) + astro check (frontend)"
	@echo "make e2e     Playwright con AI_MODE=mock"
	@echo "make smoke   prueba real contra Ollama y GPU; escribe docs/metricas.md"
	@echo "make run     compila Astro y sirve todo en http://localhost:8000"
	@echo "make lan     como run, pero en https://IP-local:8000 para probar desde el teléfono"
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

# Igual que `run`, pero abierto a la red local con HTTPS autofirmado (el micrófono del teléfono exige HTTPS).
# ponytail: certificado autofirmado por IP; el navegador advierte una vez. mkcert si molesta.
lan:
	IP=$$(ip -4 route get 1.1.1.1 | awk '{for(i=1;i<NF;i++) if($$i=="src") print $$(i+1)}')
	CERTS=$$HOME/.local/share/simulador-certs; mkdir -p $$CERTS
	if [ ! -f $$CERTS/$$IP.pem ]; then
		openssl req -x509 -newkey rsa:2048 -nodes -days 30 -keyout $$CERTS/$$IP.key -out $$CERTS/$$IP.pem \
			-subj "/CN=simulador" -addext "subjectAltName=IP:$$IP" 2>/dev/null
	fi
	if [ -f frontend/package.json ]; then (cd frontend && npm run build); fi
	echo "Abre https://$$IP:8000 en el teléfono (misma red) y acepta la advertencia del certificado."
	cd backend && SERVE_FRONTEND=1 ALLOWED_HOSTS=localhost,127.0.0.1,$$IP \
		CORS_ORIGINS=https://$$IP:8000,http://localhost:4321 \
		uv run uvicorn app.main:app --host 0.0.0.0 --port 8000 --ws-max-size $(WS_MAX) \
		--ssl-keyfile $$CERTS/$$IP.key --ssl-certfile $$CERTS/$$IP.pem

ollama:
	OLLAMA_NUM_PARALLEL=1 OLLAMA_MAX_LOADED_MODELS=1 OLLAMA_FLASH_ATTENTION=1 ollama serve
