.PHONY: install
install:
	uv sync --all-groups
	uv pip install -e .

.PHONY: native
native:
	uv run python src/proper/_native/build.py

# Develops against a local checkout of Bearings instead of the PyPI release.
# `uv sync` (and `make install`) puts the PyPI release back; run this after it.
BEARINGS ?= ../fp40/Bearings/python
.PHONY: dev-bearings
dev-bearings:
	uv pip install -e $(BEARINGS)

.PHONY: test
test:
	uv run pytest -x src/proper tests

.PHONY: lint
lint:
	uv run ruff check src/proper tests
	uv run ty check src/proper
	uv run python bin/check-skill.py

.PHONY: lintfix
lintfix:
	uv run ruff check src/proper tests --fix

.PHONY: coverage
coverage:
	uv run pytest --cov-config=pyproject.toml --cov-report html --cov proper src/proper tests

.PHONY: vendor-hotwire
vendor-hotwire:
	uv run python bin/vendor-hotwire.py

.PHONY: vendor-lexxy
vendor-lexxy:
	uv run python bin/vendor-lexxy.py

.PHONY: docs
docs:
	cd docs && uv run python docs.py

.PHONY: docs-build
docs-build:
	uv run python docs/docs.py build

.PHONY: docs-deploy
docs-deploy:
	rm -rf docs/build
	uv run python docs/docs.py build
	# The zip starts as the Jx skill, which the Proper skill refers to for
	# the syntax of the views; the Proper skill is added to it
	curl -fsSL https://jx.scaletti.dev/skill.zip -o docs/build/skill.zip
	cd skills && zip -r ../docs/build/skill.zip proper -x "*.DS_Store"
	cp proper.svg docs/build/
	rsync --recursive --delete --progress docs/build code:/var/www/properproject/
