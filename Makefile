.PHONY: install lint format type-check security test test-unit test-integration \
        smoke-test smoke-test-vs-java clean

PYTHON ?= python

install:
	$(PYTHON) -m pip install -e ".[dev]"

lint:
	ruff check src tests smoke_test

format:
	black src tests smoke_test
	ruff check --fix src tests smoke_test

type-check:
	mypy --strict src/smobilpay

security:
	bandit -r src/smobilpay

test: test-unit test-integration

test-unit:
	pytest -m unit --cov=smobilpay --cov-report=term-missing

test-integration:
	pytest -m integration --cov=smobilpay --cov-append --cov-report=term-missing

smoke-test:
	$(PYTHON) -m smoke_test

smoke-test-vs-java:
	@mkdir -p out
	$(PYTHON) -m smoke_test 2>&1 | tee out/smoke-python.log
	@(cd ../java && ./gradlew runSmokeTest --console=plain --quiet) 2>&1 | tee out/smoke-java.log
	@echo "----- diff Java vs Python -----"
	@diff -u out/smoke-java.log out/smoke-python.log || true

clean:
	rm -rf build dist *.egg-info .mypy_cache .ruff_cache .pytest_cache .coverage out
