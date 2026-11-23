.PHONY: setup descargar stints analisis test lint
setup:
	uv sync --extra descarga
# Descarga manual y moderada desde acb.com (pausa entre peticiones, caché en data/raw/).
descargar:
	uv run --extra descarga python scripts/descargar.py $(TEMPORADA)
stints:
	uv run python scripts/construir_stints.py $(TEMPORADA)
analisis:
	uv run python scripts/analisis.py
test:
	uv run pytest -q
lint:
	uv run ruff check . && uv run ruff format --check .
