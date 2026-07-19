.PHONY: install dev test build

install:
	python3 -m venv .venv
	.venv/bin/pip install -e 'backend[dev]'
	cd frontend && bun install --frozen-lockfile

dev:
	@echo "Run these in separate terminals:"
	@echo ".venv/bin/uvicorn netmentor.main:app --app-dir backend --reload"
	@echo "cd frontend && bun run dev"

test:
	.venv/bin/pytest backend/tests
	cd frontend && bun run build

build:
	cd frontend && bun run build
