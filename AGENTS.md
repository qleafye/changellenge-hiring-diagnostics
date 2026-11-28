# Repository Guidelines

## Project structure

This repository contains a static Changellenge B2B HR dashboard prototype and a synthetic dataset generator.

- Open `dashboard-sample.html` for the dashboard preview. Update `dashboard-sample.png` when a change affects the reference image.
- Use `changellenge-tokens.css` for theme tokens and reusable component styles. See `design-code.md` for the palette, typography, and dashboard components.
- Brand assets live in `logo-changellenge.svg` and `logo-changellenge-dark.svg`.
- `generate.py` writes synthetic HR data to `data/` as CSV files and generates a README describing the dataset.

## Local development

Open `dashboard-sample.html` directly in a browser. The sample uses relative paths for local assets and needs no build step.

Run `python -X utf8 generate.py` from the repository root to regenerate the dataset with Python 3 and its standard library. The script uses seed 42 and overwrites its CSV outputs and `data/README.md`. Make dataset changes in the generator so the next run reproduces them.

## Coding style

Use four spaces and `snake_case` in Python. Follow the existing type annotations and keep constants such as `SEED` uppercase. Use two spaces in HTML and CSS. Reuse `cl-` component classes and `--cl-` custom properties. Consult `design-code.md` before adding a color or changing typography. Save files as UTF-8 to preserve Russian labels.

## Verification

Run the generator after changing data logic. Expect `validation ok` and exit code 0. If a change affects a CSV schema, check the headers and update the corresponding dataset documentation in the generator. For visual changes, preview the dashboard above and below its 1100px and 700px breakpoints. Check the logo, cards, and table at each size.

## Commits and pull requests

Use short, imperative commit subjects. In a pull request, name the affected dashboard section or dataset behavior, list the checks you ran, and link a related issue when one exists. Include a screenshot for visible dashboard changes.
