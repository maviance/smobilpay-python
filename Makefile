.PHONY: install lint format type-check security test test-unit test-integration \
        smoke-test clean

PYTHON ?= python3

install:
	$(PYTHON) -m pip install -e ".[dev]"

lint:
	ruff check src tests smoke_test

format:
	black src tests smoke_test
	ruff check --fix src tests smoke_test

type-check:
	mypy --strict src/smobilpay smoke_test

security:
	bandit -r src/smobilpay

test: test-unit test-integration

test-unit:
	pytest -m unit --cov=smobilpay --cov-report=term-missing

test-integration:
	pytest -m integration --cov=smobilpay --cov-append --cov-report=term-missing

smoke-test:
	$(PYTHON) -m smoke_test

clean:
	rm -rf build dist *.egg-info .mypy_cache .ruff_cache .pytest_cache .coverage out
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null; true
	find . -name "*.pyc" -delete 2>/dev/null; true
