# =====================================================================
# proaktif-bulut-izleme-tez — kök Makefile
# Hat: veri denetimi -> özellikler -> deneyler -> şekiller -> tez tabloları
# Her aşama tamamlandıkça hedefleri buraya eklenir (yönergeler §11).
# =====================================================================
.DEFAULT_GOAL := help
PY := .venv/bin/python

.PHONY: help setup test all tez audit logparse features asama2 asama3 durum

help:
	@echo "make setup  -> .venv kur, requirements-lock.txt'den bağımlılıkları yükle"
	@echo "make test   -> birim testleri"
	@echo "make asama2 -> Aşama 2: özellik seçimi + model × k (uzun; arka planda)"
	@echo "make asama3 -> Aşama 3: eşiğe kalan süre + sağkalım modelleri (uzun)"
	@echo "make durum  -> arka plan koşularının durumu"
	@echo "make audit  -> Aşama 0: veri denetimi (results/denetim_raporu.md)"
	@echo "make features -> Aşama 1: Drain log ayrıştırma + özellik havuzları (results/asama1_raporu.md)"
	@echo "make all    -> tüm hat (aşamalar eklendikçe genişler)"
	@echo "make tez    -> LaTeX tezini derle"

setup:
	python3 -m venv .venv
	.venv/bin/pip install --upgrade pip
	.venv/bin/pip install -r requirements-lock.txt
	.venv/bin/pip install -e . --no-deps

test:
	$(PY) -m pytest -q

all: audit features asama2 asama3

audit:
	$(PY) -m cloudmon.audit

logparse:
	$(PY) -m cloudmon.logparse

features: logparse
	$(PY) -m cloudmon.features
	$(PY) -m cloudmon.rapor_asama1
	$(PY) -m cloudmon.tex

tez:
	$(PY) -m cloudmon.tex
	$(PY) -m cloudmon.rapor_asama2
	cd kou-fbe-latex-tez && latexmk -pdf -interaction=nonstopmode -halt-on-error tez.tex
	$(PY) scripts/ek_denetimi.py kou-fbe-latex-tez/tez.pdf

asama2:
	$(PY) -m cloudmon.asama2 secim
	$(PY) -m cloudmon.asama2 deney
	$(PY) -m cloudmon.asama2 taban
	$(PY) -m cloudmon.rapor_asama2

asama3:
	$(PY) -m cloudmon.asama3 tahmin
	$(PY) -m cloudmon.asama3 tahmin --ek
	$(PY) -m cloudmon.ttt
	$(PY) -m cloudmon.ileri
	$(PY) -m cloudmon.aciklama
	$(PY) -m cloudmon.sagkalim
	$(PY) -m cloudmon.rapor_asama3

durum:
	$(PY) -m cloudmon.durum
