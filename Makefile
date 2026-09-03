# openDAW-MCP Pipeline Makefile
# Typical workflow: validate scripts → test → lint

VENV := venv/bin/python
EXPORTS := exports

.PHONY: help validate autofix clean test lint gate

help:
	@echo "openDAW-MCP Pipeline"
	@echo ""
	@echo "  make validate        Check all Werkstatt scripts"
	@echo "  make autofix         Auto-fix malformed @param declarations"
	@echo "  make test            Run pytest test suite"
	@echo "  make lint            Run ruff linter"
	@echo "  make gate            Local pre-push CI gate (issue #80)"
	@echo "  make clean           Remove exports"

validate:
	$(VENV) validate_scripts.py --all

autofix:
	$(VENV) autofix_params.py --all

test:
	python -m pytest tests/ -v

lint:
	ruff check server.py opendaw_mcp
	@echo "Ruff lint passed"
clean:
	rm -f $(EXPORTS)/*.wav

# Local pre-push gate (GitHub Actions disabled account-wide, issue #80).
# Runs the offline CI checks; fast subset instead of the 23m full suite.
# The two doc guards mirror ci.yml: they are the only enforcement that exists,
# since Actions never runs. Both drifted red on the public repo before this —
# count_skills crashed on the flat SKILLS/ layout, and reference.md lagged a
# newly registered tool.
gate:
	python scripts/check_tool_registry.py
	python scripts/check_repo_consistency.py
	python scripts/gen_tool_docs.py
	git diff --exit-code docs/tools/reference.md
	python assistant.py --selftest
	ruff check server.py opendaw_mcp assistant.py
	python -m pytest tests/test_lite_mode.py tests/test_opendaw_mcp.py tests/test_phase_mode.py -q
	@echo "gate passed"

# Pre-commit hooks
.PHONY: precommit-install precommit-run precommit-update

precommit-install:
	pip install pre-commit
	pre-commit install

precommit-run:
	pre-commit run --all-files

precommit-update:
	pre-commit autoupdate
