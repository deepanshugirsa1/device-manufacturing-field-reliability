SCALE ?= full
DB ?= warehouse.duckdb
export DBT_PROFILES_DIR = .

.PHONY: generate load build analyze test app up ci clean

generate:
	python generate_data.py --scale $(SCALE)

load:
	python pipeline/load_duckdb.py --db $(DB)

build:
	dbt build

analyze:
	python analysis/reliability_report.py --db $(DB)

test:
	PYTHONPATH=. pytest -q

app:
	streamlit run app/streamlit_app.py

# Full local run at 180k serials / ~32M events
up: generate load build analyze

# Fast path used by CI
ci:
	$(MAKE) generate SCALE=ci
	$(MAKE) load
	dbt build
	PYTHONPATH=. pytest -q
	$(MAKE) analyze

clean:
	rm -rf data warehouse.duckdb target dbt_packages logs artifacts
