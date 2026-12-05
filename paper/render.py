"""Render one content description to (a) LaTeX for the official IEEEtran class and (b) an IEEE-style two-column HTML (printed to PDF).

Blocks: ("h1", text) ("h2", text) ("p", text) ("ul", [items]) ("table", caption, header, rows) ("fig", path, caption)
Inline markup: **bold**  *italic*  `code`  [@key] or [@key1,key2] citations (numbered by first appearance, IEEE style).
"""
from __future__ import annotations

import html
import re

TOKEN = re.compile(r"(\*\*.+?\*\*|\*[^*\s][^*]*?\*|`.+?`|\[@[^\]]+\])")
TEX_MAP = {"±": r"$\pm$", "≥": r"$\geq$", "≤": r"$\leq$", "×": r"$\times$", "→": r"$\rightarrow$", "–": "--", "—": "---", "≈": r"$\approx$",
           "“": "``", "”": "''", "’": "'", "‘": "`", "é": r"\'e", "…": r"\ldots{}", "κ": r"$\kappa$", "χ": r"$\chi$", "·": r"$\cdot$"}


def cite_keys(inner: str) -> list[str]:
    """"@a; @b" / "a,b" -> ['a', 'b']"""
    return [k.strip().lstrip("@") for k in re.split(r"[;,]", inner) if k.strip()]


def tex_escape(s: str) -> str:
    out = []
    for ch in s:
        if ch in TEX_MAP:
            out.append(TEX_MAP[ch])
        elif ch in "&%#_$":
            out.append("\\" + ch)
        elif ch == "{" or ch == "}":
            out.append("\\" + ch)
        elif ch == "~":
            out.append(r"\textasciitilde{}")
        elif ch == "^":
            out.append(r"\textasciicircum{}")
        elif ch == "\\":
            out.append(r"\textbackslash{}")
        else:
            out.append(ch)
    return "".join(out)


def inline_tex(text: str) -> str:
    parts = []
    for tok in TOKEN.split(text):
        if not tok:
            continue
        if tok.startswith("**") and tok.endswith("**"):
            parts.append(r"\textbf{" + tex_escape(tok[2:-2]) + "}")
        elif tok.startswith("[@"):
            parts.append(r"\cite{" + ",".join(cite_keys(tok[2:-1])) + "}")
        elif tok.startswith("`"):
            parts.append(r"\texttt{" + tex_escape(tok[1:-1]) + "}")
        elif tok.startswith("*") and tok.endswith("*") and len(tok) > 2:
            parts.append(r"\emph{" + tex_escape(tok[1:-1]) + "}")
        else:
            parts.append(tex_escape(tok))
    return "".join(parts)


class Cites:
    def __init__(self):
        self.order: list[str] = []

    def num(self, key: str) -> int:
        if key not in self.order:
            self.order.append(key)
        return self.order.index(key) + 1


def inline_html(text: str, cites: Cites) -> str:
    parts = []
    for tok in TOKEN.split(text):
        if not tok:
            continue
        if tok.startswith("**") and tok.endswith("**"):
            parts.append("<b>" + html.escape(tok[2:-2]) + "</b>")
        elif tok.startswith("[@"):
            parts.append("[" + ", ".join(str(cites.num(k)) for k in cite_keys(tok[2:-1])) + "]")
        elif tok.startswith("`"):
            parts.append("<code>" + html.escape(tok[1:-1]) + "</code>")
        elif tok.startswith("*") and tok.endswith("*") and len(tok) > 2:
            parts.append("<i>" + html.escape(tok[1:-1]) + "</i>")
        else:
            parts.append(html.escape(tok))
    return "".join(parts)


def roman(n: int) -> str:
    return ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X"][n - 1]


def render_tex(meta: dict, blocks: list, refs: dict) -> tuple[str, str]:
    t = [r"\documentclass[conference]{IEEEtran}", r"\usepackage{graphicx}", r"\usepackage{booktabs}", r"\usepackage{array}",
         r"\usepackage[T1]{fontenc}", r"\usepackage[utf8]{inputenc}", r"\usepackage{cite}", r"\usepackage{url}", r"\begin{document}",
         r"\title{" + inline_tex(meta["title"]) + "}",
         r"\author{\IEEEauthorblockN{" + r" \and ".join(inline_tex(a) for a in meta["authors"]) + r"}" +
         r"\IEEEauthorblockA{" + inline_tex(meta["affiliation"]) + "}}", r"\maketitle",
         r"\begin{abstract}", inline_tex(meta["abstract"]), r"\end{abstract}",
         r"\begin{IEEEkeywords}", inline_tex(meta["keywords"]), r"\end{IEEEkeywords}"]
    used: list[str] = []
    for b in blocks:
        k = b[0]
        if k == "h1":
            t.append(r"\section{" + inline_tex(b[1]) + "}")
        elif k == "h2":
            t.append(r"\subsection{" + inline_tex(b[1]) + "}")
        elif k == "p":
            t.append(inline_tex(b[1]) + "\n")
        elif k == "ul":
            t += [r"\begin{itemize}"] + [r"\item " + inline_tex(i) for i in b[1]] + [r"\end{itemize}"]
        elif k == "table":
            cap, head, rows = b[1], b[2], b[3]
            cols = "l" + "r" * (len(head) - 1)
            t += [r"\begin{table}[!t]", r"\caption{" + inline_tex(cap) + "}", r"\centering\scriptsize", r"\resizebox{\columnwidth}{!}{%",
                  r"\begin{tabular}{" + cols + "}", r"\toprule", " & ".join(r"\textbf{" + tex_escape(str(h)) + "}" for h in head) + r" \\", r"\midrule"]
            t += [" & ".join(tex_escape(str(c)) for c in r) + r" \\" for r in rows]
            t += [r"\bottomrule", r"\end{tabular}}", r"\end{table}"]
        elif k == "fig":
            t += [r"\begin{figure}[!t]", r"\centering", r"\includegraphics[width=\columnwidth]{" + b[1] + "}", r"\caption{" + inline_tex(b[2]) + "}", r"\end{figure}"]
        for m in re.finditer(r"\[@([^\]]+)\]", str(b)):
            used += cite_keys(m.group(1))
    t += [r"\bibliographystyle{IEEEtran}", r"\bibliography{references}", r"\end{document}"]
    bib = "\n\n".join(refs[k]["bibtex"] for k in dict.fromkeys(used) if k in refs)
    return "\n".join(t), bib


CSS = """@page { size: Letter; margin: 0.75in 0.62in 0.9in 0.62in; }
body{font-family:'Times New Roman',Times,serif;font-size:9.4pt;line-height:1.17;color:#000;text-align:justify;hyphens:auto}
.title{text-align:center;font-size:20pt;line-height:1.1;margin:0 0 6pt}
.authors{text-align:center;font-size:10.5pt;margin:2pt 0}.aff{text-align:center;font-style:italic;font-size:9pt;margin-bottom:8pt}
.abs{margin:6pt 0 4pt;font-weight:bold;font-size:9pt}.abs b.t{font-style:italic}
.cols{column-count:2;column-gap:0.24in}
h1{font-size:9.4pt;text-transform:uppercase;text-align:center;font-weight:normal;margin:9pt 0 3pt;letter-spacing:.3px;break-after:avoid}
h2{font-size:9.4pt;font-style:italic;font-weight:normal;margin:6pt 0 2pt;break-after:avoid}
p{margin:0 0 3pt;text-indent:0.14in}ul{margin:2pt 0 3pt 0;padding-left:0.2in}li{margin:0}
table{border-collapse:collapse;width:100%;font-size:7.4pt;margin:2pt 0 5pt;break-inside:avoid}
th,td{border-top:0.5pt solid #000;padding:1.2pt 2pt;text-align:right}th:first-child,td:first-child{text-align:left}
th{border-bottom:0.5pt solid #000;font-weight:bold}table{border-bottom:0.5pt solid #000}
.cap{font-size:7.8pt;text-align:center;margin:3pt 0 1pt;text-indent:0;break-after:avoid}
.fig{break-inside:avoid;text-align:center;margin:3pt 0}.fig img{width:100%}.fig .cap{margin-top:1pt}
code{font-family:Consolas,monospace;font-size:8pt}
.refs{font-size:8pt;text-align:left}.refs p{text-indent:-0.22in;margin-left:0.22in;margin-bottom:1.5pt}
.banner{border:1px solid #b00;color:#900;padding:3pt 6pt;font-size:8.5pt;margin:4pt 0;text-align:left;text-indent:0}"""


def render_html(meta: dict, blocks: list, refs: dict) -> tuple[str, list[str]]:
    cites = Cites()
    h1n = 0
    h2n = 0
    tabn = 0
    fign = 0
    body: list[str] = []
    for b in blocks:
        k = b[0]
        if k == "h1":
            h1n += 1
            h2n = 0
            body.append(f"<h1>{roman(h1n)}. {html.escape(b[1])}</h1>")
        elif k == "h2":
            h2n += 1
            body.append(f"<h2>{chr(64 + h2n)}. {html.escape(b[1])}</h2>")
        elif k == "p":
            body.append("<p>" + inline_html(b[1], cites) + "</p>")
        elif k == "banner":
            body.append('<p class="banner">' + inline_html(b[1], cites) + "</p>")
        elif k == "ul":
            body.append("<ul>" + "".join("<li>" + inline_html(i, cites) + "</li>" for i in b[1]) + "</ul>")
        elif k == "table":
            tabn += 1
            head = "".join(f"<th>{html.escape(str(h))}</th>" for h in b[2])
            rows = "".join("<tr>" + "".join(f"<td>{html.escape(str(c))}</td>" for c in r) + "</tr>" for r in b[3])
            body.append(f'<div class="cap">TABLE {roman(tabn)}<br>{inline_html(b[1], cites)}</div><table><tr>{head}</tr>{rows}</table>')
        elif k == "fig":
            fign += 1
            body.append(f'<div class="fig"><img src="{b[1]}"><div class="cap">Fig. {fign}. {inline_html(b[2], cites)}</div></div>')
    bibl = "".join(f"<p>[{i + 1}] {html.escape(refs[key]['authors'])}, “{html.escape(refs[key]['title'])},” {html.escape(refs[key]['venue'])}.</p>"
                   for i, key in enumerate(cites.order))
    doc = (f"<!doctype html><html><head><meta charset='utf-8'><title>{html.escape(meta['title'])}</title><style>{CSS}</style></head><body>"
           f"<div class='title'>{html.escape(meta['title'])}</div><div class='authors'>{' &nbsp;&nbsp; '.join(html.escape(a) for a in meta['authors'])}</div>"
           f"<div class='aff'>{html.escape(meta['affiliation'])}</div>"
           f"<div class='abs'><b class='t'>Abstract</b>—{inline_html(meta['abstract'], cites)}<br><i>Index Terms</i>—{html.escape(meta['keywords'])}</div>"
           f"<div class='cols'>{''.join(body)}<h1>References</h1><div class='refs'>{bibl}</div></div></body></html>")
    return doc, cites.order
