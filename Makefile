.PHONY: dev test lint type-check build clean

dev:
	python -m pip install --no-deps -e .
	python -m pip install -r requirements-dev.lock
	python -m promptguard run examples/basic/prompts.yml --html .promptguard/report.html

test:
	python -m pytest

lint:
	ruff check src tests scripts benchmarks action-entrypoint.py

type-check:
	mypy src/promptguard

build:
	python -m pip wheel . --no-deps --wheel-dir dist

clean:
	python -c "import shutil; shutil.rmtree('.promptguard', ignore_errors=True); shutil.rmtree('dist', ignore_errors=True)"
