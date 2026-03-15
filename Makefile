.PHONY: dev backend frontend install test

dev:
	@echo "Starting backend and frontend..."
	@trap 'kill 0' EXIT; \
	cd backend && .venv/bin/python main.py & \
	cd frontend && npm run dev & \
	wait

backend:
	cd backend && .venv/bin/python main.py

frontend:
	cd frontend && npm run dev

install:
	cd backend && uv pip install -r requirements.txt
	cd frontend && npm install

test:
	cd backend && .venv/bin/python -m pytest tests/ -v
