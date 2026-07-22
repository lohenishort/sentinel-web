.PHONY: install test lint build clean

# Install all workspace packages in editable mode
install:
	uv sync

# Install a specific package
install-%:
	uv sync --package sentinel-web-$*

# Run tests for all packages
test:
	uv run pytest

# Run tests for a specific package
test-%:
	uv run --package sentinel-web-$* pytest packages/sentinel-web-$*/tests/

# Lint all packages
lint:
	ruff check packages/*/src/
	ruff format --check packages/*/src/

# Format all packages
format:
	ruff check --fix packages/*/src/
	ruff format packages/*/src/

# Build a specific package
build-%:
	uv build --package sentinel-web-$*

# Clean build artifacts
clean:
	rm -rf dist/ build/ *.egg-info packages/*/dist packages/*/build packages/*/*.egg-info
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true

# Run full CI suite locally
ci: lint test

# Initialize pre-commit hooks
precommit:
	uv tool install pre-commit
	pre-commit install
