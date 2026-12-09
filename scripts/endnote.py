#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
endnote.py — EndNote 格式解析与序列化（medlit-search v1.10）

用途：
  - parse  : 平台导出的 EndNote XML / 标签式文本 → 本 skill 统一 Paper JSON
             （知网/万方/维普「导出到 EndNote」产物，通常含摘要）
  - write  : 统一 Paper JSON → EndNote XML（与 export.py --format enxml 同构）

用法：
  python endnote.py parse --input 知网_export.enw --out 03-检索结果/知网/知网.json
  python endnote.py parse --input export.xml --out papers.json
  python endnote.py write  --input pool.json --out out.xml

编码：读入兼容 BOM/GBK；写出 UTF-8 无 BOM + LF。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import xml.etree.ElementTree as ET
from typing import Any
from xml.sax.saxutils import escape as xml_escape

# 版本标识（与 SKILL.md 保持一致）
__version__: str = "1.10"

Paper = dict[str, Any]

# 文本读取编码尝试顺序
_ENCODINGS: tuple[str, ...] = ("utf-8-sig", "utf-8", "gbk", "gb18030")


def _read_text(path: str) -> str:
    """按编码优先级容错读取文本。"""
    enc: str
    for enc in _ENCODINGS:
        try:
            with open(path, "r", encoding=enc) as fh:
                return fh.read()
        except UnicodeDecodeError:
            continue
    with open(path, "r", encoding="gb18030", errors="replace") as fh2:
        return fh2.read()


def _style_text(el: ET.Element | None) -> str:
    """提取节点文本：优先拼接全部 <style> 内文本，否则取 itertext。"""
    if el is None:
        return ""
    styles = el.findall(".//style")
    if styles:
        return "".join((s.text or "") for s in styles).strip()
    return "".join(el.itertext()).strip()


def _find_text(root: ET.Element, path: str) -> str:
    """按 XPath 取首个匹配节点的 style/文本。"""
    return _style_text(root.find(path))


def _findall_text(root: ET.Element, path: str) -> list[str]:
    """按 XPath 取全部匹配节点文本。"""
    return [t for t in (_style_text(e) for e in root.findall(path)) if t]


# ---------------------------------------------------------------------------
# 解析：EndNote XML
# ---------------------------------------------------------------------------

def parse_endnote_xml(text: str) -> list[Paper]:
    """解析 EndNote XML（本仓库 write 产物 + 常见平台变体）为 Paper 列表。

    兼容：
    - <xml><records><record>…（export.py enxml / 知网等）
    - 根节点直接为 <records> 或 <bibliography> 等
    - 字段内 <style face=…>text</style> 包装
    """
    text = text.lstrip("﻿").strip()
    if not text:
        return []
    # 去掉可能的 DOCTYPE
    text = re.sub(r"<!DOCTYPE[^>]*>", "", text, count=1, flags=re.I)
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        # 容错：截到首个 record 或尝试补全
        m = re.search(r"(?s)(<records>.*</records>)", text)
        if not m:
            raise
        root = ET.fromstring("<xml>" + m.group(1) + "</xml>")

    records = root.findall(".//record")
    if not records:
        records = root.findall(".//bibliography/article")

    papers: list[Paper] = []
    for rec in records:
        p: Paper = {}

        title = _find_text(rec, "titles/title") or _find_text(rec, "title")
        if title:
            p["title"] = title

        authors = _findall_text(rec, "contributors/authors/author")
        if not authors:
            authors = _findall_text(rec, "authors/author")
        if authors:
            p["authors"] = authors

        journal = (
            _find_text(rec, "periodical/full-title")
            or _find_text(rec, "periodical/short-title")
            or _find_text(rec, "journal")
            or _find_text(rec, "publication")
        )
        if journal:
            p["journal"] = journal

        abstract = _find_text(rec, "abstract") or _find_text(rec, "abstract/text")
        if abstract:
            p["abstract"] = abstract

        kws = _findall_text(rec, "keywords/keyword") + _findall_text(rec, "keyword")
        if kws:
            p["keywords"] = kws

        year = _find_text(rec, "dates/year") or _find_text(rec, "year")
        date = _find_text(rec, "dates/pub-dates/date") or _find_text(rec, "date")
        if date:
            p["date"] = date
        elif year:
            p["date"] = year
        elif year and date:
            p["date"] = date

        volume = _find_text(rec, "volume")
        if volume:
            p["volume"] = volume
        issue = _find_text(rec, "number") or _find_text(rec, "issue")
        if issue:
            p["issue"] = issue
        pages = _find_text(rec, "pages") or _find_text(rec, "pages/start") 
        if pages:
            p["pages"] = pages

        doi = (
            _find_text(rec, "electronic-resource-num")
            or _find_text(rec, "doi")
            or _find_text(rec, "electronic-resource-num/doi")
        )
        if doi and ("10." in doi or "/" in doi):
            p["doi"] = doi

        url = _find_text(rec, "urls/related-urls/url") or _find_text(rec, "url")
        if url:
            p["url"] = url

        pmid = _find_text(rec, "accession-num") or _find_text(rec, "pmid")
        if pmid and pmid.isdigit():
            p["pmid"] = pmid

        # 标签式常见字段兜底（部分平台混用）
        if not p.get("title"):
            continue
        papers.append(p)
    return papers


# ---------------------------------------------------------------------------
# 解析：EndNote 标签式文本（%0 %A %T …）
# ---------------------------------------------------------------------------

_TAG_MAP: dict[str, str] = {
    "%0": "ref_type",
    "%A": "authors",
    "%T": "title",
    "%B": "journal",
    "%J": "journal",
    "%D": "date",
    "%Y": "date",
    "%R": "doi",
    "%X": "abstract",
    "%K": "keywords",
    "%V": "volume",
    "%N": "issue",
    "%P": "pages",
    "%U": "url",
    "%M": "pmid",
    "%@": "doi",
}


def parse_endnote_tagged(text: str) -> list[Paper]:
    """解析 EndNote 标签式纯文本（%A 作者、%T 标题…）为 Paper 列表。"""
    papers: list[Paper] = []
    cur: Paper = {}
    for raw in text.splitlines():
        line = raw.rstrip("\r\n")
        if not line.strip():
            if cur.get("title"):
                papers.append(cur)
            cur = {}
            continue
        if not line.startswith("%"):
            continue
        tag = line[:2].upper() if len(line) >= 2 else ""
        # %A 可多行
        key = _TAG_MAP.get(tag)
        if key is None:
            # 两位标签：取前两位；%0 为类型
            key = _TAG_MAP.get(line[:2])
        if key is None:
            continue
        val = line[2:].strip() if len(line) > 2 else ""
        if not val:
            continue
        if key == "authors":
            cur.setdefault("authors", []).append(val)
        elif key == "keywords":
            cur.setdefault("keywords", []).append(val)
        elif key == "date" and not cur.get("date"):
            cur["date"] = val
        elif key == "ref_type":
            continue
        else:
            # title/abstract 等单值：后写覆盖前写（标签式常见重复）
            cur[key] = val
    if cur.get("title"):
        papers.append(cur)
    return papers


def parse_endnote(path: str) -> list[Paper]:
    """按内容嗅探解析 EndNote XML 或标签式文本。"""
    raw = _read_text(path)
    sample = raw.lstrip("﻿").lstrip()
    if sample.startswith("<") or sample.startswith("<?xml") or "<record" in sample[:2000]:
        return parse_endnote_xml(raw)
    if re.search(r"(?m)^%[0-9A-Za-z]\s", sample) or re.search(r"(?m)^%[AT]", sample):
        return parse_endnote_tagged(raw)
    # 兜底：当 XML 试，失败再当标签式
    try:
        return parse_endnote_xml(raw)
    except Exception:
        return parse_endnote_tagged(raw)


# ---------------------------------------------------------------------------
# 序列化：统一 JSON → EndNote XML
# ---------------------------------------------------------------------------

def _en_style(text: str) -> str:
    """包装为 EndNote XML style 节点。"""
    return f'<style face="normal" font="default" size="100%">{xml_escape(text)}</style>'


def _year_of(p: Paper) -> str:
    """从 date 中取 4 位年份。"""
    m = re.search(r"(?:19|20)\d{2}", str(p.get("date") or ""))
    return m.group(0) if m else ""


def write_endnote_xml(papers: list[Paper], out: str) -> None:
    """把统一 Paper 列表写为 EndNote XML（UTF-8 无 BOM + LF）。"""
    recs: list[str] = []
    p: Paper
    for p in papers:
        parts: list[str] = ["  <record>", '    <ref-type name="Journal Article">17</ref-type>']
        au: list[str] = p.get("authors") or []
        if au:
            parts.append("    <contributors><authors>")
            a: str
            for a in au:
                parts.append(f"      <author>{_en_style(a)}</author>")
            parts.append("    </authors></contributors>")
        if p.get("title"):
            parts.append(f"    <titles><title>{_en_style(p['title'])}</title></titles>")
        if p.get("journal"):
            parts.append(
                f"    <periodical><full-title>{_en_style(p['journal'])}</full-title></periodical>"
            )
        if p.get("abstract"):
            parts.append(f"    <abstract>{_en_style(p['abstract'])}</abstract>")
        kws: list[str] = (p.get("keywords") or []) + [
            m.lstrip("*") for m in (p.get("mesh_terms") or [])
        ]
        if kws:
            parts.append("    <keywords>")
            kw: str
            for kw in kws:
                parts.append(f"      <keyword>{_en_style(kw)}</keyword>")
            parts.append("    </keywords>")
        if _year_of(p) or p.get("date"):
            parts.append("    <dates>")
            if _year_of(p):
                parts.append(f"      <year>{_en_style(_year_of(p))}</year>")
            if p.get("date"):
                parts.append(
                    f"      <pub-dates><date>{_en_style(p['date'])}</date></pub-dates>"
                )
            parts.append("    </dates>")
        if p.get("volume"):
            parts.append(f"    <volume>{_en_style(p['volume'])}</volume>")
        if p.get("issue"):
            parts.append(f"    <number>{_en_style(p['issue'])}</number>")
        if p.get("pages"):
            parts.append(f"    <pages>{_en_style(str(p['pages']))}</pages>")
        if p.get("doi"):
            parts.append(
                f"    <electronic-resource-num>{_en_style(p['doi'])}</electronic-resource-num>"
            )
        if p.get("url"):
            parts.append(
                f"    <urls><related-urls><url>{_en_style(p['url'])}</url></related-urls></urls>"
            )
        if p.get("pmid"):
            parts.append(f"    <accession-num>{_en_style(str(p['pmid']))}</accession-num>")
        parts.append("  </record>")
        recs.append("\n".join(parts))
    doc: str = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        "<xml>\n<records>\n" + "\n".join(recs) + "\n</records>\n</xml>\n"
    )
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write(doc)


def _load_papers(path: str) -> list[Paper]:
    """加载统一 JSON（papers 数组或包裹对象）。"""
    with open(path, "r", encoding="utf-8") as f:
        data: Any = json.load(f)
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in ("papers", "included", "results"):
            if isinstance(data.get(key), list):
                return data[key]
    raise ValueError("输入 JSON 中找不到论文数组")


def _dump(obj: dict[str, Any], out: str) -> None:
    """写出 JSON（UTF-8 无 BOM + LF）。"""
    text: str = json.dumps(obj, ensure_ascii=False, indent=2)
    if out == "-" or not out:
        sys.stdout.write(text + "\n")
    else:
        with open(out, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        print(f"[out] 已写入 {out}", file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    """CLI：parse / write 子命令。"""
    ap: argparse.ArgumentParser = argparse.ArgumentParser(
        description="EndNote 格式解析与序列化（XML / 标签式）"
    )
    sub = ap.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("parse", help="EndNote → 统一 JSON")
    sp.add_argument("--input", required=True, help="EndNote 文件（.enw/.xml/.txt）")
    sp.add_argument("--out", required=True, help="输出 JSON 路径")

    sw = sub.add_parser("write", help="统一 JSON → EndNote XML")
    sw.add_argument("--input", required=True, help="统一 JSON（papers 数组）")
    sw.add_argument("--out", required=True, help="输出 EndNote XML 路径")

    args: argparse.Namespace = ap.parse_args(argv)

    if args.cmd == "parse":
        papers = parse_endnote(args.input)
        result: dict[str, Any] = {
            "source": "endnote",
            "source_file": os.path.basename(args.input),
            "import_date": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "count": len(papers),
            "fetched": len(papers),
            "papers": papers,
        }
        _dump(result, args.out)
        print(f"[endnote] parse {len(papers)} 篇 -> {args.out}", file=sys.stderr)
        return 0

    papers = _load_papers(args.input)
    write_endnote_xml(papers, args.out)
    print(f"[endnote] write {len(papers)} 篇 -> {args.out}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
