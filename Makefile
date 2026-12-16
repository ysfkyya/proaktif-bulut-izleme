# =====================================================================
# proaktif-bulut-izleme-tez — kök Makefile
# Hat: veri denetimi -> özellikler -> deneyler -> şekiller -> tez tabloları
# Her aşama tamamlandıkça hedefleri buraya eklenir (yönergeler §11).
# =====================================================================
.DEFAULT_GOAL := help
PY := .venv/bin/python

.PHONY: help setup test all tez audit logparse features asama2 asama3 asama4 asama5 durum

help:
	@echo "make setup  -> .venv kur, requirements-lock.txt'den bağımlılıkları yükle"
	@echo "make test   -> birim testleri"
	@echo "make asama2 -> Aşama 2: özellik seçimi + model × k (uzun; arka planda)"
	@echo "make asama3 -> Aşama 3: eşiğe kalan süre + sağkalım modelleri (uzun)"
	@echo "make durum  -> arka plan koşularının durumu"
	@echo "make audit  -> Aşama 0: veri denetimi (results/denetim_raporu.md)"
	@echo "make features -> Aşama 1: Drain log ayrıştırma + özellik havuzları (results/asama1_raporu.md)"
	@echo "make asama4 -> Aşama 4: arıza öngörüsü"
	@echo "make asama5 -> Aşama 5: LLM önerileri (kayıtlı yanıtlar varsa API çağrılmaz)"
	@echo "make all    -> tüm hat"
	@echo "make tez    -> tez tablolarını/şekillerini üret, LaTeX tezini derle ve denetle"

setup:
	python3 -m venv .venv
	.venv/bin/pip install --upgrade pip
	.venv/bin/pip install -r requirements-lock.txt
	.venv/bin/pip install -e . --no-deps

test:
	$(PY) -m pytest -q

all: audit features asama2 asama3 asama4 asama5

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
	$(PY) -m cloudmon.rapor_asama3
	$(PY) -m cloudmon.rapor_asama4
	$(PY) -m cloudmon.rapor_asama5
	$(PY) -m cloudmon.rapor_ek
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

# Test bir kez raporlanır: test.json varken `sec` ve `test` bilinçli olarak durur; temiz klonda çalışır
asama4:
	$(PY) -m cloudmon.ariza deney
	@if [ -f results/asama4/test.json ]; then echo "asama4: dondurulmus test sonucu kullaniliyor"; \
	else $(PY) -m cloudmon.ariza sec && $(PY) -m cloudmon.ariza test; fi
	$(PY) -m cloudmon.ariza tani
	$(PY) -m cloudmon.rapor_asama4

# Dondurulmuş LLM yanıtları varsa API çağrılmaz; yoksa anahtar (~/.anthropic_key) ve ~2 $ gerekir
asama5:
	@if [ -f results/llm/yanitlar/S12__t5.json ]; then echo "asama5: kayitli LLM yanitlari kullaniliyor"; \
	else $(PY) -m cloudmon.oneri && $(PY) -m cloudmon.llm kos; fi
	$(PY) -m cloudmon.llm degerlendir
	$(PY) -m cloudmon.rapor_asama5

durum:
	$(PY) -m cloudmon.durum
