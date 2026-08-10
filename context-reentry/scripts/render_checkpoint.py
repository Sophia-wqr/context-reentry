#!/usr/bin/env python3
"""Render a Context Reentry checkpoint as PNG, workspace Markdown, and normalized JSON."""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError as exc:  # pragma: no cover - exercised by the caller's fallback path
    raise SystemExit(
        "Pillow is required. Load the Codex workspace dependencies and rerun with the bundled Python."
    ) from exc


HEX_COLOR = re.compile(r"^#[0-9A-Fa-f]{6}$")
VALID_TYPES = {"data-overview", "comparison-matrix", "structure-map", "decision-checkpoint"}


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


def text_list(value: Any, field: str, limit: int = 4) -> list[str]:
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
        raise ValueError(f"`{field}` supports at most {limit} items; move detail to Markdown.")
    return result


def normalize_spec(raw: dict[str, Any]) -> dict[str, Any]:
    spec = dict(raw)
    checkpoint_id = require_text(spec, "id")
    if not re.fullmatch(r"CP-\d{3,}", checkpoint_id):
        raise ValueError("`id` must match CP-001, CP-002, and so on.")
    visual_type = require_text(spec, "visual_type")
    if visual_type not in VALID_TYPES:
        raise ValueError(f"Unsupported `visual_type`: {visual_type}")

    require_text(spec, "project")
    require_text(spec, "title")
    require_text(spec, "summary")
    spec.setdefault("created", now_iso())
    spec.setdefault("trigger", "explicit")
    spec.setdefault("status", "confirmed")
    spec.setdefault("evidence_boundary", "证据范围尚未单独说明；以当前对话和关联文件为准。")
    spec["next_actions"] = text_list(spec.get("next_actions"), "next_actions")
    spec["open_questions"] = text_list(spec.get("open_questions"), "open_questions")

    source = spec.get("source", {})
    if source is None:
        source = {}
    if not isinstance(source, dict):
        raise ValueError("`source` must be an object when provided.")
    for array_field in ("turns", "links"):
        if array_field in source and not isinstance(source[array_field], list):
            raise ValueError(f"`source.{array_field}` must be an array.")
    spec["source"] = source

    if visual_type == "data-overview":
        validate_data(spec)
    elif visual_type == "comparison-matrix":
        validate_comparison(spec)
    elif visual_type == "structure-map":
        validate_structure(spec)
    else:
        validate_decision(spec)
    return spec


def validate_data(spec: dict[str, Any]) -> None:
    panels = spec.get("panels")
    if not isinstance(panels, list) or len(panels) != 2:
        raise ValueError("`data-overview` requires exactly two panels.")
    for panel_index, panel in enumerate(panels):
        if not isinstance(panel, dict):
            raise ValueError(f"Panel {panel_index + 1} must be an object.")
        if panel.get("kind") not in {"horizontal_bar", "vertical_bar"}:
            raise ValueError(f"Panel {panel_index + 1} has an unsupported `kind`.")
        if not isinstance(panel.get("title"), str) or not panel["title"].strip():
            raise ValueError(f"Panel {panel_index + 1} requires a title.")
        items = panel.get("items")
        if not isinstance(items, list) or not 2 <= len(items) <= 8:
            raise ValueError(f"Panel {panel_index + 1} requires 2–8 items.")
        for item_index, item in enumerate(items):
            if not isinstance(item, dict):
                raise ValueError(f"Panel {panel_index + 1}, item {item_index + 1} must be an object.")
            if not isinstance(item.get("label"), str) or not item["label"].strip():
                raise ValueError(f"Panel {panel_index + 1}, item {item_index + 1} requires a label.")
            value = item.get("value")
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
                raise ValueError(f"Panel {panel_index + 1}, item {item_index + 1} needs a non-negative number.")
            if "color" in item and not HEX_COLOR.fullmatch(str(item["color"])):
                raise ValueError(f"Panel {panel_index + 1}, item {item_index + 1} has an invalid hex color.")


def validate_structure(spec: dict[str, Any]) -> None:
    require_text(spec, "role")
    require_text(spec, "formula")
    steps = spec.get("steps")
    if not isinstance(steps, list) or not 3 <= len(steps) <= 8:
        raise ValueError("`structure-map` requires 3–8 steps.")
    pivot_count = 0
    for index, step in enumerate(steps):
        if not isinstance(step, dict):
            raise ValueError(f"Step {index + 1} must be an object.")
        for field in ("label", "detail"):
            if not isinstance(step.get(field), str) or not step[field].strip():
                raise ValueError(f"Step {index + 1} requires `{field}`.")
        pivot_count += bool(step.get("pivot"))
    if pivot_count > 1:
        raise ValueError("Mark at most one structure step as `pivot`.")


def validate_comparison(spec: dict[str, Any]) -> None:
    rows = spec.get("comparison_rows")
    if not isinstance(rows, list) or not 3 <= len(rows) <= 4:
        raise ValueError("`comparison-matrix` requires 3–4 comparison rows.")
    required = ("section", "title", "method", "question", "finding", "constraint")
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            raise ValueError(f"Comparison row {index + 1} must be an object.")
        for field in required:
            if not isinstance(row.get(field), str) or not row[field].strip():
                raise ValueError(f"Comparison row {index + 1} requires `{field}`.")
        if "color" in row and not HEX_COLOR.fullmatch(str(row["color"])):
            raise ValueError(f"Comparison row {index + 1} has an invalid hex color.")

    chain = spec.get("chain")
    if not isinstance(chain, list) or len(chain) != len(rows):
        raise ValueError("`comparison-matrix.chain` needs one item per comparison row.")
    for index, item in enumerate(chain):
        if not isinstance(item, dict):
            raise ValueError(f"Chain item {index + 1} must be an object.")
        for field in ("section", "label"):
            if not isinstance(item.get(field), str) or not item[field].strip():
                raise ValueError(f"Chain item {index + 1} requires `{field}`.")
    require_text(spec, "product_boundary")


def validate_decision(spec: dict[str, Any]) -> None:
    sections = ("confirmed", "evidence", "open_questions", "next_actions")
    total = 0
    for field in sections:
        spec[field] = text_list(spec.get(field), field)
        total += len(spec[field])
    if total == 0:
        raise ValueError("`decision-checkpoint` needs content in at least one decision section.")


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


def rgb(color: str) -> tuple[int, int, int]:
    color = color.lstrip("#")
    return tuple(int(color[index : index + 2], 16) for index in (0, 2, 4))  # type: ignore[return-value]


def blend(foreground: str, background: str, amount: float) -> tuple[int, int, int]:
    fg = rgb(foreground)
    bg = rgb(background)
    return tuple(round(bg[index] + (fg[index] - bg[index]) * amount) for index in range(3))


def format_number(value: int | float) -> str:
    if isinstance(value, int) or float(value).is_integer():
        return f"{int(value):,}"
    return f"{value:,.1f}".rstrip("0").rstrip(".")


class Canvas:
    def __init__(self, tokens: dict[str, Any]) -> None:
        self.tokens = tokens
        width = int(tokens["canvas"]["width"])
        height = int(tokens["canvas"]["height"])
        self.colors: dict[str, str] = tokens["colors"]
        self.image = Image.new("RGB", (width, height), rgb(self.colors["paper"]))
        self.draw = ImageDraw.Draw(self.image)
        self._font_cache: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}

    def font(self, role: str, size: int) -> ImageFont.FreeTypeFont:
        key = (role, size)
        if key in self._font_cache:
            return self._font_cache[key]
        candidates = self.tokens["font_candidates"].get(role, [])
        for candidate in candidates:
            path = Path(candidate).expanduser()
            if not path.exists():
                continue
            try:
                selected = ImageFont.truetype(str(path), size=size)
                self._font_cache[key] = selected
                return selected
            except OSError:
                continue
        raise RuntimeError(f"No usable `{role}` font found. Update assets/context-paper.json.")

    def text_width(self, text: str, font: ImageFont.FreeTypeFont) -> float:
        box = self.draw.textbbox((0, 0), text, font=font)
        return box[2] - box[0]

    def line_height(self, font: ImageFont.FreeTypeFont, gap: int = 6) -> int:
        box = self.draw.textbbox((0, 0), "国Ag", font=font)
        return box[3] - box[1] + gap

    def wrap(self, text: str, font: ImageFont.FreeTypeFont, max_width: int, max_lines: int) -> list[str]:
        text = re.sub(r"\s+", " ", str(text).strip())
        if not text:
            return []
        tokens = re.findall(r"[A-Za-z0-9]+(?:[./:_+\-][A-Za-z0-9]+)*|\s+|.", text)
        lines: list[str] = []
        current = ""

        def append_token(token: str) -> None:
            nonlocal current
            candidate = (current + token).lstrip() if not current else current + token
            if self.text_width(candidate, font) <= max_width:
                current = candidate
                return
            if current:
                lines.append(current.rstrip())
                current = token.lstrip()
            else:
                current = token.lstrip()
            while current and self.text_width(current, font) > max_width:
                piece = ""
                for char in current:
                    if piece and self.text_width(piece + char, font) > max_width:
                        break
                    piece += char
                lines.append(piece)
                current = current[len(piece) :].lstrip()

        for token in tokens:
            append_token(token)
            if len(lines) >= max_lines:
                break
        if current and len(lines) < max_lines:
            lines.append(current.rstrip())

        consumed = "".join(lines).replace(" ", "")
        original = text.replace(" ", "")
        if len(consumed) < len(original) and lines:
            last = lines[-1].rstrip()
            while last and self.text_width(last + "…", font) > max_width:
                last = last[:-1]
            lines[-1] = last.rstrip() + "…"
        return lines[:max_lines]

    def draw_wrapped(
        self,
        xy: tuple[int, int],
        text: str,
        font: ImageFont.FreeTypeFont,
        fill: str | tuple[int, int, int],
        max_width: int,
        max_lines: int,
        line_gap: int = 6,
    ) -> int:
        lines = self.wrap(text, font, max_width, max_lines)
        line_height = self.line_height(font, line_gap)
        x, y = xy
        for index, line in enumerate(lines):
            self.draw.text((x, y + index * line_height), line, font=font, fill=fill)
        return len(lines) * line_height

    def draw_centered_wrapped(
        self,
        center_x: int,
        y: int,
        text: str,
        font: ImageFont.FreeTypeFont,
        fill: str | tuple[int, int, int],
        max_width: int,
        max_lines: int,
        line_gap: int = 5,
    ) -> int:
        lines = self.wrap(text, font, max_width, max_lines)
        line_height = self.line_height(font, line_gap)
        for index, line in enumerate(lines):
            width = self.text_width(line, font)
            self.draw.text((center_x - width / 2, y + index * line_height), line, font=font, fill=fill)
        return len(lines) * line_height


def draw_header(canvas: Canvas, spec: dict[str, Any]) -> None:
    draw = canvas.draw
    colors = canvas.colors
    bold = canvas.font("bold", 20)
    display = canvas.font("display", 49)
    body = canvas.font("body", 24)
    utility = canvas.font("utility", 18)

    draw.line((48, 50, 48, 820), fill=colors["teal"], width=3)
    draw.ellipse((41, 48, 55, 62), fill=colors["teal"])
    draw.ellipse((42, 812, 54, 824), outline=colors["teal"], width=3)
    draw.rectangle((40, 226, 56, 246), fill=colors["coral"])

    utility_text = f"CONTEXT / {spec['id']}"
    draw.text((96, 48), utility_text, font=utility, fill=colors["teal"])
    project_width = canvas.text_width(spec["project"], bold)
    draw.text((1496 - project_width, 48), spec["project"], font=bold, fill=colors["muted"])

    canvas.draw_wrapped((96, 84), spec["title"], display, colors["ink_dark"], 1260, 2, 8)
    canvas.draw_wrapped((96, 170), spec["summary"], body, colors["ink"], 1370, 2, 7)

    status = str(spec.get("status", "confirmed")).upper()
    status_width = canvas.text_width(status, utility)
    badge_x = 1496 - status_width - 24
    draw.rounded_rectangle((badge_x, 104, 1496, 140), radius=18, fill=blend(colors["teal"], colors["paper"], 0.12))
    draw.text((badge_x + 12, 111), status, font=utility, fill=colors["teal"])


def draw_footer(canvas: Canvas, spec: dict[str, Any]) -> None:
    draw = canvas.draw
    colors = canvas.colors
    small = canvas.font("body", 17)
    utility = canvas.font("utility", 15)
    footer_y = int(canvas.tokens["canvas"]["footer_y"])
    draw.line((96, footer_y, 1496, footer_y), fill=colors["line"], width=2)
    boundary = str(spec.get("evidence_boundary", ""))
    canvas.draw_wrapped((96, footer_y + 16), f"证据边界｜{boundary}", small, colors["muted"], 1110, 1, 4)
    created = str(spec.get("created", ""))[:16].replace("T", " ")
    right = f"{spec.get('trigger', 'explicit')} · {created}"
    right_width = canvas.text_width(right, utility)
    draw.text((1496 - right_width, footer_y + 19), right, font=utility, fill=colors["muted"])


def item_color(item: dict[str, Any], index: int, colors: dict[str, str]) -> str:
    if isinstance(item.get("color"), str) and HEX_COLOR.fullmatch(item["color"]):
        return item["color"]
    sequence = ["green", "violet", "blue", "orange", "gray", "teal", "coral"]
    return colors[sequence[index % len(sequence)]]


def draw_panel_heading(canvas: Canvas, panel: dict[str, Any], x: int, y: int, width: int) -> None:
    draw = canvas.draw
    colors = canvas.colors
    title_font = canvas.font("bold", 28)
    unit_font = canvas.font("body", 18)
    draw.text((x, y), panel["title"], font=title_font, fill=colors["ink_dark"])
    unit = str(panel.get("unit", ""))
    if unit:
        unit_width = canvas.text_width(unit, unit_font)
        draw.text((x + width - unit_width, y + 8), unit, font=unit_font, fill=colors["muted"])
    draw.line((x, y + 52, x + width, y + 52), fill=colors["line"], width=2)


def draw_horizontal_bar(canvas: Canvas, panel: dict[str, Any], x: int, y: int, width: int, height: int) -> None:
    draw_panel_heading(canvas, panel, x, y, width)
    draw = canvas.draw
    colors = canvas.colors
    label_font = canvas.font("body", 21)
    value_font = canvas.font("utility", 21)
    note_font = canvas.font("body", 18)
    items: list[dict[str, Any]] = panel["items"]
    maximum = max(float(item["value"]) for item in items) or 1.0
    chart_top = y + 82
    chart_bottom = y + height - 54
    available = chart_bottom - chart_top
    row_height = min(72, max(48, available // len(items)))
    label_width = 220
    track_x = x + label_width + 28
    value_width = 58
    track_width = width - label_width - value_width - 48
    track_height = 18

    for index, item in enumerate(items):
        row_y = chart_top + index * row_height
        canvas.draw_wrapped((x, row_y - 5), item["label"], label_font, colors["ink"], label_width, 2, 3)
        bar_y = row_y + 7
        draw.rectangle((track_x, bar_y, track_x + track_width, bar_y + track_height), fill=colors["paper_deep"])
        fill_width = round(track_width * float(item["value"]) / maximum)
        if float(item["value"]) > 0:
            fill_width = max(fill_width, 3)
        draw.rectangle((track_x, bar_y, track_x + fill_width, bar_y + track_height), fill=item_color(item, index, colors))
        value = format_number(item["value"])
        value_w = canvas.text_width(value, value_font)
        draw.text((x + width - value_w, row_y), value, font=value_font, fill=colors["ink"])

    note = str(panel.get("note", ""))
    if note:
        canvas.draw_wrapped((x, y + height - 30), note, note_font, colors["muted"], width, 1, 3)


def draw_vertical_bar(canvas: Canvas, panel: dict[str, Any], x: int, y: int, width: int, height: int) -> None:
    draw_panel_heading(canvas, panel, x, y, width)
    draw = canvas.draw
    colors = canvas.colors
    value_font = canvas.font("utility", 20)
    label_font = canvas.font("body", 19)
    note_font = canvas.font("body", 18)
    items: list[dict[str, Any]] = panel["items"]
    maximum = max(float(item["value"]) for item in items) or 1.0
    chart_left = x + 18
    chart_right = x + width - 10
    chart_top = y + 92
    baseline = y + height - 70
    chart_height = baseline - chart_top
    draw.line((chart_left, baseline, chart_right, baseline), fill=colors["line"], width=2)
    slot = (chart_right - chart_left) / len(items)
    bar_width = min(76, slot * 0.68)

    for index, item in enumerate(items):
        center = chart_left + slot * (index + 0.5)
        value = float(item["value"])
        bar_height = chart_height * value / maximum
        left = center - bar_width / 2
        top = baseline - bar_height
        draw.rectangle((left, top, left + bar_width, baseline), fill=item_color(item, index if panel.get("multicolor") else 0, colors))
        value_text = format_number(item["value"])
        value_width = canvas.text_width(value_text, value_font)
        draw.text((center - value_width / 2, top - 31), value_text, font=value_font, fill=colors["ink"])
        label_width = canvas.text_width(item["label"], label_font)
        draw.text((center - label_width / 2, baseline + 12), item["label"], font=label_font, fill=colors["ink"])

    note = str(panel.get("note", ""))
    if note:
        canvas.draw_wrapped((x, y + height - 30), note, note_font, colors["muted"], width, 1, 3)


def render_data(canvas: Canvas, spec: dict[str, Any]) -> None:
    left_x, right_x = 96, 824
    panel_y, panel_w, panel_h = 244, 680, 540
    canvas.draw.line((800, 250, 800, 790), fill=canvas.colors["line"], width=2)
    for panel, x in zip(spec["panels"], (left_x, right_x)):
        if panel["kind"] == "horizontal_bar":
            draw_horizontal_bar(canvas, panel, x, panel_y, panel_w, panel_h)
        else:
            draw_vertical_bar(canvas, panel, x, panel_y, panel_w, panel_h)


def render_comparison(canvas: Canvas, spec: dict[str, Any]) -> None:
    draw = canvas.draw
    colors = canvas.colors
    rows: list[dict[str, Any]] = spec["comparison_rows"]
    chain: list[dict[str, Any]] = spec["chain"]
    utility = canvas.font("utility", 14)
    body = canvas.font("body", 19)
    body_small = canvas.font("body", 16)
    bold = canvas.font("bold", 21)
    bold_small = canvas.font("bold", 17)
    header_font = canvas.font("bold", 18)

    matrix_label = "EVIDENCE MATRIX"
    draw.text((96, 232), matrix_label, font=utility, fill=colors["teal"])
    matrix_label_width = canvas.text_width(matrix_label, utility)
    draw.text((108 + matrix_label_width, 228), "/ 横向对照", font=body_small, fill=colors["teal"])
    right_label = "原文发现  →  产品设计约束"
    right_width = canvas.text_width(right_label, body_small)
    draw.text((1504 - right_width, 228), right_label, font=body_small, fill=colors["muted"])

    x_edges = [96, 344, 650, 1038, 1504]
    header_top = 266
    header_bottom = 308
    table_bottom = 644
    draw.rectangle((96, header_top, 1504, header_bottom), fill=colors["ink_dark"])
    headers = ["来源 / 方法", "研究问题", "关键发现", "对产品的设计约束"]
    for index, label in enumerate(headers):
        draw.text((x_edges[index] + 18, header_top + 10), label, font=header_font, fill=colors["paper"])

    row_height = (table_bottom - header_bottom) // len(rows)
    for index, row in enumerate(rows):
        top = header_bottom + index * row_height
        bottom = table_bottom if index == len(rows) - 1 else top + row_height
        accent = str(row.get("color") or colors[["teal", "blue", "green", "coral"][index]])
        draw.rectangle((96, top, 1504, bottom), fill=blend(accent, colors["paper"], 0.03))
        draw.rectangle((96, top, 103, bottom), fill=accent)
        draw.line((96, bottom, 1504, bottom), fill=colors["line"], width=2)
        for edge in x_edges[1:-1]:
            draw.line((edge, top + 10, edge, bottom - 10), fill=colors["line"], width=1)

        section = row["section"]
        draw.text((119, top + 14), section, font=utility, fill=accent)
        section_width = canvas.text_width(section, utility)
        draw.text((132 + section_width, top + 10), row["title"], font=bold, fill=colors["ink_dark"])
        draw.text((119, top + 50), row["method"], font=utility, fill=colors["muted"])
        canvas.draw_wrapped((x_edges[1] + 18, top + 16), row["question"], body, colors["ink"], x_edges[2] - x_edges[1] - 36, 2, 4)
        canvas.draw_wrapped((x_edges[2] + 18, top + 16), row["finding"], body, colors["ink"], x_edges[3] - x_edges[2] - 36, 2, 4)
        canvas.draw_wrapped((x_edges[3] + 18, top + 16), row["constraint"], body, colors["ink_dark"], x_edges[4] - x_edges[3] - 36, 2, 4)

    chain_y = table_bottom + 28
    draw.text((96, chain_y), "证据链｜横向发现最终收束成一条产品逻辑", font=bold_small, fill=colors["ink_dark"])

    node_top = chain_y + 38
    node_bottom = node_top + 62
    gap = 82
    node_width = (1408 - gap * (len(chain) - 1)) // len(chain)
    node_xs = [96 + index * (node_width + gap) for index in range(len(chain))]
    for index, (item, row, x) in enumerate(zip(chain, rows, node_xs)):
        accent = str(row.get("color") or colors[["teal", "blue", "green", "coral"][index]])
        draw.rounded_rectangle(
            (x, node_top, x + node_width, node_bottom),
            radius=8,
            fill=blend(accent, colors["paper"], 0.07),
            outline=colors["line"],
            width=2,
        )
        draw.rectangle((x, node_top, x + 7, node_bottom), fill=accent)
        draw.text((x + 22, node_top + 13), item["section"], font=utility, fill=accent)
        draw.text((x + 76, node_top + 9), item["label"], font=bold, fill=colors["ink_dark"])
        if index < len(chain) - 1:
            line_start = x + node_width + 10
            line_end = node_xs[index + 1] - 16
            line_y = (node_top + node_bottom) // 2
            draw.line((line_start, line_y, line_end, line_y), fill=colors["muted"], width=2)
            draw.polygon(
                [(line_end - 1, line_y), (line_end - 10, line_y - 6), (line_end - 10, line_y + 6)],
                fill=colors["muted"],
            )

    conclusion_top = node_bottom + 14
    conclusion_bottom = 827
    draw.rounded_rectangle((96, conclusion_top, 1504, conclusion_bottom), radius=8, fill=colors["ink_dark"])
    draw.text((120, conclusion_top + 9), "PRODUCT BOUNDARY", font=utility, fill=colors["green"])
    conclusion_font = canvas.font("bold", 22)
    canvas.draw_wrapped((330, conclusion_top + 5), spec["product_boundary"], conclusion_font, colors["paper"], 1135, 1, 4)


def draw_info_strip(canvas: Canvas, x: int, y: int, width: int, label: str, value: str, accent: str) -> None:
    draw = canvas.draw
    colors = canvas.colors
    label_font = canvas.font("bold", 16)
    value_font = canvas.font("body", 20)
    draw.rounded_rectangle((x, y, x + width, y + 126), radius=10, fill=blend(accent, colors["paper"], 0.07), outline=colors["line"], width=2)
    draw.rectangle((x, y, x + 8, y + 126), fill=accent)
    draw.text((x + 26, y + 18), label.upper(), font=label_font, fill=accent)
    canvas.draw_wrapped((x + 26, y + 50), value, value_font, colors["ink"], width - 52, 2, 6)


def render_structure(canvas: Canvas, spec: dict[str, Any]) -> None:
    draw = canvas.draw
    colors = canvas.colors
    draw_info_strip(canvas, 96, 238, 500, "作者身份", spec["role"], colors["teal"])
    draw_info_strip(canvas, 620, 238, 884, "一句话公式", spec["formula"], colors["green"])

    steps: list[dict[str, Any]] = spec["steps"]
    start_x, end_x, line_y = 132, 1468, 495
    draw.line((start_x, line_y, end_x, line_y), fill=colors["line"], width=5)
    spacing = (end_x - start_x) / (len(steps) - 1)
    phase_font = canvas.font("body", 15)
    label_font = canvas.font("bold", 22)
    detail_font = canvas.font("body", 17)
    number_font = canvas.font("utility", 16)

    for index, step in enumerate(steps):
        center_x = round(start_x + spacing * index)
        if index < len(steps) - 1:
            chevron_x = round(center_x + spacing / 2)
            draw.polygon(
                [(chevron_x - 5, line_y - 7), (chevron_x + 6, line_y), (chevron_x - 5, line_y + 7)],
                fill=colors["line"],
            )
        pivot = bool(step.get("pivot"))
        accent = colors["coral"] if pivot else colors["teal"]
        radius = 28 if pivot else 23
        draw.ellipse(
            (center_x - radius, line_y - radius, center_x + radius, line_y + radius),
            fill=accent if pivot else colors["paper"],
            outline=accent,
            width=4 if pivot else 3,
        )
        number = f"{index + 1:02d}"
        number_width = canvas.text_width(number, number_font)
        number_fill = colors["paper"] if pivot else accent
        draw.text((center_x - number_width / 2, line_y - 10), number, font=number_font, fill=number_fill)

        phase = str(step.get("phase", "步骤"))
        phase_width = canvas.text_width(phase, phase_font)
        draw.text((center_x - phase_width / 2, 405), phase, font=phase_font, fill=colors["muted"])
        canvas.draw_centered_wrapped(center_x, 432, step["label"], label_font, accent if pivot else colors["ink_dark"], max(130, int(spacing - 22)), 2, 4)
        canvas.draw_centered_wrapped(center_x, 548, step["detail"], detail_font, colors["ink"], max(130, int(spacing - 24)), 3, 5)

    actions: list[str] = spec.get("next_actions", [])
    if actions:
        accent = colors["violet"]
        draw.rounded_rectangle((96, 744, 1504, 808), radius=10, fill=blend(accent, colors["paper"], 0.07))
        action_font = canvas.font("body", 20)
        label_font_small = canvas.font("utility", 16)
        draw.text((118, 765), "NEXT", font=label_font_small, fill=accent)
        canvas.draw_wrapped((195, 761), actions[0], action_font, colors["ink"], 1285, 1, 5)


def draw_decision_box(
    canvas: Canvas,
    rect: tuple[int, int, int, int],
    label: str,
    items: list[str],
    accent: str,
) -> None:
    x1, y1, x2, y2 = rect
    draw = canvas.draw
    colors = canvas.colors
    title_font = canvas.font("bold", 26)
    bullet_font = canvas.font("body", 20)
    empty_font = canvas.font("body", 18)
    draw.rounded_rectangle(rect, radius=12, fill=blend(accent, colors["paper"], 0.055), outline=colors["line"], width=2)
    draw.rectangle((x1, y1, x2, y1 + 7), fill=accent)
    draw.ellipse((x1 + 26, y1 + 28, x1 + 40, y1 + 42), fill=accent)
    draw.text((x1 + 54, y1 + 20), label, font=title_font, fill=colors["ink_dark"])
    if not items:
        draw.text((x1 + 28, y1 + 90), "— 尚未记录", font=empty_font, fill=colors["muted"])
        return
    y = y1 + 78
    for item in items:
        draw.ellipse((x1 + 29, y + 8, x1 + 37, y + 16), fill=accent)
        height = canvas.draw_wrapped((x1 + 52, y), item, bullet_font, colors["ink"], x2 - x1 - 80, 2, 4)
        y += max(43, height + 9)
        if y > y2 - 28:
            break


def render_decision(canvas: Canvas, spec: dict[str, Any]) -> None:
    colors = canvas.colors
    draw_decision_box(canvas, (96, 240, 776, 490), "已经确认", spec["confirmed"], colors["teal"])
    draw_decision_box(canvas, (824, 240, 1504, 490), "证据与依据", spec["evidence"], colors["green"])
    draw_decision_box(canvas, (96, 524, 776, 806), "仍待解决", spec["open_questions"], colors["orange"])
    draw_decision_box(canvas, (824, 524, 1504, 806), "下一步动作", spec["next_actions"], colors["violet"])


def render_png(spec: dict[str, Any], tokens: dict[str, Any], output: Path) -> None:
    canvas = Canvas(tokens)
    draw_header(canvas, spec)
    if spec["visual_type"] == "data-overview":
        render_data(canvas, spec)
    elif spec["visual_type"] == "comparison-matrix":
        render_comparison(canvas, spec)
    elif spec["visual_type"] == "structure-map":
        render_structure(canvas, spec)
    else:
        render_decision(canvas, spec)
    draw_footer(canvas, spec)
    output.parent.mkdir(parents=True, exist_ok=True)
    canvas.image.save(output, format="PNG", optimize=True)


def yaml_string(value: Any) -> str:
    return json.dumps("" if value is None else str(value), ensure_ascii=False)


def markdown_list(items: Iterable[str], empty: str = "- 尚未记录") -> str:
    values = list(items)
    if not values:
        return empty
    return "\n".join(f"- {item}" for item in values)


def render_markdown(spec: dict[str, Any], image_name: str, spec_name: str) -> str:
    source = spec.get("source", {})
    turns = source.get("turns", [])
    lines = [
        "---",
        f"context_id: {yaml_string(spec['id'])}",
        f"project: {yaml_string(spec['project'])}",
        f"created: {yaml_string(spec['created'])}",
        f"trigger: {yaml_string(spec.get('trigger', 'explicit'))}",
        f"visual_type: {yaml_string(spec['visual_type'])}",
        f"status: {yaml_string(spec.get('status', 'confirmed'))}",
        f"previous: {yaml_string(spec.get('previous', ''))}",
        f"thread_id: {yaml_string(source.get('thread_id', ''))}",
        f"source_turns: {json.dumps(turns, ensure_ascii=False)}",
        f"image: {yaml_string('../assets/' + image_name)}",
        f"spec: {yaml_string('../specs/' + spec_name)}",
        "---",
        "",
        f"# {spec['title']}",
        "",
        f"![{spec['title']}](../assets/{image_name})",
        "",
        "> [!summary] 阶段结论",
        f"> {spec['summary']}",
        "",
        "## 证据边界",
        "",
        str(spec.get("evidence_boundary", "尚未记录。")),
        "",
    ]

    if spec["visual_type"] == "data-overview":
        lines.extend(["## 图中数据", ""])
        for panel in spec["panels"]:
            items = "；".join(f"{item['label']} {format_number(item['value'])}" for item in panel["items"])
            lines.extend([f"### {panel['title']}", "", items + "。", ""])
            if panel.get("note"):
                lines.extend([str(panel["note"]), ""])
    elif spec["visual_type"] == "comparison-matrix":
        lines.extend(
            [
                "## 横向对照",
                "",
                "| 来源 | 研究问题 | 关键发现 | 产品设计约束 |",
                "| --- | --- | --- | --- |",
            ]
        )
        for row in spec["comparison_rows"]:
            source_label = f"{row['section']} {row['title']}（{row['method']}）"
            values = [source_label, row["question"], row["finding"], row["constraint"]]
            escaped = [str(value).replace("|", "\\|") for value in values]
            lines.append("| " + " | ".join(escaped) + " |")
        lines.extend(["", "## 证据链", ""])
        chain_text = " → ".join(f"{item['section']} {item['label']}" for item in spec["chain"])
        lines.extend([chain_text, "", f"**产品边界：** {spec['product_boundary']}", ""])
    elif spec["visual_type"] == "structure-map":
        lines.extend(
            [
                "## 结构",
                "",
                f"**作者身份：** {spec['role']}",
                "",
                f"**一句话公式：** {spec['formula']}",
                "",
            ]
        )
        for index, step in enumerate(spec["steps"], start=1):
            pivot = "（核心转折）" if step.get("pivot") else ""
            lines.append(f"{index}. **{step['label']}**{pivot}：{step['detail']}")
        lines.append("")
    else:
        section_map = [
            ("已经确认", spec["confirmed"]),
            ("证据与依据", spec["evidence"]),
            ("仍待解决", spec["open_questions"]),
        ]
        for title, items in section_map:
            lines.extend([f"## {title}", "", markdown_list(items), ""])

    lines.extend(["## 下一步", "", markdown_list(spec.get("next_actions", [])), ""])
    if source.get("links"):
        lines.extend(["## 来源链接", "", markdown_list([str(link) for link in source["links"]]), ""])
    lines.extend([f"[查看可再生 JSON](../specs/{spec_name})", ""])
    return "\n".join(lines)


def write_artifacts(spec: dict[str, Any], tokens: dict[str, Any], output_root: Path) -> dict[str, str]:
    stem = f"{spec['id']}-{slugify(spec['title'])}"
    image_name = stem + ".png"
    note_name = stem + ".md"
    spec_name = stem + ".json"
    image_path = output_root / "assets" / image_name
    note_path = output_root / "checkpoints" / note_name
    spec_path = output_root / "specs" / spec_name
    for folder in (image_path.parent, note_path.parent, spec_path.parent):
        folder.mkdir(parents=True, exist_ok=True)
    render_png(spec, tokens, image_path)
    spec_path.write_text(json.dumps(spec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    note_path.write_text(render_markdown(spec, image_name, spec_name), encoding="utf-8")
    return {
        "png": str(image_path.resolve()),
        "markdown": str(note_path.resolve()),
        "spec": str(spec_path.resolve()),
        "visual_type": spec["visual_type"],
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path, help="UTF-8 checkpoint JSON")
    parser.add_argument("--output-root", type=Path, help="Workspace output folder; defaults to ./outputs/Context/<project>")
    parser.add_argument("--style", type=Path, help="Optional style token JSON")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    skill_root = Path(__file__).resolve().parents[1]
    style_path = args.style or skill_root / "assets" / "context-paper.json"
    try:
        spec = normalize_spec(load_json(args.input))
        tokens = load_json(style_path)
        output_root = args.output_root.expanduser() if args.output_root else Path.cwd() / "outputs" / "Context" / slugify(spec["project"])
        result = write_artifacts(spec, tokens, output_root)
    except (ValueError, RuntimeError, OSError, KeyError) as exc:
        print(f"context-reentry: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
