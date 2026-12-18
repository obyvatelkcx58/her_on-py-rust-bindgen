SHELL := /bin/bash

.DEFAULT_GOAL := help

PYTHON ?= python3
UVX ?= uvx
BIN ?= bin/pyinterop
DIST_DIR ?= bin/dist
# make fmt and make lint run these versions, whatever is installed.
RUFF := $(UVX) ruff@0.17.7
MYPY := $(UVX) mypy@2.4.1
# The Python code of this repository, which they format and check: not that of a submodule.
PYTHON_CODE := src tests

export PYTHONPATH := src
export PYTHONDONTWRITEBYTECODE := 1

.PHONY: help build dist test e2e fmt lint

help: ## Show available targets
	@grep -hE '^[a-zA-Z0-9_-]+:.*## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*## "} {printf "  %-8s %s\n", $$1, $$2}'

# One file with the templates in it, a Python zip application: Python 3.11+ runs it on any OS.
build: ## Build the pyinterop CLI into BIN (default: bin/pyinterop)
	@mkdir -p '$(dir $(BIN))'
	$(PYTHON) -c 'import sys, zipapp; zipapp.create_archive("src", sys.argv[1], interpreter="/usr/bin/env python3", main="pyinterop.cli:main", filter=lambda path: "__pycache__" not in path.parts)' '$(BIN)'

dist: ## Build the pyinterop CLI into DIST_DIR, to hand out prebuilt
	$(MAKE) --no-print-directory build BIN='$(DIST_DIR)/pyinterop'

test: ## Run the tests of the CLI: they need Python alone
	$(PYTHON) -m unittest discover --start-directory tests

# In target/e2e, which keeps the pyo3_bindgen it builds the first time (some minutes).
e2e: ## Generate the bindings of the Python package of tests/testdata into a workspace and run its Rust tests (needs cargo and the network)
	$(PYTHON) -m unittest --verbose tests/e2e.py

fmt: ## Format the Python code
	$(RUFF) format $(PYTHON_CODE)

lint: ## Check the formatting (as make fmt leaves it), and run the lints of Ruff and mypy
	$(RUFF) format --check $(PYTHON_CODE)
	$(RUFF) check $(PYTHON_CODE)
	$(MYPY)
