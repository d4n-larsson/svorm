#!/bin/sh
# Builds the documentation site into build/site, and build/site/llms-full.txt from its pages in the
# order of the navigation. MKDOCS is the mkdocs to run (default: the one on PATH).
set -e
cd "$(dirname "$0")/.."
NO_MKDOCS_2_WARNING=1 "${MKDOCS:-mkdocs}" build -q -f site/mkdocs.yml
for f in $(grep -oE '[a-z/-]+\.md$' site/mkdocs.yml); do cat "site/docs/$f"; echo; done > build/site/llms-full.txt
