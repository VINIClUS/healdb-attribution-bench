# research/: technical reports TR-01 and TR-02, their formal models and the derived HTML (README.md).
#
#   make -C research research   toolchain, formal, generate, check, reports and site (all offline)
#   make -C research reports    the two PDFs in build/tr01 and build/tr02
#   make -C research site       site/generated/: make4ht pages of the same main.tex, the PDFs and index.html
#   make -C research alloy|tla  one tool, compared with generated/formal-results.json (writes nothing)
#   make -C research extract    re-read the workspace outputs ($HAB_WORKSPACE, read-only)
#   make -C research rederive   re-derive the F2 numbers from the dumps and snapshots ($HAB_DUMPS_DIR, $HAB_DATA_DIR)
#
# `research` does not run extract or rederive: their outputs are committed in generated/ and need data outside the
# repository. Every step stops at the first failure.

REPO := $(abspath $(CURDIR)/..)
PYTHON ?= $(REPO)/.venv/bin/python
HAB := $(PYTHON) -m habench.research

# Fixed build date (2026-10-01T00:00:00Z): two builds of the same sources give the same PDF bytes.
export SOURCE_DATE_EPOCH := 1790812800
export FORCE_SOURCE_DATE := 1
LATEX := pdflatex -no-shell-escape -interaction=nonstopmode -halt-on-error
RERUN := Rerun to get|Rerun LaTeX
REPORTS := tr01 tr02
DIR_tr01 := tr01_reconstrucao_v1
DIR_tr02 := tr02_proveniencia_nlp_v1
texinputs = .:$(CURDIR)/reports/common:$(CURDIR)/generated/tex:$(CURDIR)/reports/$(DIR_$(1)):

.PHONY: research toolchain formal alloy tla extract rederive generate check reports site clean \
	$(REPORTS:%=pdf-%) $(REPORTS:%=html-%)

research: toolchain formal generate check reports site

toolchain:
	$(HAB) toolchain

formal: toolchain
	$(HAB) formal

alloy: toolchain
	$(HAB) formal --only alloy

tla: toolchain
	$(HAB) formal --only tlc

extract:
	$(HAB) extract

rederive:
	$(HAB) rederive

generate:
	$(HAB) generate

check:
	$(HAB) check

reports: $(REPORTS:%=pdf-%)

# pdflatex, bibtex, then pdflatex until the log no longer asks for a rerun (at most 6 passes in all).
$(REPORTS:%=pdf-%): pdf-%:
	@mkdir -p build/$*
	@echo "pdflatex + bibtex: $(DIR_$*) -> build/$*/main.pdf"
	@cd reports/$(DIR_$*) && export TEXINPUTS="$(call texinputs,$*)" && for pass in 1 bib 2 3 4 5 6; do \
	  if [ $$pass = bib ]; then \
	    (cd $(CURDIR)/build/$* && BIBINPUTS="$(CURDIR)/reports/common:" bibtex main > bibtex.out) \
	      || { cat $(CURDIR)/build/$*/bibtex.out; exit 1; }; \
	    continue; \
	  fi; \
	  $(LATEX) -output-directory=$(CURDIR)/build/$* main.tex > $(CURDIR)/build/$*/pdflatex-$$pass.out \
	    || { tail -40 $(CURDIR)/build/$*/pdflatex-$$pass.out; exit 1; }; \
	  [ $$pass = 1 ] || grep -q -a -E "$(RERUN)" $(CURDIR)/build/$*/main.log || break; \
	done
	@! grep -a -E "undefined|multiply-defined|$(RERUN)" build/$*/main.log
	@! grep -a -E "^Warning--" build/$*/bibtex.out

site: $(REPORTS:%=html-%)
	$(HAB) site

$(REPORTS:%=html-%): html-%: pdf-%
	@rm -rf build/$*-html site/generated/$*
	@mkdir -p build/$*-html site/generated/$*
	@cp build/$*/main.bbl build/$*-html/
	@echo "make4ht: $(DIR_$*) -> site/generated/$*/main.html"
	@cd reports/$(DIR_$*) && TEXINPUTS="$(call texinputs,$*)" make4ht -a warning -B $(CURDIR)/build/$*-html \
	  -f html5 main.tex > $(CURDIR)/build/$*-html/make4ht.out 2>&1 || { tail -40 $(CURDIR)/build/$*-html/make4ht.out; exit 1; }
	@! grep -a -E "undefined" build/$*-html/main.log
	@cp build/$*-html/main.html build/$*-html/main.css site/generated/$*/
	@cp build/$*/main.pdf site/generated/$*.pdf

clean:
	rm -rf build site/generated
