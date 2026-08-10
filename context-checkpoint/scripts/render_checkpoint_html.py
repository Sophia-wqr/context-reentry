#!/usr/bin/env python3
"""Render a Context checkpoint as a self-contained HTML page, Markdown, and JSON."""

from __future__ import annotations

import argparse
import html
import json
import math
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import urlparse


HEX_COLOR = re.compile(r"^#[0-9A-Fa-f]{6}$")
VALID_TYPES = {"data-overview", "comparison-matrix", "structure-map", "decision-checkpoint"}
TYPE_LABELS = {
    "data-overview": "数据总览",
    "comparison-matrix": "比较与收束",
    "structure-map": "结构地图",
    "decision-checkpoint": "阶段决策",
}


def load_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ValueError(f"Input file does not exist: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}") from exc
    if not isinstance(value, dict):
        raise ValueError("Checkpoint input must be a JSON object.")
    return value


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="minutes")


def require_text(spec: dict[str, Any], field: str) -> str:
    value = spec.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"`{field}` must be a non-empty string.")
    return value.strip()


def text_list(value: Any, field: str, limit: int) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValueError(f"`{field}` must be an array of strings.")
    result: list[str] = []
    for item in value:
        if not isinstance(item, str) or not item.strip():
            raise ValueError(f"Every item in `{field}` must be a non-empty string.")
        result.append(item.strip())
    if len(result) > limit:
        raise ValueError(f"`{field}` supports at most {limit} items.")
    return result


def validate_metrics(spec: dict[str, Any]) -> None:
    metrics = spec.get("metrics", [])
    if not isinstance(metrics, list) or len(metrics) > 4:
        raise ValueError("`metrics` must be an array with at most four items.")
    for index, metric in enumerate(metrics):
        if not isinstance(metric, dict):
            raise ValueError(f"Metric {index + 1} must be an object.")
        for field in ("label", "value"):
            value = metric.get(field)
            if isinstance(value, bool) or not isinstance(value, (str, int, float)) or not str(value).strip():
                raise ValueError(f"Metric {index + 1} requires `{field}`.")
        if "note" in metric and (not isinstance(metric["note"], str) or not metric["note"].strip()):
            raise ValueError(f"Metric {index + 1} has an invalid `note`.")


def validate_cell(cell: Any, location: str) -> None:
    if isinstance(cell, bool) or not isinstance(cell, (str, int, float, dict)):
        raise ValueError(f"{location} must be text, a number, or a link object.")
    if isinstance(cell, dict):
        if not isinstance(cell.get("text"), str) or not cell["text"].strip():
            raise ValueError(f"{location} link object requires `text`.")
        if not isinstance(cell.get("href"), str) or not cell["href"].strip():
            raise ValueError(f"{location} link object requires `href`.")


def validate_blocks(spec: dict[str, Any]) -> None:
    blocks = spec.get("blocks", [])
    if not isinstance(blocks, list) or len(blocks) > 4:
        raise ValueError("`blocks` must be an array with at most four sections.")
    base_sections = 1
    if spec["visual_type"] == "comparison-matrix":
        base_sections = 2 + bool(spec.get("source", {}).get("links"))
    if base_sections + len(blocks) > 5:
        raise ValueError("Keep the page to at most five sections; reduce `blocks`.")
    for block_index, block in enumerate(blocks):
        if not isinstance(block, dict):
            raise ValueError(f"Block {block_index + 1} must be an object.")
        kind = block.get("kind")
        if kind not in {"table", "bar-list", "note"}:
            raise ValueError(f"Block {block_index + 1} has an unsupported `kind`.")
        if not isinstance(block.get("title"), str) or not block["title"].strip():
            raise ValueError(f"Block {block_index + 1} requires `title`.")
        if "note" in block and (not isinstance(block["note"], str) or not block["note"].strip()):
            raise ValueError(f"Block {block_index + 1} has an invalid `note`.")
        if kind == "table":
            columns = block.get("columns")
            rows = block.get("rows")
            if not isinstance(columns, list) or not 2 <= len(columns) <= 6 or not all(isinstance(c, str) and c.strip() for c in columns):
                raise ValueError(f"Table block {block_index + 1} requires 2–6 column labels.")
            if not isinstance(rows, list) or not 1 <= len(rows) <= 20:
                raise ValueError(f"Table block {block_index + 1} requires 1–20 rows.")
            for row_index, row in enumerate(rows):
                if not isinstance(row, list) or len(row) != len(columns):
                    raise ValueError(f"Table block {block_index + 1}, row {row_index + 1} has the wrong width.")
                for cell_index, cell in enumerate(row):
                    validate_cell(cell, f"Table block {block_index + 1}, row {row_index + 1}, cell {cell_index + 1}")
        elif kind == "bar-list":
            items = block.get("items")
            if not isinstance(items, list) or not 2 <= len(items) <= 12:
                raise ValueError(f"Bar-list block {block_index + 1} requires 2–12 items.")
            validate_numeric_items(items, f"Bar-list block {block_index + 1}")
        else:
            if not isinstance(block.get("body"), str) or not block["body"].strip():
                raise ValueError(f"Note block {block_index + 1} requires `body`.")
            if block.get("tone", "neutral") not in {"neutral", "boundary", "action"}:
                raise ValueError(f"Note block {block_index + 1} has an invalid `tone`.")


def validate_numeric_items(items: list[Any], location: str) -> None:
    for index, item in enumerate(items):
        if not isinstance(item, dict) or not isinstance(item.get("label"), str) or not item["label"].strip():
            raise ValueError(f"{location}, item {index + 1} requires a label.")
        value = item.get("value")
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
            raise ValueError(f"{location}, item {index + 1} requires a non-negative number.")
        if "color" in item and not HEX_COLOR.fullmatch(str(item["color"])):
            raise ValueError(f"{location}, item {index + 1} has an invalid color.")


def validate_primary(spec: dict[str, Any]) -> None:
    visual_type = spec["visual_type"]
    if visual_type == "data-overview":
        panels = spec.get("panels")
        if not isinstance(panels, list) or len(panels) != 2:
            raise ValueError("`data-overview` requires exactly two panels.")
        for index, panel in enumerate(panels):
            if not isinstance(panel, dict) or panel.get("kind") not in {"horizontal_bar", "vertical_bar"}:
                raise ValueError(f"Panel {index + 1} has an unsupported kind.")
            if not isinstance(panel.get("title"), str) or not panel["title"].strip():
                raise ValueError(f"Panel {index + 1} requires a title.")
            items = panel.get("items")
            if not isinstance(items, list) or not 2 <= len(items) <= 8:
                raise ValueError(f"Panel {index + 1} requires 2–8 items.")
            validate_numeric_items(items, f"Panel {index + 1}")
    elif visual_type == "comparison-matrix":
        rows = spec.get("comparison_rows")
        if not isinstance(rows, list) or not 3 <= len(rows) <= 4:
            raise ValueError("`comparison-matrix` requires 3–4 rows.")
        for index, row in enumerate(rows):
            if not isinstance(row, dict):
                raise ValueError(f"Comparison row {index + 1} must be an object.")
            for field in ("section", "title", "method", "question", "finding", "constraint"):
                if not isinstance(row.get(field), str) or not row[field].strip():
                    raise ValueError(f"Comparison row {index + 1} requires `{field}`.")
        chain = spec.get("chain")
        if not isinstance(chain, list) or len(chain) != len(rows):
            raise ValueError("`chain` needs one item per comparison row.")
        for index, item in enumerate(chain):
            if not isinstance(item, dict) or not all(isinstance(item.get(field), str) and item[field].strip() for field in ("section", "label")):
                raise ValueError(f"Chain item {index + 1} requires `section` and `label`.")
        require_text(spec, "product_boundary")
    elif visual_type == "structure-map":
        require_text(spec, "role")
        require_text(spec, "formula")
        steps = spec.get("steps")
        if not isinstance(steps, list) or not 3 <= len(steps) <= 8:
            raise ValueError("`structure-map` requires 3–8 steps.")
        pivots = 0
        for index, step in enumerate(steps):
            if not isinstance(step, dict):
                raise ValueError(f"Step {index + 1} must be an object.")
            for field in ("label", "detail"):
                if not isinstance(step.get(field), str) or not step[field].strip():
                    raise ValueError(f"Step {index + 1} requires `{field}`.")
            pivots += bool(step.get("pivot"))
        if pivots > 1:
            raise ValueError("Mark at most one structure step as `pivot`.")
    else:
        total = 0
        for field in ("confirmed", "evidence", "open_questions", "next_actions"):
            spec[field] = text_list(spec.get(field), field, 6)
            total += len(spec[field])
        if total == 0:
            raise ValueError("`decision-checkpoint` needs at least one decision item.")


def normalize_spec(raw: dict[str, Any]) -> dict[str, Any]:
    spec = dict(raw)
    checkpoint_id = require_text(spec, "id")
    if not re.fullmatch(r"CP-\d{3,}", checkpoint_id):
        raise ValueError("`id` must match CP-001, CP-002, and so on.")
    visual_type = require_text(spec, "visual_type")
    if visual_type not in VALID_TYPES:
        raise ValueError(f"Unsupported `visual_type`: {visual_type}")
    for field in ("project", "title", "summary"):
        require_text(spec, field)
    spec.setdefault("created", now_iso())
    spec.setdefault("trigger", "explicit")
    spec.setdefault("status", "confirmed")
    spec.setdefault("evidence_boundary", "证据范围尚未单独说明；以当前对话和关联文件为准。")
    spec["tags"] = text_list(spec.get("tags"), "tags", 6)
    spec["next_actions"] = text_list(spec.get("next_actions"), "next_actions", 6)
    spec["open_questions"] = text_list(spec.get("open_questions"), "open_questions", 6)
    source = spec.get("source") or {}
    if not isinstance(source, dict):
        raise ValueError("`source` must be an object.")
    for field in ("turns", "links"):
        if field in source and not isinstance(source[field], list):
            raise ValueError(f"`source.{field}` must be an array.")
    spec["source"] = source
    validate_primary(spec)
    validate_metrics(spec)
    validate_blocks(spec)
    return spec


def slugify(value: str, limit: int = 52) -> str:
    output: list[str] = []
    dash_pending = False
    for char in value.strip():
        if char.isalnum() or char in {"_", "-"}:
            if dash_pending and output and output[-1] != "-":
                output.append("-")
            output.append(char)
            dash_pending = False
        else:
            dash_pending = True
    slug = "".join(output).strip("-_")[:limit].rstrip("-_")
    return slug or "checkpoint"


def e(value: Any) -> str:
    return html.escape(str(value), quote=True)


def fmt_number(value: int | float) -> str:
    return f"{value:,}" if isinstance(value, int) else f"{value:,.2f}".rstrip("0").rstrip(".")


def safe_href(value: str) -> str:
    parsed = urlparse(value)
    if parsed.scheme in {"http", "https"}:
        return value
    if not parsed.scheme and not value.lstrip().startswith(("javascript:", "data:")):
        return value
    return "#"


def section(number: int, title: str, note: str, body: str, controls: str = "") -> str:
    head_note = f'<p class="cc-section-note">{e(note)}</p>' if note else ""
    return f'''<section class="cc-section" aria-labelledby="cc-section-{number}">
  <div class="cc-section-index">{number:02d}</div>
  <div>
    <div class="cc-section-head"><div><h2 id="cc-section-{number}">{e(title)}</h2>{head_note}</div>{controls}</div>
    {body}
  </div>
</section>'''


def render_metrics(spec: dict[str, Any]) -> str:
    if not spec.get("metrics"):
        return ""
    cards = []
    for metric in spec["metrics"]:
        note = f'<div class="cc-metric-note">{e(metric["note"])}</div>' if metric.get("note") else ""
        cards.append(f'<div class="cc-metric"><div class="cc-metric-label">{e(metric["label"])}</div><div class="cc-metric-value">{e(metric["value"])}</div>{note}</div>')
    return '<div class="cc-metrics">' + "".join(cards) + "</div>"


def render_header(spec: dict[str, Any]) -> str:
    status = str(spec.get("status", "confirmed")).upper()
    tags = "".join(f'<span class="cc-tag">{e(tag)}</span>' for tag in spec.get("tags", []))
    tags_html = f'<div class="cc-tags">{tags}</div>' if tags else ""
    resume = (spec.get("next_actions") or spec.get("open_questions") or ["打开本页即可恢复当前阶段结论。"])[0]
    return f'''<header class="cc-hero">
  <div class="cc-kicker"><span class="cc-status">{e(status)}</span><span>{e(spec["id"])}</span><span>·</span><span>{e(TYPE_LABELS[spec["visual_type"]])}</span><span>·</span><span>{e(spec["project"])}</span></div>
  <h1>{e(spec["title"])}</h1>
  <p class="cc-summary">{e(spec["summary"])}</p>
  {tags_html}
  <div class="cc-meta-band">
    <div><div class="cc-meta-label">证据边界</div><p class="cc-meta-value">{e(spec["evidence_boundary"])}</p></div>
    <div><div class="cc-meta-label">回来后的第一步</div><p class="cc-meta-value">{e(resume)}</p></div>
  </div>
  {render_metrics(spec)}
</header>'''


def render_comparison(spec: dict[str, Any], start: int) -> tuple[list[str], int]:
    rows_html = []
    for row in spec["comparison_rows"]:
        rows_html.append(f'''<tr>
  <td class="cc-source-cell"><div class="cc-source-title"><span class="cc-section-code">{e(row["section"])}</span>{e(row["title"])}</div><div class="cc-source-method">{e(row["method"])}</div></td>
  <td class="cc-research-col">{e(row["question"])}</td>
  <td class="cc-research-col">{e(row["finding"])}</td>
  <td class="cc-product-col">{e(row["constraint"])}</td>
</tr>''')
    controls = '''<div class="cc-view-toggle" role="group" aria-label="对照视图">
  <button type="button" data-cc-view="both" aria-pressed="true">全部</button>
  <button type="button" data-cc-view="research" aria-pressed="false">只看研究</button>
  <button type="button" data-cc-view="product" aria-pressed="false">只看产品</button>
</div>'''
    table = f'''<div class="cc-table-wrap"><table aria-label="原文发现与产品推论横向比较">
  <colgroup><col style="width:19%"><col style="width:24%"><col style="width:28%"><col style="width:29%"></colgroup>
  <thead><tr><th>来源与方法</th><th class="cc-research-col">研究问题</th><th class="cc-research-col">原文发现</th><th class="cc-product-col">产品推论</th></tr></thead>
  <tbody>{''.join(rows_html)}</tbody>
</table></div>'''
    sections = [section(start, "四篇论文横向比较", "原文发现与产品推论分栏；可切换视图，但默认完整呈现。", table, controls)]
    start += 1

    row_by_section = {row["section"]: row for row in spec["comparison_rows"]}
    chain_parts = []
    for item in spec["chain"]:
        row = row_by_section.get(item["section"], {})
        chain_parts.append(f'''<div class="cc-chain-step">
  <div class="cc-chain-marker">{e(item["section"])}</div>
  <div class="cc-chain-label">{e(item["label"])}</div>
  <p class="cc-chain-detail">{e(row.get("constraint", ""))}</p>
</div>''')
    chain = '<div class="cc-chain">' + "".join(chain_parts) + f'</div><div class="cc-boundary">{e(spec["product_boundary"])}</div>'
    sections.append(section(start, "证据收束成一条产品逻辑链", "下半部分只保留四篇证据共同支持的产品边界。", chain))
    start += 1

    links = spec.get("source", {}).get("links", [])
    if links:
        source_rows = []
        rows = spec["comparison_rows"]
        for index, link in enumerate(links):
            row = rows[index] if index < len(rows) else {}
            domain = urlparse(str(link)).netloc or "来源"
            label = f'{row.get("section", index + 1)} {row.get("title", "原文")}'
            source_rows.append(f'<tr><td>{e(row.get("section", index + 1))}</td><td><a href="{e(safe_href(str(link)))}" target="_blank" rel="noreferrer">{e(label)}</a></td><td>{e(domain)}</td></tr>')
        sources = f'''<div class="cc-table-wrap"><table aria-label="原文入口">
  <colgroup><col style="width:12%"><col style="width:58%"><col style="width:30%"></colgroup>
  <thead><tr><th>节次</th><th>原文入口</th><th>来源</th></tr></thead><tbody>{''.join(source_rows)}</tbody>
</table></div>'''
        sections.append(section(start, "原文入口与证据边界", "页面可以独立恢复结论，原文链接用于复核。", sources))
        start += 1
    return sections, start


def panel_html(panel: dict[str, Any], show_title: bool = True) -> str:
    items = panel["items"]
    maximum = max((float(item["value"]) for item in items), default=1.0) or 1.0
    if show_title:
        title = f'<div class="cc-chart-title"><h3>{e(panel["title"])}</h3><span class="cc-chart-unit">{e(panel.get("unit", ""))}</span></div>'
    elif panel.get("unit"):
        title = f'<div class="cc-chart-title"><span></span><span class="cc-chart-unit">{e(panel["unit"])}</span></div>'
    else:
        title = ""
    if panel["kind"] == "horizontal_bar":
        rows = []
        for item in items:
            pct = 100 * float(item["value"]) / maximum
            color = item.get("color", "var(--cc-green)")
            rows.append(f'<div class="cc-bar-row"><div>{e(item["label"])}</div><div class="cc-bar-track"><div class="cc-bar-fill" style="--cc-value:{pct:.3f};--cc-bar-color:{e(color)}"></div></div><div class="cc-bar-value">{e(fmt_number(item["value"]))}</div></div>')
        chart = "".join(rows)
    else:
        columns = []
        for item in items:
            pct = 100 * float(item["value"]) / maximum
            color = item.get("color", "var(--cc-green)")
            columns.append(f'<div class="cc-vbar"><div class="cc-vbar-value">{e(fmt_number(item["value"]))}</div><div class="cc-vbar-track"><div class="cc-vbar-fill" style="--cc-value:{pct:.3f};--cc-bar-color:{e(color)}"></div></div><div class="cc-vbar-label">{e(item["label"])}</div></div>')
        chart = f'<div class="cc-vbars" style="--cc-count:{len(items)}">{"".join(columns)}</div>'
    note = f'<div class="cc-chart-note">{e(panel["note"])}</div>' if panel.get("note") else ""
    return f'<div>{title}{chart}{note}</div>'


def render_data(spec: dict[str, Any], start: int) -> tuple[list[str], int]:
    body = '<div class="cc-chart-grid">' + "".join(panel_html(panel) for panel in spec["panels"]) + "</div>"
    return [section(start, "数据如何构成当前结论", "只展示与阶段结论直接相关的两组数值。", body)], start + 1


def render_structure(spec: dict[str, Any], start: int) -> tuple[list[str], int]:
    info = f'''<div class="cc-info-strip">
  <div><div class="cc-meta-label">角色 / 进入方式</div><p class="cc-meta-value">{e(spec["role"])}</p></div>
  <div><div class="cc-meta-label">一句话公式</div><p class="cc-meta-value">{e(spec["formula"])}</p></div>
</div>'''
    steps = []
    for index, step in enumerate(spec["steps"], start=1):
        pivot = " is-pivot" if step.get("pivot") else ""
        steps.append(f'''<div class="cc-process-row{pivot}">
  <div class="cc-process-marker">{index:02d}</div>
  <div><div class="cc-process-phase">{e(step.get("phase", "步骤"))}</div><div class="cc-process-label">{e(step["label"])}</div></div>
  <div class="cc-process-detail">{e(step["detail"])}</div>
</div>''')
    body = info + '<div class="cc-process">' + "".join(steps) + "</div>"
    return [section(start, "结构与关键转折", "顺序只在真实过程有先后关系时使用。", body)], start + 1


def list_html(items: Iterable[str]) -> str:
    values = list(items)
    if not values:
        return '<p class="cc-section-note">尚未记录。</p>'
    return '<ul class="cc-list">' + "".join(f'<li>{e(item)}</li>' for item in values) + "</ul>"


def render_decision(spec: dict[str, Any], start: int) -> tuple[list[str], int]:
    groups = [
        ("已经确认", spec.get("confirmed", []), "confirmed"),
        ("证据与依据", spec.get("evidence", []), "evidence"),
        ("仍待解决", spec.get("open_questions", []), "open"),
        ("回来后继续", spec.get("next_actions", []), "action"),
    ]
    body = '<div class="cc-decision-grid">' + "".join(f'<div class="cc-decision-group is-{tone}"><h3>{e(title)}</h3>{list_html(items)}</div>' for title, items, tone in groups) + "</div>"
    return [section(start, "当前工作状态", "确认、证据、未知和行动彼此分开。", body)], start + 1


def render_cell(cell: Any) -> str:
    if isinstance(cell, dict):
        return f'<a href="{e(safe_href(cell["href"]))}" target="_blank" rel="noreferrer">{e(cell["text"])}</a>'
    return e(cell)


def render_blocks(spec: dict[str, Any], start: int) -> tuple[list[str], int]:
    sections = []
    for block in spec.get("blocks", []):
        kind = block["kind"]
        if kind == "table":
            heads = "".join(f"<th>{e(column)}</th>" for column in block["columns"])
            rows = "".join("<tr>" + "".join(f"<td>{render_cell(cell)}</td>" for cell in row) + "</tr>" for row in block["rows"])
            body = f'<div class="cc-table-wrap"><table class="cc-detail-table"><thead><tr>{heads}</tr></thead><tbody>{rows}</tbody></table></div>'
        elif kind == "bar-list":
            body = panel_html({"kind": "horizontal_bar", "title": block["title"], "unit": block.get("unit", ""), "items": block["items"]}, show_title=False)
        else:
            tone = block.get("tone", "neutral")
            body = f'<div class="cc-note-block is-{e(tone)}"><p>{e(block["body"])}</p></div>'
        sections.append(section(start, block["title"], block.get("note", ""), body))
        start += 1
    return sections, start


def interaction_script(root_id: str) -> str:
    return f'''(() => {{
  const root = document.getElementById({json.dumps(root_id)});
  if (!root) return;
  const buttons = Array.from(root.querySelectorAll('[data-cc-view]'));
  buttons.forEach((button) => {{
    button.addEventListener('click', () => {{
      const view = button.getAttribute('data-cc-view') || 'both';
      root.setAttribute('data-view', view);
      buttons.forEach((peer) => peer.setAttribute('aria-pressed', String(peer === button)));
    }});
  }});
}})();'''


def css_for(root_id: str, tokens: dict[str, Any], skill_root: Path) -> tuple[str, str]:
    css_template = (skill_root / "assets" / "context-page.css").read_text(encoding="utf-8")
    css = css_template.replace("__ROOT__", f"#{root_id}")
    colors = tokens.get("colors", {})
    mapping = {
        "paper": "paper", "paper_deep": "paper-deep", "ink": "ink", "ink_dark": "ink-dark",
        "muted": "muted", "line": "line", "green": "green", "teal": "teal", "violet": "violet",
        "blue": "blue", "orange": "orange", "coral": "coral",
    }
    variables = []
    for token_name, css_name in mapping.items():
        value = colors.get(token_name)
        if isinstance(value, str) and HEX_COLOR.fullmatch(value):
            variables.append(f"--cc-{css_name}:{value}")
    return css, ";".join(variables)


def render_root(spec: dict[str, Any], root_id: str, style_vars: str) -> str:
    section_number = 1
    if spec["visual_type"] == "comparison-matrix":
        sections, section_number = render_comparison(spec, section_number)
    elif spec["visual_type"] == "data-overview":
        sections, section_number = render_data(spec, section_number)
    elif spec["visual_type"] == "structure-map":
        sections, section_number = render_structure(spec, section_number)
    else:
        sections, section_number = render_decision(spec, section_number)
    extra, section_number = render_blocks(spec, section_number)
    sections.extend(extra)
    footer = f'''<footer class="cc-footer"><span>{e(spec["id"])} · {e(spec.get("created", ""))}</span><span>{e(spec.get("previous", "无前序 checkpoint"))}</span></footer>'''
    return f'''<main id="{e(root_id)}" class="cc-root" data-view="both" style="{e(style_vars)}">
  <div class="cc-shell">
    {render_header(spec)}
    {''.join(sections)}
    {footer}
  </div>
</main>'''


def render_fragment(spec: dict[str, Any], tokens: dict[str, Any], skill_root: Path) -> str:
    root_id = "context-checkpoint-" + spec["id"].lower()
    css, style_vars = css_for(root_id, tokens, skill_root)
    return f'<style>\n{css}\n</style>\n{render_root(spec, root_id, style_vars)}\n<script>\n{interaction_script(root_id)}\n</script>\n'


def render_document(spec: dict[str, Any], tokens: dict[str, Any], skill_root: Path) -> str:
    root_id = "context-checkpoint-" + spec["id"].lower()
    css, style_vars = css_for(root_id, tokens, skill_root)
    paper = tokens.get("colors", {}).get("paper", "#F6F0DE")
    return f'''<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{e(spec["title"])}</title>
  <style>html,body{{margin:0;background:{e(paper)}}}{css}</style>
</head>
<body>
{render_root(spec, root_id, style_vars)}
<script>{interaction_script(root_id)}</script>
</body>
</html>
'''


def yaml_string(value: Any) -> str:
    return json.dumps("" if value is None else str(value), ensure_ascii=False)


def markdown_list(items: Iterable[str]) -> str:
    values = list(items)
    return "\n".join(f"- {item}" for item in values) if values else "- 尚未记录"


def render_markdown(spec: dict[str, Any], page_name: str, spec_name: str) -> str:
    source = spec.get("source", {})
    lines = [
        "---", f"context_id: {yaml_string(spec['id'])}", f"project: {yaml_string(spec['project'])}",
        f"created: {yaml_string(spec['created'])}", f"trigger: {yaml_string(spec.get('trigger', 'explicit'))}",
        f"visual_type: {yaml_string(spec['visual_type'])}", f"status: {yaml_string(spec.get('status', 'confirmed'))}",
        f"previous: {yaml_string(spec.get('previous', ''))}", f"thread_id: {yaml_string(source.get('thread_id', ''))}",
        f"source_turns: {json.dumps(source.get('turns', []), ensure_ascii=False)}", f"html: {yaml_string('../pages/' + page_name)}",
        f"spec: {yaml_string('../specs/' + spec_name)}", "---", "", f"# {spec['title']}", "",
        f"[打开阶段成果页面](../pages/{page_name})", "", "> [!summary] 阶段结论", f"> {spec['summary']}", "",
        "## 证据边界", "", str(spec.get("evidence_boundary", "尚未记录。")), "",
    ]
    if spec["visual_type"] == "comparison-matrix":
        lines.extend(["## 横向对照", "", "| 来源 | 研究问题 | 原文发现 | 产品推论 |", "| --- | --- | --- | --- |"])
        for row in spec["comparison_rows"]:
            values = [f"{row['section']} {row['title']}（{row['method']}）", row["question"], row["finding"], row["constraint"]]
            lines.append("| " + " | ".join(str(value).replace("|", "\\|") for value in values) + " |")
        lines.extend(["", "## 产品逻辑链", "", " → ".join(f"{item['section']} {item['label']}" for item in spec["chain"]), "", f"**产品边界：** {spec['product_boundary']}", ""])
    elif spec["visual_type"] == "data-overview":
        for panel in spec["panels"]:
            lines.extend([f"## {panel['title']}", "", "；".join(f"{item['label']} {fmt_number(item['value'])}" for item in panel["items"]) + "。", ""])
    elif spec["visual_type"] == "structure-map":
        lines.extend(["## 结构", "", f"**角色：** {spec['role']}", "", f"**公式：** {spec['formula']}", ""])
        for index, step in enumerate(spec["steps"], start=1):
            pivot = "（核心转折）" if step.get("pivot") else ""
            lines.append(f"{index}. **{step['label']}**{pivot}：{step['detail']}")
        lines.append("")
    else:
        for title, field in (("已经确认", "confirmed"), ("证据与依据", "evidence"), ("仍待解决", "open_questions")):
            lines.extend([f"## {title}", "", markdown_list(spec.get(field, [])), ""])
    lines.extend(["## 下一步", "", markdown_list(spec.get("next_actions", [])), ""])
    if source.get("links"):
        lines.extend(["## 来源链接", "", markdown_list([str(link) for link in source["links"]]), ""])
    lines.extend([f"[查看可再生 JSON](../specs/{spec_name})", ""])
    return "\n".join(lines)


def write_artifacts(spec: dict[str, Any], tokens: dict[str, Any], output_root: Path, skill_root: Path, fragment_output: Path | None) -> dict[str, str]:
    stem = f"{spec['id']}-{slugify(spec['title'])}"
    page_name, note_name, spec_name = stem + ".html", stem + ".md", stem + ".json"
    page_path = output_root / "pages" / page_name
    note_path = output_root / "checkpoints" / note_name
    spec_path = output_root / "specs" / spec_name
    for folder in (page_path.parent, note_path.parent, spec_path.parent):
        folder.mkdir(parents=True, exist_ok=True)
    page_path.write_text(render_document(spec, tokens, skill_root), encoding="utf-8")
    note_path.write_text(render_markdown(spec, page_name, spec_name), encoding="utf-8")
    spec_path.write_text(json.dumps(spec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    result = {"html": str(page_path.resolve()), "markdown": str(note_path.resolve()), "spec": str(spec_path.resolve()), "visual_type": spec["visual_type"]}
    if fragment_output:
        fragment_output.parent.mkdir(parents=True, exist_ok=True)
        fragment_output.write_text(render_fragment(spec, tokens, skill_root), encoding="utf-8")
        result["fragment"] = str(fragment_output.resolve())
    return result


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path, help="UTF-8 checkpoint JSON")
    parser.add_argument("--output-root", type=Path, help="Workspace output folder; defaults to ./outputs/Context/<project>")
    parser.add_argument("--style", type=Path, help="Optional style token JSON")
    parser.add_argument("--fragment-output", type=Path, help="Optional inline HTML fragment path")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    skill_root = Path(__file__).resolve().parents[1]
    style_path = args.style or skill_root / "assets" / "context-paper.json"
    try:
        spec = normalize_spec(load_json(args.input))
        tokens = load_json(style_path)
        output_root = args.output_root.expanduser() if args.output_root else Path.cwd() / "outputs" / "Context" / slugify(spec["project"])
        result = write_artifacts(spec, tokens, output_root, skill_root, args.fragment_output)
    except (ValueError, RuntimeError, OSError, KeyError) as exc:
        print(f"context-checkpoint: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
