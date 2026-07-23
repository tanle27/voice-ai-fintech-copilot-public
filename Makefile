PYTHON ?= python3
PIP ?= pip3
NPM ?= npm
DOCKER ?= docker
STREAMLIT_PORT ?= 8501
BACKEND_PORT ?= 8000
FRONTEND_PORT ?= 3000
WORKER_SCENARIO_ID ?= SCN_0001

.PHONY: backend frontend worker streamlit test dev install install-frontend

backend:
	$(PYTHON) -m uvicorn src.livekit_backend.api:app --reload --host 0.0.0.0 --port $(BACKEND_PORT)

frontend:
	cd frontend/livekit-room && NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:$(BACKEND_PORT) $(NPM) run dev -- --hostname 0.0.0.0 --port $(FRONTEND_PORT)

worker:
	WORKER_MODE=idle WORKER_SCENARIO_ID=$(WORKER_SCENARIO_ID) $(PYTHON) -m src.livekit_backend.worker_app

streamlit:
	$(PYTHON) -m streamlit run app/streamlit_app.py --server.port $(STREAMLIT_PORT)

test:
	$(PYTHON) -m pytest

install:
	$(PIP) install -r requirements.txt

install-frontend:
	cd frontend/livekit-room && $(NPM) install

dev:
	@command -v "$(DOCKER)" >/dev/null 2>&1 || { \
		echo "docker is required for make dev."; \
		echo "Equivalent local commands:"; \
		echo "  make backend"; \
		echo "  make frontend"; \
		echo "  make worker"; \
		echo "  make streamlit"; \
		exit 1; \
	}
	BACKEND_PORT=$(BACKEND_PORT) FRONTEND_PORT=$(FRONTEND_PORT) STREAMLIT_PORT=$(STREAMLIT_PORT) $(DOCKER) compose up --build
