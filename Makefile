PY ?= python

.PHONY: install build test judge serve

install:
	$(PY) -m pip install -e ".[dev]"

build:
	$(PY) -m oncall_dojo build

test:
	$(PY) -m pytest -q

judge:
	$(PY) -m oncall_dojo judge --why --expect

serve:
	$(PY) -m oncall_dojo serve
