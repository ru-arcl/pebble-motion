#!/bin/sh
# Rebuild the two updated manuscripts in this folder (needs pdflatex).
# The bibliographies are the original .bbl files from arXiv; do not run bibtex.
set -e
cd "$(dirname "$0")"
for d in yu-2013-pebble-motion-on-graphs yu-rus-2014-pebble-motion-with-rotations; do
  (cd "$d"
   pdflatex -interaction=nonstopmode -halt-on-error paper.tex > /dev/null
   pdflatex -interaction=nonstopmode -halt-on-error paper.tex > /dev/null
   cp paper.pdf "../$d.pdf"
   rm -f paper.aux paper.log paper.out paper.blg paper.pdf)
  echo "built $d.pdf"
done
