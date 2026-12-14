# AGENTS.md

## Overview
Jekyll-based personal notes repository containing Markdown files organized by topic.

## README Management
`README.md` is **automatically generated** and should not be edited manually.
- **Script**: `gen_readme.py`
- **Local Update**: Run `python gen_readme.py` from the repository root.
- **Automation**: GitHub Action (`.github/workflows/gen-readme.yml`) updates it on push to `main`.

## Project Structure & Content
- **Site Generator**: Jekyll (see `_config.yml`).
- **Note Format**: Primarily Markdown (`.md`).
- **Organization**: Topical directories (e.g., `ai-machine-learning/`, `mathematics/`, `networking/`).

## Important Notes
- **README content**: The generator only traverses and links `.md` files. Other formats like `.org` or `.pdf` are not included in the `README.md`.
- **Directory Sync**: If you rename a directory, you must run `python gen_readme.py` to ensure `README.md` links are updated.
- **Format Migration**: There is a plan to migrate all content from Markdown (`.md`) to Org-mode (`.org`) format in the future.

