# LaTeX reports

The included report is a two-page update on the Citi Bike project as of 25 November 2026.

Page one documents historical trip processing, from the modern CSV schema and batch pipeline to the Gold table and Power BI model. Page two documents the live GBFS feeds and dashboard, then lists the open visualization and machine learning questions.

## Edit and rebuild

Install GNU Make and Tectonic. On macOS with Homebrew, run `brew install tectonic`. The build was verified with Tectonic 0.16.9. The first build needs network access if the TeX bundle resources are uncached.

1. Edit `input/metadata.tex` for the team, course, and reporting date.
2. Edit `input/advancement.tex` for the first page and `input/next-steps.tex` for the second. Add sources to `input/references.bib` and cite them with `\citep{key}`. Page layout lives in `input/report.tex`.
3. From the repository root, run the following command after each edit.

   ```sh
   make -C latex-reports
   ```

Open `output/report.pdf` inside this folder. Tectonic resolves citations and references during the build. A failed build leaves the last successful PDF available. The PDF and temporary build files are ignored by Git. To build with an already populated cache and no network access, run `make -C latex-reports TECTONIC_FLAGS=--only-cached`.

To add a figure, place it under `input/`, for example as `input/figures/architecture.pdf`, and use `\includegraphics[width=\linewidth]{figures/architecture.pdf}` inside a `figure` with a `\caption`. For the two-page update, keep each content file within one page and check the PDF page count after expanding the text or adding figures.
