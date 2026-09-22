.PHONY: help test validate audit registry cli lint

PYTHON ?= python3

help:
	@echo "Claude TPM MCP Skills - Developer Commands"
	@echo "  make test       Run pytest / unittest suite"
	@echo "  make validate   Validate Tier 1 & Tier 2 skills"
	@echo "  make audit      Run full 5-tier repository audit"
	@echo "  make registry   Regenerate skills_registry.json & docs/full_registry.json"
	@echo "  make cli        Launch interactive MCP CLI wizard"
	@echo "  make lint       Run flake8 syntax and style checks"

test:
	$(PYTHON) -m pytest -q || $(PYTHON) -m unittest discover -s tests -p "test_*.py" -v

validate:
	$(PYTHON) scripts/validate_skills.py
	$(PYTHON) scripts/validate_mcp_servers.py

audit:
	$(PYTHON) scripts/audit_all.py

registry:
	$(PYTHON) scripts/generate_registry.py
	$(PYTHON) scripts/generate_full_registry.py

cli:
	$(PYTHON) scripts/mcp_cli.py

lint:
	flake8 . --count --select=E9,F63,F7,F82 --show-source --statistics
