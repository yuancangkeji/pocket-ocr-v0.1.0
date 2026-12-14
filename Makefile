.PHONY: install dev run test lint format docker-build docker-run

install:
	python -m pip install -e .

dev:
	python -m pip install -e ".[dev]"

run:
	uvicorn pocket_ocr.api:app --reload --host 127.0.0.1 --port 8000

test:
	python -m unittest discover -s tests -t . -v

lint:
	ruff check .

format:
	ruff check --fix .
	ruff format .

docker-build:
	docker build -t pocket-ocr:local .

docker-run:
	docker run --rm -p 8000:8000 pocket-ocr:local
