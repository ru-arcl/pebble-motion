# Updated papers

Corrected versions of the two papers this repository implements. They are built from our
own arXiv LaTeX sources. Every corrected statement is marked **[U*k*]** in the text and
listed, with the original wording, the reason and a counterexample, in **Appendix A** of
each paper. **Appendix B** has notes for implementers. The main results are unchanged.

| paper | based on | corrections (Appendix A) |
|---|---|---|
| [yu-2013-pebble-motion-on-graphs.pdf](yu-2013-pebble-motion-on-graphs.pdf) | J. Yu, *A Linear Time Algorithm for the Feasibility of Pebble Motion on Graphs*, arXiv:1301.2342v2 (2013) | U1 order of queue operations in the proof of Theorem 3 · U2 cycle criterion · U3 Lemma 6 needs "not bipartite" · U4 a precise proof of the one-hole case (Theorem 10) · typos |
| [yu-rus-2014-pebble-motion-with-rotations.pdf](yu-rus-2014-pebble-motion-with-rotations.pdf) | J. Yu and D. Rus, *Pebble Motion on Graphs with Rotations: Efficient Feasibility Tests and Planning Algorithms*, arXiv:1205.5263v4 (2014), the full version of the WAFR 2014 paper (STAR 107, 2015) | U1 cycle criterion (Lemma 10; Lemma 4 in STAR) · U2 "or" → "and" in conditions 6–7 of Lemma 19 (Lemma 9 in STAR) · U3 a clarification on how `Mark` is used · typos |

Every item was checked against the exact oracle in `src/pebble_motion/oracle.py`. The
reproductions are in [`../docs/notes/`](../docs/notes/README.md).

To rebuild the PDFs (needs `pdflatex`):

```bash
./build.sh
```

The bibliographies are the original `.bbl` files from arXiv; the figures are the original
EPS figures converted to PDF.

**Copyright.** The text and figures are © the authors. They are not covered by the
BSD-3-Clause license of this repository, which applies to the code. The published version
of the second paper (© Springer) is not included.
