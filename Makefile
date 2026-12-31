# Shared Renovate presets - local test runner.
#
# Runs the pytest suite over the presets in presets/. CI runs the same target.

UV ?= uv

.DEFAULT_GOAL := test
.PHONY: test

test: ## Run the preset test suite
	$(UV) run --locked pytest
