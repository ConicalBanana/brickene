#* Variables
SHELL := /usr/bin/env bash
PYTHON := python
OS := $(shell python -c "import sys; print(sys.platform)")

ifeq ($(OS),win32)
	PYTHONPATH := $(shell python -c "import os; print(os.getcwd())")
    TEST_COMMAND := set PYTHONPATH=$(PYTHONPATH) && poetry run pytest -c pyproject.toml --cov-report=html --cov=brickene tests/
else
	PYTHONPATH := `pwd`
    TEST_COMMAND := PYTHONPATH=$(PYTHONPATH) poetry run pytest -c pyproject.toml --cov-report=html --cov=brickene tests/
endif

POETRY_EXPORT_PLUGIN := poetry-plugin-export

.PHONY: lock install pre-commit-install formatting test check-codestyle lint install-docs start-docs cleanup help

define ensure_poetry_export_plugin
	@if ! poetry help export >/dev/null 2>&1; then \
		echo "Installing $(POETRY_EXPORT_PLUGIN) for Poetry..."; \
		poetry self add $(POETRY_EXPORT_PLUGIN); \
	fi
endef

lock:
	$(ensure_poetry_export_plugin)
	poetry lock -n && poetry export --without-hashes > requirements.txt

install:
	poetry install -n
	npm ci --prefix brickene/frontend --ignore-scripts
pre-commit-install:
	poetry run pre-commit install

format:
	poetry run ruff format --config pyproject.toml .
	poetry run ruff check --fix --config pyproject.toml .

test:
	$(TEST_COMMAND)
	poetry run coverage-badge -o assets/images/coverage.svg -f

check-codestyle:
	poetry run ruff format --check --config pyproject.toml .
	poetry run ruff check --config pyproject.toml .



lint: test check-codestyle 

install-docs:
	cd docs && npm run install

start-docs:
	cd docs && npm run docs:dev

cleanup:
	find . | grep -E "(__pycache__|\.pyc|\.pyo$$)" | xargs rm -rf
	find . | grep -E ".DS_Store" | xargs rm -rf
	find . | grep -E ".mypy_cache" | xargs rm -rf
	find . | grep -E ".ipynb_checkpoints" | xargs rm -rf
	find . | grep -E ".pytest_cache" | xargs rm -rf
	rm -rf build/

help:
	@echo "lock                                      Lock the dependencies."
	@echo "install                                   Install the project dependencies."
	@echo "pre-commit-install                        Install the pre-commit hooks."
	@echo "format                                    Format the codebase."
	@echo "test                                      Run the tests."
	@echo "check-codestyle                           Check the codebase for style issues."
	@echo "lint                                      Run the tests and check the codebase for style issues."
	@echo "docs install                              Install the documentation server."
	@echo "docs start                                Run the docs server."
	@echo "cleanup                                   Clean the project directory."
	@echo "help                                      Display this help message."
