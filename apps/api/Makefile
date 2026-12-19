.PHONY: dev migrate seed test lint

dev:
	uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

migrate:
	alembic upgrade head

seed:
	python -m scripts.seed

test:
	pytest tests/ -q

lint:
	ruff check app tests scripts bin

install:
	pip install -r requirements.txt

new-migration:
	alembic revision --autogenerate -m "$(msg)"
