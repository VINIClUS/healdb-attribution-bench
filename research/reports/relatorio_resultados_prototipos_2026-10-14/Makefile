# Relatório consolidado de resultados dos protótipos (2026-10-14).
# Só leitura sobre as fontes; nenhum alvo chama serviço externo nem roda experimento ou script do projeto.
# Uso: make tudo | make verificar.  Python: python3 -I com a biblioteca padrão e o PyYAML do sistema.

PY      := python3 -I -B
AQUI    := $(abspath .)
COMMON  := $(abspath ../common)
BUILD   := $(abspath ../../build/relatorio_resultados_prototipos_2026-10-14)
LATEX   := pdflatex -no-shell-escape -interaction=nonstopmode -halt-on-error
EPOCH   := 1792018800

.PHONY: tudo valores md figuras matriz tex pdf manifesto verificar depois

tudo: valores md figuras matriz pdf depois manifesto verificar

valores:
	$(PY) scripts/extrair.py

md: valores
	$(PY) scripts/montar.py

figuras: valores
	$(PY) scripts/figuras.py

matriz: valores
	$(PY) scripts/matriz.py

tex: md
	$(PY) scripts/md_para_tex.py

# pdflatex until the log stops asking for a rerun (at most 4 passes); intermediates stay in research/build/.
pdf: tex figuras
	@mkdir -p $(BUILD)
	@export TEXINPUTS="$(AQUI)/latex:$(COMMON):$(AQUI)/figuras:" SOURCE_DATE_EPOCH=$(EPOCH) FORCE_SOURCE_DATE=1; \
	for pass in 1 2 3 4; do \
	  $(LATEX) -output-directory=$(BUILD) latex/main.tex > $(BUILD)/pass$$pass.out 2>&1 || { tail -20 $(BUILD)/pass$$pass.out; exit 1; }; \
	  grep -q 'Rerun to get' $(BUILD)/main.log || break; \
	done
	cp $(BUILD)/main.pdf relatorio_resultados_prototipos.pdf

depois:
	$(PY) scripts/estado.py dados/estado_git_depois.json

manifesto:
	$(PY) scripts/manifesto.py

verificar:
	$(PY) scripts/verificar.py
