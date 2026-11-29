# =====================================================================
# proaktif-bulut-izleme-tez — kök Makefile
# Hat: veri denetimi -> özellikler -> deneyler -> şekiller -> tez tabloları
# Her aşama tamamlandıkça hedefleri buraya eklenir (yönergeler §11).
# =====================================================================
.DEFAULT_GOAL := help
PY := .venv/bin/python

.PHONY: help setup test all tez

help:
	@echo "make setup  -> .venv kur, requirements-lock.txt'den bağımlılıkları yükle"
	@echo "make test   -> birim testleri"
	@echo "make all    -> tüm hat (aşamalar eklendikçe genişler)"
	@echo "make tez    -> LaTeX tezini derle"

setup:
	python3 -m venv .venv
	.venv/bin/pip install --upgrade pip
	.venv/bin/pip install -r requirements-lock.txt
	.venv/bin/pip install -e . --no-deps

test:
	$(PY) -m pytest -q

all:
	@echo "Henüz aşama eklenmedi."

tez:
	$(MAKE) -C kou-fbe-latex-tez all
