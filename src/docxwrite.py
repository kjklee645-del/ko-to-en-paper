#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""docxwrite - write simple Word files (paragraphs, tables) with the standard library only."""
from __future__ import annotations

import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

FONT = '<w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:eastAsia="Malgun Gothic"/>'


def run(text: str, bold: bool = False, italic: bool = False, color: str | None = None,
        size: int | None = None, highlight: str | None = None) -> str:
    rpr = FONT + ("<w:b/>" if bold else "") + ("<w:i/>" if italic else "")
    rpr += f'<w:color w:val="{color}"/>' if color else ""
    rpr += f'<w:sz w:val="{size}"/>' if size else ""
    rpr += f'<w:highlight w:val="{highlight}"/>' if highlight else ""
    pieces = [f'<w:t xml:space="preserve">{escape(x)}</w:t>' for x in text.split("\n")]
    return f"<w:r><w:rPr>{rpr}</w:rPr>{'<w:br/>'.join(pieces)}</w:r>"


def para(runs: str, indent: int = 0, after: int = 120, shade: str | None = None,
         keep_next: bool = False, border: bool = False) -> str:
    ppr = '<w:keepNext/>' if keep_next else ""
    if border:
        ppr += '<w:pBdr><w:left w:val="single" w:sz="12" w:space="8" w:color="A6A6A6"/></w:pBdr>'
    ppr += f'<w:shd w:val="clear" w:color="auto" w:fill="{shade}"/>' if shade else ""
    ppr += f'<w:spacing w:after="{after}"/>'
    ppr += f'<w:ind w:left="{indent}"/>' if indent else ""
    return f"<w:p><w:pPr>{ppr}</w:pPr>{runs}</w:p>"


def cell(text: str, width: int, bold: bool = False, shade: str | None = None, size: int = 18) -> str:
    paras = "".join(para(run(line, bold=bold, size=size), after=0) for line in (text or " ").split("\n"))
    shd = f'<w:shd w:val="clear" w:color="auto" w:fill="{shade}"/>' if shade else ""
    return f'<w:tc><w:tcPr><w:tcW w:w="{width}" w:type="dxa"/>{shd}</w:tcPr>{paras}</w:tc>'


def table(widths: tuple, header: tuple, rows: list, shades: list | None = None) -> str:
    """rows: lists of cell texts; shades: one fill colour (or None) per row."""
    line = '<w:{0} w:val="single" w:sz="4" w:color="999999"/>'
    borders = "".join(line.format(s) for s in ("top", "left", "bottom", "right", "insideH", "insideV"))
    head = "".join(cell(h, w, True, "D9D9D9") for h, w in zip(header, widths))
    body = []
    for k, r in enumerate(rows):
        shade = shades[k] if shades else None
        body.append("<w:tr>" + "".join(cell(str(c), w, shade=shade) for c, w in zip(r, widths)) + "</w:tr>")
    grid = "".join(f'<w:gridCol w:w="{w}"/>' for w in widths)
    return (f'<w:tbl><w:tblPr><w:tblW w:w="0" w:type="auto"/><w:tblLayout w:type="fixed"/>'
            f'<w:tblBorders>{borders}</w:tblBorders></w:tblPr><w:tblGrid>{grid}</w:tblGrid>'
            f'<w:tr><w:trPr><w:tblHeader/></w:trPr>{head}</w:tr>{"".join(body)}</w:tbl>')


def save_docx(path: Path, body: str, landscape: bool = False) -> None:
    size = '<w:pgSz w:w="16838" w:h="11906" w:orient="landscape"/>' if landscape else '<w:pgSz w:w="11906" w:h="16838"/>'
    doc = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
           '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
           f'{body}<w:sectPr>{size}<w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134" '
           'w:header="567" w:footer="567" w:gutter="0"/></w:sectPr></w:body></w:document>')
    ct = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="xml" ContentType="application/xml"/>'
          '<Override PartName="/word/document.xml" '
          'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
            'officeDocument" Target="word/document.xml"/></Relationships>')
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ct)
        z.writestr("_rels/.rels", rels)
        z.writestr("word/document.xml", doc)
