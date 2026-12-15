# Thesis source

The [public PDF](../thesis.pdf) was rebuilt from the thesis source dated 25 September 2025. It omits the submission declaration and author email. Documentation addresses replace the original VM addresses throughout the implementation examples. The source uses the same substitutions and fixes the original date.

The thesis describes the experimental software as it ran in 2025. Follow the [current guide](../experiments.md) for directory paths, SSH access and deployment.

To typeset the public source, use a full TeX distribution with pdfLaTeX, BibTeX and latexmk. From this directory run

```bash
latexmk -pdf -interaction=nonstopmode -halt-on-error paper.tex
```

The local build creates `paper.pdf`. The distributed 39-page PDF was built with pdfLaTeX and BibTeX. The LaTeX engine may produce slightly different page breaks on other systems.
