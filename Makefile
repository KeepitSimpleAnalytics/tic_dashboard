.PHONY: help dashboard-up dashboard-down api-dev web-dev api-shell api-test ddl-apply lint

# Default target
help:
	@echo "Raleigh Transparency Studio - Development Commands"
	@echo ""
	@echo "Docker Commands:"
	@echo "  make dashboard-up    - Start all services (ClickHouse, API, Web)"
	@echo "  make dashboard-down  - Stop all services"
	@echo "  make api-shell       - Open shell in API container"
	@echo ""
	@echo "Development Commands:"
	@echo "  make api-dev         - Run API locally with hot reload"
	@echo "  make web-dev         - Run frontend locally with hot reload"
	@echo "  make api-test        - Run API tests"
	@echo ""
	@echo "Database Commands:"
	@echo "  make ddl-apply       - Apply materialized views to ClickHouse"
	@echo "  make ch-shell        - Open ClickHouse client shell"
	@echo ""
	@echo "Code Quality:"
	@echo "  make lint            - Run linters on all code"
	@echo "  make format          - Format all code"

# Docker commands
dashboard-up:
	docker compose up -d
	@echo "Dashboard starting..."
	@echo "  API: http://localhost:8050"
	@echo "  Web: http://localhost:3050"
	@echo "  ClickHouse: http://localhost:8123"

dashboard-down:
	docker compose down

api-shell:
	docker compose exec tic-api /bin/bash

ch-shell:
	docker compose exec clickhouse clickhouse-client --database=tic

# Local development
api-dev:
	cd api && uv run uvicorn src.dashboard_api.main:app --reload --host 0.0.0.0 --port 8050

web-dev:
	cd web && npm run dev

# Testing
api-test:
	cd api && uv run pytest -v

# Database
ddl-apply:
	@echo "Applying materialized views..."
	@for f in scripts/ddl/dashboard/*.sql; do \
		echo "Running $$f..."; \
		docker compose exec -T clickhouse clickhouse-client --database=tic < $$f; \
	done
	@echo "Done!"

# Code quality
lint:
	cd api && uv run ruff check src tests
	cd web && npm run lint

format:
	cd api && uv run ruff format src tests
	cd web && npm run format
