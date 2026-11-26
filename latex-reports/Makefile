.PHONY: pdf

TECTONIC ?= tectonic
TECTONIC_FLAGS ?=

pdf:
	@mkdir -p output
	@set -eu; \
	build_dir=$$(mktemp -d "$$PWD/output/.build.XXXXXX"); \
	trap 'rm -rf "$$build_dir"' EXIT; \
	trap 'exit 1' HUP INT TERM; \
	(cd input && "$(TECTONIC)" --untrusted $(TECTONIC_FLAGS) --outdir "$$build_dir" report.tex); \
	test -s "$$build_dir/report.pdf"; \
	mv -f "$$build_dir/report.pdf" output/report.pdf; \
	printf 'Built output/report.pdf\n'
