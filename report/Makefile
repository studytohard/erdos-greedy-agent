LATEX = latexmk -xelatex -interaction=nonstopmode

all: report_llm.pdf

report_llm.pdf: report_llm.tex
	$(LATEX) report_llm.tex

clean:
	latexmk -c report_llm.tex

distclean: clean
	-rm -f report_llm.pdf
