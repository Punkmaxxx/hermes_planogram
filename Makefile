.PHONY: install seed run test lint type

install:
	pip install -e '.[dev]'

seed:
	python -m planogram.seed

run:
	uvicorn planogram.main:app --reload

test:
	pytest -q

lint:
	ruff check .

type:
	mypy src
