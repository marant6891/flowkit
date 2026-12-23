"""Generuje diagram SVG i HTML z modelu pośredniego YAML.

Użycie:
  python generate_diagram.py model.yaml [model2.yaml ...] --out diagrams/
      [--mode working|final] [--brand-from szablon.docx]

Plik wynikowy powstaje tylko wtedy, gdy model i geometria przejdą walidację.
Kody wyjścia: 0 = sukces, 1 = błąd modelu lub geometrii.
"""
from __future__ import annotations

import argparse
import base64
import os
import re
import shutil
import statistics
import sys
import zipfile
from html import escape
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from diagram_core import (  # noqa: E402
    LAYERED_TYPES, MATRIX_TYPES, MOCKUP_TYPES, PROPOSAL_TEXT, SEQUENCE_TYPES, TIMELINE_TYPES, TYPE_LABELS,
    UNCERTAIN_RE, ModelError, block_width, build_theme, image_size, is_proposal, load_model, style_warnings, marked_elements,
    mockup_badge, screen_frame, screen_image, snap, text_width, validate_model, wrap,
    CONTAINER_TYPES, table_column_groups, table_layout, CODE_SKETCH_TEXT, node_image,
    blank_cuts, blank_runs, coverage_warnings, model_changes, old_names, model_digest, open_pixels, screen_segments,
    table_grow, screen_basis, screen_device, control_icon,
)

MAX_WIDTH = 860          # powyżej tej szerokości tekst w Wordzie (A4) staje się nieczytelny
MARGIN = 24
FS_NODE, FS_SUB, FS_EDGE = 14, 12, 12
LINE_NODE, LINE_SUB, LINE_EDGE = 18, 15, 15
EDGE_LABEL_W = 104
LAYOUT_GAPS = (32, 48, 72)  # kolejne próby rozluźnienia układu


class Canvas:
    """Zbiera elementy SVG oraz ich geometrię do kontroli jakości."""

    def __init__(self, theme: dict):
        self.t = theme
        self.layers = {name: [] for name in ("back", "group", "edge", "node", "text")}
        self.nodes: list[dict] = []
        self.groups: list[dict] = []
        self.texts: list[dict] = []
        self.edges: list[dict] = []
        self.width = 0.0
        self.height = 0.0
        self.top = 0.0
        self.display_width: float | None = None  # makieta na zrzucie: skala wyświetlania obrazu
        self.issues: list[str] = []

    def one_line(self, text, size: float, max_width: float, bold: bool = False) -> str:
        """Tekst w jednym wierszu; gdy się nie mieści, zgłasza błąd zamiast po cichu ucinać treść."""
        if len(wrap(text, size, max_width, bold)) > 1:
            self.issues.append(f"tekst nie mieści się w jednym wierszu: '{text}'. Poszerz element")
        return str(text)

    def raw(self, element: str, layer: str = "node") -> None:
        self.layers[layer].append(element)

    def text(self, lines, x, y, size, *, anchor="start", weight=400, fill=None, family=None,
             owner=None, box=None, kind="label", layer="text", line_h=None, spacing=None):
        lines = [lines] if isinstance(lines, str) else lines
        line_h = line_h or round(size * 1.3)
        widths = [text_width(l, size, weight >= 600) for l in lines]
        width = max(widths, default=0)
        left = x - width / 2 if anchor == "middle" else x - width if anchor == "end" else x
        attrs = (f'x="{x:g}" y="{y:g}" font-size="{size}" font-weight="{weight}" '
                 f'text-anchor="{anchor}" fill="{fill or self.t["ink"]}" '
                 f'font-family="{escape(family or self.t["font"], quote=True)}"')
        if spacing:
            attrs += f' letter-spacing="{spacing}"'
        if box:
            attrs += ' data-box="{:g} {:g} {:g} {:g}"'.format(*box)
        spans = "".join(f'<tspan x="{x:g}" dy="{0 if i == 0 else line_h}">{escape(l)}</tspan>'
                        for i, l in enumerate(lines))
        self.layers[layer].append(f"<text {attrs}>{spans}</text>")
        self.texts.append({"x": left, "y": y - size * 0.85, "w": width,
                           "h": size * 1.1 + line_h * (len(lines) - 1),
                           "owner": owner, "box": box, "kind": kind, "text": " ".join(lines)})

    def path(self, d, *, stroke=None, width=1, fill="none", dash=None, layer="edge", extra=""):
        attrs = f'd="{d}" fill="{fill}" stroke="{stroke or self.t["line"]}" stroke-width="{width}"'
        if dash:
            attrs += f' stroke-dasharray="{dash}"'
        self.layers[layer].append(f"<path {attrs} {extra}/>")

    def rect(self, x, y, w, h, *, rx=6, fill=None, stroke=None, width=1, dash=None, layer="node"):
        attrs = (f'x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="{rx}" '
                 f'fill="{fill or self.t["node"]}" stroke="{stroke or self.t["rule"]}" stroke-width="{width}"')
        if dash:
            attrs += f' stroke-dasharray="{dash}"'
        self.layers[layer].append(f"<rect {attrs}/>")

    def edge(self, points, source, target, *, start_arrow=False, end_arrow=True, color=None, conn_id=""):
        extra = ""
        if end_arrow:
            extra += 'marker-end="url(#arrow-line)" '
        if start_arrow:
            extra += 'marker-start="url(#arrow-line-start)" '
        self.path(_rounded(points), stroke=color or self.t["line"], width=1.25, extra=extra)
        self.edges.append({"points": points, "source": source, "target": target, "id": conn_id})

    def to_svg(self, model: dict) -> str:
        t = self.t
        vb_w = self.width + 2 * MARGIN
        vb_h = self.height - self.top + 2 * MARGIN
        vb_y = self.top - MARGIN
        title, desc = escape(str(model["title"])), escape(str(model["alt"]))
        defs = []
        for name, color in (("line", t["line"]),):
            defs.append(f'<marker id="arrow-{name}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" '
                        f'markerHeight="8" orient="auto"><path d="M0 0.8 L9.5 5 L0 9.2 Z" fill="{color}"/></marker>')
            defs.append(f'<marker id="arrow-{name}-start" viewBox="0 0 10 10" refX="1" refY="5" markerWidth="8" '
                        f'markerHeight="8" orient="auto"><path d="M10 0.8 L0.5 5 L10 9.2 Z" fill="{color}"/></marker>')
        body = "\n".join("\n".join(self.layers[k]) for k in ("back", "group", "edge", "node", "text"))
        shown_w = self.display_width or vb_w
        shown_h = vb_h * shown_w / vb_w
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="d-title d-desc" '
            f'width="{shown_w:g}" height="{shown_h:g}" viewBox="{-MARGIN} {vb_y:g} {vb_w:g} {vb_h:g}" '
            f'data-diagram="{escape(str(model["id"]))}" data-model="{model_digest(model)}">\n'
            f'<title id="d-title">{title}</title>\n<desc id="d-desc">{desc}</desc>\n'
            f'<defs>{"".join(defs)}</defs>\n'
            f'<rect x="{-MARGIN}" y="{vb_y:g}" width="{vb_w:g}" height="{vb_h:g}" fill="{t["paper"]}"/>\n'
            f'{body}\n</svg>\n'
        )


def _rounded(points, radius=5) -> str:
    pts = [points[0]]
    for point in points[1:]:
        if point != pts[-1]:
            pts.append(point)
    d = [f"M{pts[0][0]:g} {pts[0][1]:g}"]
    for i in range(1, len(pts) - 1):
        (x0, y0), (x1, y1), (x2, y2) = pts[i - 1], pts[i], pts[i + 1]
        r1 = min(radius, (abs(x1 - x0) + abs(y1 - y0)) / 2)
        r2 = min(radius, (abs(x2 - x1) + abs(y2 - y1)) / 2)
        r = min(r1, r2)
        ax = x1 - (r if x1 > x0 else -r if x1 < x0 else 0)
        ay = y1 - (r if y1 > y0 else -r if y1 < y0 else 0)
        bx = x1 + (r if x2 > x1 else -r if x2 < x1 else 0)
        by = y1 + (r if y2 > y1 else -r if y2 < y1 else 0)
        d.append(f"L{ax:g} {ay:g} Q{x1:g} {y1:g} {bx:g} {by:g}")
    d.append(f"L{pts[-1][0]:g} {pts[-1][1]:g}")
    return " ".join(d)


# --- Węzły -------------------------------------------------------------------

def measure_node(node: dict, down_slots: float = 0) -> dict:
    ntype = node.get("type", "service")
    if ntype == "entity":
        attrs = [str(a) for a in node.get("attributes") or []]
        width = max([176.0, text_width(node["label"], FS_NODE, True) + 28]
                    + [text_width(a, FS_SUB) + 28 for a in attrs])
        return {"w": snap(max(width, down_slots) + 2), "h": snap(34 + 20 * len(attrs) + 8),
                "lines": [node["label"]], "sub": [], "attrs": attrs}
    text_w = 116 if ntype != "decision" else 124
    lines = wrap(node["label"], FS_NODE, text_w, True)
    while len(lines) > 3 and text_w < 240:
        text_w += 24
        lines = wrap(node["label"], FS_NODE, text_w, True)
    sub = wrap(node["sublabel"], FS_SUB, text_w) if node.get("sublabel") else []
    inner = max(block_width(lines, FS_NODE, True), block_width(sub, FS_SUB))
    height = len(lines) * LINE_NODE + len(sub) * LINE_SUB + 24
    width = max(132.0, inner + 32, down_slots)
    if ntype == "decision":
        width = max(216.0, inner * 1.9, down_slots * 1.3)
        height = max(96.0, height * 1.9)
    if ntype == "database":
        height += 14
    if ntype == "queue":
        width += 16
    return {"w": snap(width + 2), "h": snap(height + 2), "lines": lines, "sub": sub, "attrs": []}


def draw_node(c: Canvas, node: dict, m: dict, x: float, y: float) -> None:
    t = c.t
    w, h = m["w"], m["h"]
    ntype = node.get("type", "service")
    fill, stroke, width, dash = t["node"], t["rule"], 1, None
    ink = t["ink"]
    if ntype == "external":
        fill, stroke = t["external"], t["muted"]
    if node.get("focus"):
        fill, stroke, width = t["accent_tint"], t["accent"], 1.5
    if ntype in ("start", "end"):
        fill, stroke, ink = t["ink"], t["ink"], t["paper"]
    box = (x, y, w, h)
    c.nodes.append({"id": node["id"], "x": x, "y": y, "w": w, "h": h, "group": node.get("group")})

    if ntype == "decision":
        points = f"{x + w / 2:g},{y:g} {x + w:g},{y + h / 2:g} {x + w / 2:g},{y + h:g} {x:g},{y + h / 2:g}"
        extra = f' stroke-dasharray="{dash}"' if dash else ""
        c.layers["node"].append(f'<polygon points="{points}" fill="{fill}" stroke="{stroke}" '
                                f'stroke-width="{width}"{extra}/>')
    elif ntype == "database":
        rim = 7
        c.path(f"M{x:g} {y + rim:g} A{w / 2:g} {rim} 0 0 1 {x + w:g} {y + rim:g} L{x + w:g} {y + h - rim:g} "
               f"A{w / 2:g} {rim} 0 0 1 {x:g} {y + h - rim:g} Z", stroke=stroke, width=width, fill=fill,
               dash=dash, layer="node")
        c.path(f"M{x:g} {y + rim:g} A{w / 2:g} {rim} 0 0 0 {x + w:g} {y + rim:g}", stroke=stroke, width=width,
               layer="node")
    elif ntype == "entity":
        c.rect(x, y, w, h, fill=fill, stroke=stroke, width=width, dash=dash)
        c.path(f"M{x:g} {y + 32:g} H{x + w:g}", stroke=stroke, layer="node")
        c.text(m["lines"], x + 14, y + 22, FS_NODE, weight=600, fill=ink, owner=node["id"], box=box, kind="node")
        for i, attr in enumerate(m["attrs"]):
            c.text(attr, x + 14, y + 52 + i * 20, FS_SUB, fill=t["muted"], owner=node["id"], box=box, kind="node")
        return
    else:
        rx = h / 2 if ntype in ("actor", "start", "end") else 14 if ntype == "state" else 6
        c.rect(x, y, w, h, rx=rx, fill=fill, stroke=stroke, width=width, dash=dash)
        if ntype == "queue":
            for off in (10, 18):
                c.path(f"M{x + w - off:g} {y:g} V{y + h:g}", stroke=stroke, layer="node")

    shift = -8 if ntype == "queue" else 3 if ntype == "database" else 0
    total = len(m["lines"]) * LINE_NODE + len(m["sub"]) * LINE_SUB
    base = y + (h - total) / 2 + 14 + shift * (ntype == "database")
    cx = x + w / 2 + (shift if ntype == "queue" else 0)
    c.text(m["lines"], cx, base, FS_NODE, anchor="middle", weight=600, fill=ink, owner=node["id"], box=box,
           kind="node", line_h=LINE_NODE)
    if m["sub"]:
        c.text(m["sub"], cx, base + len(m["lines"]) * LINE_NODE - 1, FS_SUB, anchor="middle",
               fill=ink if ntype in ("start", "end") else t["muted"], owner=node["id"], box=box, kind="node",
               line_h=LINE_SUB)


# --- Układ warstwowy (architektura, procesy, stany, ER, swimlane...) ---------

def _ranks(nodes, conns):
    ids = [n["id"] for n in nodes]
    out = {i: [] for i in ids}
    for conn in conns:
        out[conn["from"]].append(conn)
    state, reversed_conns = {}, set()

    def visit(nid):
        state[nid] = 1
        for conn in out[nid]:
            if state.get(conn["to"]) == 1:
                reversed_conns.add(id(conn))
            elif conn["to"] not in state:
                visit(conn["to"])
        state[nid] = 2

    incoming = {c["to"] for c in conns}
    for nid in [i for i in ids if i not in incoming] + ids:
        if nid not in state:
            visit(nid)
    pairs = [((c["to"], c["from"]) if id(c) in reversed_conns else (c["from"], c["to"]), c) for c in conns]
    rank = {i: 0 for i in ids}
    for _ in ids:
        changed = False
        for (a, b), _conn in pairs:
            if rank[b] < rank[a] + 1:
                rank[b] = rank[a] + 1
                changed = True
        if not changed:
            break
    return rank, pairs, reversed_conns


def layout_layered(c: Canvas, model: dict, node_gap: int) -> None:
    nodes = model["nodes"]
    conns = model.get("connections") or []
    by_id = {n["id"]: n for n in nodes}
    rank, pairs, reversed_conns = _ranks(nodes, conns)
    swimlane = model["type"] == "swimlane"
    band_key = "lane" if swimlane else "group"
    declared = [g["id"] for g in model.get("lanes" if swimlane else "groups") or []]
    bands = ([None] if any(not n.get(band_key) for n in nodes) else []) + declared
    column_of = {b: b for b in bands}
    if not swimlane:
        # Grupy z rozłącznych warstw (np. warstwy aplikacji) układamy jedna pod drugą.
        columns: list[list[tuple[int, int]]] = []
        for band in bands:
            ranks = [rank[n["id"]] for n in nodes if n.get(band_key) == band]
            if not ranks:
                column_of[band] = 0
                continue
            span = (min(ranks), max(ranks))
            for index, used in enumerate(columns):
                if all(span[1] < lo or span[0] > hi for lo, hi in used):
                    used.append(span)
                    column_of[band] = index
                    break
            else:
                columns.append([span])
                column_of[band] = len(columns) - 1
        bands = list(range(max(len(columns), 1)))

    # Wierzchołki: rzeczywiste węzły + punkty pośrednie dla długich krawędzi.
    verts = {n["id"]: {"id": n["id"], "rank": rank[n["id"]], "band": column_of[n.get(band_key)], "dummy": False}
             for n in nodes}
    chains = []
    for (a, b), conn in pairs:
        chain = [a]
        for r in range(rank[a] + 1, rank[b]):
            vid = f"~{len(verts)}"
            verts[vid] = {"id": vid, "rank": r, "band": column_of[by_id[a].get(band_key)], "dummy": True}
            chain.append(vid)
        chain.append(b)
        chains.append({"chain": chain, "conn": conn, "rev": id(conn) in reversed_conns})

    label_lines = {}
    for ch in chains:
        if ch["conn"].get("label"):
            label_lines[id(ch)] = wrap(ch["conn"]["label"], FS_EDGE, EDGE_LABEL_W)

    down, up = {v: [] for v in verts}, {v: [] for v in verts}
    for ch in chains:
        for a, b in zip(ch["chain"], ch["chain"][1:]):
            down[a].append((ch, b))
            up[b].append((ch, a))

    def slot_width(vid):
        widths = [block_width(label_lines[id(ch)], FS_EDGE) for ch, _ in down[vid]
                  if id(ch) in label_lines and ch["chain"][0] == vid]
        return max(widths, default=0) + 22 if widths else 0

    for vid, v in verts.items():
        if v["dummy"]:
            v.update(w=16, h=0, m=None)
        else:
            n_down = len(down[vid])
            need = slot_width(vid) * n_down if n_down > 1 else 0
            need = max(need, 28 * max(n_down, len(up[vid])))
            m = measure_node(by_id[vid], need)
            v.update(w=m["w"], h=m["h"], m=m)

    # Kolejność w warstwach: minimalizacja przecięć metodą barycentryczną.
    max_rank = max(v["rank"] for v in verts.values())
    layers = [[] for _ in range(max_rank + 1)]
    for vid, v in verts.items():
        layers[v["rank"]].append(vid)
    band_index = {b: i for i, b in enumerate(bands)}

    def crossings(order):
        pos = {v: i for layer in order for i, v in enumerate(layer)}
        total = 0
        for layer in order[:-1]:
            edges = [(pos[a], pos[b]) for a in layer for _, b in down[a]]
            total += sum(1 for i, e in enumerate(edges) for f in edges[i + 1:]
                         if (e[0] - f[0]) * (e[1] - f[1]) < 0)
        return total

    best, best_cross = [list(l) for l in layers], crossings(layers)
    for sweep in range(12):
        rng = range(1, len(layers)) if sweep % 2 == 0 else range(len(layers) - 2, -1, -1)
        neighbours = up if sweep % 2 == 0 else down
        for r in rng:
            ref = {v: i for i, v in enumerate(layers[r - 1 if sweep % 2 == 0 else r + 1])}
            current = {v: i for i, v in enumerate(layers[r])}

            def key(v):
                near = [ref[o] for _, o in neighbours[v] if o in ref]
                return band_index[verts[v]["band"]], statistics.mean(near) if near else current[v]
            layers[r].sort(key=key)
        score = crossings(layers)
        if score < best_cross:
            best, best_cross = [list(l) for l in layers], score
    layers = best

    # Współrzędne poziome: pasy (grupy/role), a w pasie wyrównanie do sąsiadów.
    pad = 20 if len(bands) > 1 or declared else 0
    band_gap = 28 if declared else 0
    x_cursor, intervals = 0.0, {}
    for band in bands:
        width = 0.0
        for layer in layers:
            members = [verts[v] for v in layer if verts[v]["band"] == band]
            width = max(width, sum(m["w"] for m in members) + node_gap * max(len(members) - 1, 0))
        if swimlane:
            lane = next(l for l in model["lanes"] if l["id"] == band)
            width = max(width, text_width(lane["label"], FS_SUB, True) + 8)
        intervals[band] = (x_cursor + pad, x_cursor + pad + width)
        x_cursor += width + 2 * pad + band_gap
    total_w = x_cursor - band_gap

    for band, (lo, hi) in intervals.items():
        for layer in layers:
            members = [v for v in layer if verts[v]["band"] == band]
            used = sum(verts[v]["w"] for v in members) + node_gap * max(len(members) - 1, 0)
            cursor = lo + ((hi - lo) - used) / 2
            for v in members:
                verts[v]["cx"] = cursor + verts[v]["w"] / 2
                cursor += verts[v]["w"] + node_gap

    def settle(layer, band):
        lo, hi = intervals[band]
        members = [v for v in layer if verts[v]["band"] == band]
        edge = lo
        for v in members:
            half = verts[v]["w"] / 2
            verts[v]["cx"] = max(verts[v]["cx"], edge + half)
            edge = verts[v]["cx"] + half + node_gap
        edge = hi
        for v in reversed(members):
            half = verts[v]["w"] / 2
            verts[v]["cx"] = min(verts[v]["cx"], edge - half)
            edge = verts[v]["cx"] - half - node_gap

    for sweep in range(10):
        order = layers if sweep % 2 == 0 else list(reversed(layers))
        neighbours = up if sweep % 2 == 0 else down
        for layer in order:
            for v in layer:
                near = [verts[o]["cx"] for _, o in neighbours[v]]
                if near:
                    verts[v]["cx"] = statistics.median(near)
            for band in bands:
                settle(layer, band)
    for v in verts.values():
        v["cx"] = snap(v["cx"])
        v["x"] = v["cx"] - v["w"] / 2
    for layer in layers:
        for band in bands:
            settle(layer, band)
    for v in verts.values():
        v["x"] = v["cx"] - v["w"] / 2

    # Porty krawędzi.
    ports_down, ports_up = {}, {}
    for vid, v in verts.items():
        out = sorted(down[vid], key=lambda item: verts[item[1]]["cx"])
        slot = slot_width(vid)
        for i, (ch, other) in enumerate(out):
            if len(out) == 1:
                x = v["cx"]
            elif slot:
                start = v["cx"] - slot * len(out) / 2
                x = start + slot * i + 8
            else:
                x = v["x"] + v["w"] * (i + 1) / (len(out) + 1)
            ports_down[(id(ch), vid)] = snap(x)
        inc = sorted(up[vid], key=lambda item: verts[item[1]]["cx"])
        for i, (ch, other) in enumerate(inc):
            if len(inc) == 1:
                x = v["cx"]
                source_x = ports_down[(id(ch), other)] if (id(ch), other) in ports_down else None
                if source_x is None:
                    source_x = verts[other]["cx"]
                if not v["dummy"] and v["x"] + 16 <= source_x <= v["x"] + v["w"] - 16:
                    x = source_x
            else:
                x = v["x"] + v["w"] * (i + 1) / (len(inc) + 1)
            ports_up[(id(ch), vid)] = snap(x)
    # Porty górne zależą od dolnych z poprzedniej warstwy: drugi przebieg po ustaleniu wszystkich.
    for vid, v in verts.items():
        if len(up[vid]) == 1 and not v["dummy"]:
            ch, other = up[vid][0]
            source_x = ports_down[(id(ch), other)]
            if v["x"] + 16 <= source_x <= v["x"] + v["w"] - 16:
                ports_up[(id(ch), vid)] = source_x

    # Tory poziome w przerwach między warstwami.
    gaps = []
    for r in range(max_rank):
        spans = []
        label_h = 0
        for a in layers[r]:
            for ch, b in down[a]:
                x1, x2 = ports_down[(id(ch), a)], ports_up[(id(ch), b)]
                if abs(x1 - x2) >= 2:
                    spans.append((min(x1, x2), max(x1, x2), id(ch), a))
                if id(ch) in label_lines and ch["chain"][0] == a:
                    label_h = max(label_h, len(label_lines[id(ch)]) * LINE_EDGE + 6)
        tracks, assigned = [], {}
        for lo, hi, cid, a in sorted(spans):
            for i, end in enumerate(tracks):
                if end + 14 < lo:
                    tracks[i] = hi
                    assigned[(cid, a)] = i
                    break
            else:
                tracks.append(hi)
                assigned[(cid, a)] = len(tracks) - 1
        gaps.append({"label_h": label_h, "tracks": len(tracks), "assigned": assigned})

    # Współrzędne pionowe.
    has_groups = bool(model.get("groups"))
    header = 44 if swimlane else 32 if has_groups else 0
    y = header
    rank_y, rank_h = {}, {}
    for r, layer in enumerate(layers):
        height = max(verts[v]["h"] for v in layer)
        rank_y[r], rank_h[r] = y, height
        for v in layer:
            verts[v]["y"] = y + (height - verts[v]["h"]) / 2
        if r < max_rank:
            gap = gaps[r]
            gap["top"] = y + height + (18 if has_groups else 8)
            gap["track_y"] = gap["top"] + gap["label_h"] + 8
            y = gap["track_y"] + gap["tracks"] * 12 + (44 if has_groups else 22)
        else:
            y += height
    content_h = y + (20 if has_groups or swimlane else 0)

    # Tła: role (swimlane) i grupy.
    if swimlane:
        for i, band in enumerate(bands):
            lo, hi = intervals[band]
            lane = next(l for l in model["lanes"] if l["id"] == band)
            c.rect(lo - pad, 0, hi - lo + 2 * pad, content_h, rx=4, fill=c.t["paper2"] if i % 2 == 0 else c.t["paper"],
                   stroke=c.t["rule"], layer="back")
            c.text(lane["label"], (lo + hi) / 2, 26, FS_SUB, anchor="middle", weight=700, fill=c.t["muted"],
                   kind="group", layer="back")
    for group in model.get("groups") or []:
        members = [verts[n["id"]] for n in nodes if n.get("group") == group["id"]]
        if not members:
            continue
        x0 = min(m["x"] for m in members) - 16
        x1 = max(m["x"] + m["w"] for m in members) + 16
        y0 = min(m["y"] for m in members) - 30
        y1 = max(m["y"] + m["h"] for m in members) + 14
        c.rect(x0, y0, x1 - x0, y1 - y0, rx=8, fill=c.t["paper2"], stroke=c.t["rule"], layer="group")
        c.text(group["label"], x0 + 12, y0 + 19, FS_SUB, weight=700, fill=c.t["muted"], kind="group", layer="group")
        c.groups.append({"id": group["id"], "x": x0, "y": y0, "w": x1 - x0, "h": y1 - y0})

    # Krawędzie.
    def boundary(v, x, bottom):
        if v["dummy"]:
            return v["y"]
        node = by_id[v["id"]]
        if node.get("type") == "decision":
            ratio = abs(x - v["cx"]) / (v["w"] / 2)
            half = v["h"] / 2 * (1 - ratio)
            mid = v["y"] + v["h"] / 2
            return mid + half if bottom else mid - half
        return v["y"] + v["h"] if bottom else v["y"]

    for ch in chains:
        conn = ch["conn"]
        points = []
        chain = ch["chain"]
        for a, b in zip(chain, chain[1:]):
            r = verts[a]["rank"]
            x1, x2 = ports_down[(id(ch), a)], ports_up[(id(ch), b)]
            if not points:
                points.append((x1, boundary(verts[a], x1, True)))
            if abs(x1 - x2) >= 2:
                track = gaps[r]["track_y"] + gaps[r]["assigned"][(id(ch), a)] * 12
                points += [(x1, track), (x2, track)]
            points.append((x2, boundary(verts[b], x2, False)))
        first, last = chain[0], chain[-1]
        if id(ch) in label_lines:
            lines = label_lines[id(ch)]
            x = ports_down[(id(ch), first)] + 7
            c.text(lines, x, gaps[verts[first]["rank"]]["top"] + 11, FS_EDGE, fill=c.t["muted"],
                   kind="edge", owner=conn.get("label"), line_h=LINE_EDGE)
        direction = conn.get("direction", "forward")
        end_arrow = direction in ("forward", "both")
        start_arrow = direction == "both"
        if ch["rev"]:
            points = list(reversed(points))
            first, last = last, first
        c.edge(points, first, last, start_arrow=start_arrow, end_arrow=end_arrow,
               conn_id=f'{conn["from"]}>{conn["to"]}')

    for vid, v in verts.items():
        if not v["dummy"]:
            draw_node(c, by_id[vid], v["m"], v["x"], v["y"])

    c.width = max(total_w, max(v["x"] + v["w"] for v in verts.values()))
    c.height = content_h


# --- Sekwencja ---------------------------------------------------------------

def layout_sequence(c: Canvas, model: dict, _gap: int) -> None:
    t = c.t
    nodes = model["nodes"]
    measures = {n["id"]: measure_node({**n, "type": "service"}) for n in nodes}
    step = max(max(m["w"] for m in measures.values()) + 24, 176)
    if step * len(nodes) > MAX_WIDTH:
        step = max(MAX_WIDTH / len(nodes), 148)
    xs = {n["id"]: step * i + step / 2 for i, n in enumerate(nodes)}
    head_h = max(m["h"] for m in measures.values())
    y = head_h + 28
    rows = []
    for i, conn in enumerate(model.get("connections") or [], 1):
        a, b = xs[conn["from"]], xs[conn["to"]]
        span = abs(a - b) - 20 if conn["from"] != conn["to"] else step - 56
        lines = wrap(f'{i}. {conn.get("label", "")}'.strip(), FS_EDGE, max(span, 96))
        rows.append((conn, lines, y + len(lines) * LINE_EDGE))
        y += len(lines) * LINE_EDGE + (46 if conn["from"] == conn["to"] else 26)
    bottom = y + 8
    for node in nodes:
        m = {**measures[node["id"]], "w": min(measures[node["id"]]["w"], step - 16)}
        x = xs[node["id"]]
        c.path(f"M{x:g} {head_h:g} V{bottom:g}", stroke=t["rule"], layer="back")
        draw_node(c, node, m, x - m["w"] / 2, 0)
    for conn, lines, arrow_y in rows:
        a, b = xs[conn["from"]], xs[conn["to"]]
        direction = conn.get("direction", "forward")
        color = t["muted"] if conn.get("kind") == "reply" else t["line"]
        if conn["from"] == conn["to"]:
            pts = [(a, arrow_y), (a + 36, arrow_y), (a + 36, arrow_y + 22), (a + 4, arrow_y + 22)]
            tx, anchor = a + 8, "start"
            c.edge(pts, conn["from"], conn["to"], color=color)
        else:
            sign = 1 if b > a else -1
            pts = [(a + 3 * sign, arrow_y), (b - 3 * sign, arrow_y)]
            tx, anchor = (a + b) / 2, "middle"
            c.edge(pts, conn["from"], conn["to"], color=color, end_arrow=direction in ("forward", "both"),
                   start_arrow=direction == "both")
        width = block_width(lines, FS_EDGE)
        top = arrow_y - len(lines) * LINE_EDGE - 3
        left = tx - width / 2 if anchor == "middle" else tx
        c.rect(left - 4, top, width + 8, len(lines) * LINE_EDGE, rx=2, fill=t["paper"], stroke=t["paper"], layer="edge")
        c.text(lines, tx, top + 12, FS_EDGE, anchor=anchor, kind="edge", line_h=LINE_EDGE)
    c.width = step * len(nodes)
    c.height = bottom


# --- Oś czasu i ścieżka użytkownika -------------------------------------------

def layout_timeline(c: Canvas, model: dict, _gap: int) -> None:
    t = c.t
    nodes = model["nodes"]
    per_row, card_w, gap = 4, 184, 16
    y = 0
    numbered = model["type"] == "user-journey"
    for start in range(0, len(nodes), per_row):
        row = nodes[start:start + per_row]
        cards = []
        for node in row:
            lines = wrap(node["label"], FS_NODE, card_w - 24, True)
            sub = wrap(node["sublabel"], FS_SUB, card_w - 24) if node.get("sublabel") else []
            cards.append((lines, sub, len(lines) * LINE_NODE + len(sub) * LINE_SUB + 24))
        card_h = snap(max(h for *_, h in cards) + 2)
        axis = y + 34
        end = (len(row) - 1) * (card_w + gap) + card_w
        arrow = start + per_row >= len(nodes)
        c.path(f"M0 {axis:g} H{end:g}", stroke=t["line"], width=1.25,
               extra='marker-end="url(#arrow-line)"' if arrow else "", layer="back")
        for i, (node, (lines, sub, _)) in enumerate(zip(row, cards)):
            x = i * (card_w + gap)
            marker = str(node.get("date") or (f"Krok {start + i + 1}" if numbered else ""))
            color = t["accent"] if node.get("focus") else t["ink"]
            if marker:
                c.text(wrap(marker, FS_SUB, card_w), x, axis - 14, FS_SUB, weight=700, fill=color, kind="node")
            c.layers["node"].append(f'<circle cx="{x + 6:g}" cy="{axis:g}" r="5" fill="{color}"/>')
            m = {"w": card_w, "h": card_h, "lines": lines, "sub": sub, "attrs": []}
            draw_node(c, {**node, "type": "step"}, m, x, axis + 16)
        y = axis + 16 + card_h + 24
    c.width = min(len(nodes), per_row) * (card_w + gap) - gap
    c.height = y - 24


# --- Macierze: śledzenie wymagań i uprawnienia ---------------------------------

def layout_matrix(c: Canvas, model: dict, _gap: int) -> None:
    t = c.t
    rows = [n for n in model["nodes"] if n.get("axis") == "row"]
    cols = [n for n in model["nodes"] if n.get("axis") == "column"]
    cells = {(x["from"], x["to"]): x for x in model.get("connections") or []}
    head_w = min(max([text_width(r["label"], FS_SUB, True) for r in rows] + [120]) + 24, 240)
    col_w = max(min((MAX_WIDTH - 40 - head_w) / max(len(cols), 1), 132), 72)
    col_lines = [wrap(n["label"], FS_SUB, col_w - 12, True) for n in cols]
    head_h = max(len(l) for l in col_lines) * LINE_SUB + 20
    for i, (col, lines) in enumerate(zip(cols, col_lines)):
        x = head_w + i * col_w
        c.rect(x, 0, col_w, head_h, rx=0, fill=t["paper2"], stroke=t["rule"])
        box = (x, 0, col_w, head_h)
        c.text(lines, x + col_w / 2, 22, FS_SUB, anchor="middle", weight=700, owner=col["id"], box=box, kind="node", line_h=LINE_SUB)
    y = head_h
    for row in rows:
        lines = wrap(row["label"], FS_SUB, head_w - 20, True)
        row_h = max(36, len(lines) * LINE_SUB + 16)
        for col in cols:
            cell = cells.get((row["id"], col["id"])) or cells.get((col["id"], row["id"]))
            row_h = max(row_h, len(wrap(str((cell or {}).get("label", "")), FS_SUB, col_w - 12)) * LINE_SUB + 16)
        box = (0, y, head_w, row_h)
        c.rect(0, y, head_w, row_h, rx=0, fill=t["paper2"], stroke=t["rule"])
        c.text(lines, 10, y + 21, FS_SUB, weight=700, owner=row["id"], box=box, kind="node", line_h=LINE_SUB)
        for i, col in enumerate(cols):
            x = head_w + i * col_w
            cell = cells.get((row["id"], col["id"])) or cells.get((col["id"], row["id"]))
            c.rect(x, y, col_w, row_h, rx=0, fill=t["node"], stroke=t["rule"])
            if cell:  # Pusta komórka nie stwierdza braku relacji ani uprawnienia.
                cell_lines = wrap(str(cell.get("label") or "●"), FS_SUB, col_w - 12)
                box = (x, y, col_w, row_h)
                c.text(cell_lines, x + col_w / 2, y + 21, FS_SUB, anchor="middle", fill=t["ink"],
                       owner=f'{row["id"]}:{col["id"]}', box=box, kind="node", line_h=LINE_SUB)
        y += row_h
    c.width = head_w + col_w * len(cols)
    c.height = y


# --- Makieta ekranu --------------------------------------------------------------
# Szkic układu, nie projekt graficzny: szare ramki, prawdziwe etykiety, bez danych przykładowych.
# Elementy nowe i zmienione mają kolor akcentu i plakietkę z ID wymagania.

MOCK_W, MOCK_PAD, MOCK_BAR, CONTROL_H, FS_BADGE = 640, 20, 36, 32, 11
MOBILE_W, MOBILE_STATUS = 380, 26  # szkic aplikacji mobilnej: szerokość ekranu telefonu i pasek stanu


def _control_radius(style: dict, default: float) -> float:
    """Zaokrąglenie pól i przycisków: z aplikacji, a bez niego nie większe niż zaokrąglenie kart."""
    if style.get("control_radius") is not None:
        return style["control_radius"]
    return min(default, style["radius"]) if style.get("radius") is not None else default


def _strike(c: Canvas, box: dict, color: str, width: float = 1.5) -> None:
    """Przekreślenie elementu, który po zmianie znika z ekranu."""
    c.path(f"M{box['x']:g} {box['y'] + box['h']:g} L{box['x'] + box['w']:g} {box['y']:g}", stroke=color, width=width,
           layer="text")


def _mock_control(c: Canvas, node: dict, x: float, y: float, w: float, model: dict | None = None) -> float:
    """Rysuje jeden element makiety w komórce (x, y, w) i zwraca jej wysokość."""
    t = c.t
    marked = node.get("status", "existing") != "existing"
    removed = node.get("status") == "removed"
    fill, stroke, width = (t["accent_tint"], t["accent"], 2) if marked else (t["node"], t["rule"], 1)
    if removed:
        fill = t["paper2"]
    ctype = node.get("type", "text-field")
    style = ((model or {}).get("screen") or {}).get("style") or {}
    radius = _control_radius(style, 4)
    caption = f'{node["label"]} *' if node.get("required") else node["label"]
    label = wrap(caption, FS_SUB, w, True)
    label_h = len(label) * LINE_SUB
    if ctype in ("text-field", "select", "date") and node.get("hint"):
        # Etykieta jako podpowiedź w polu (Android: android:hint), z ikoną z zasobów aplikacji.
        field = style.get("field") or (fill if marked else t["node"])
        c.rect(x, y, w, CONTROL_H + 6, rx=radius, fill=field, stroke=stroke, width=width)
        c.nodes.append({"id": node["id"], "x": x, "y": y, "w": w, "h": CONTROL_H + 6, "group": node.get("group")})
        icon = control_icon(model or {}, node)
        tx = x + 10
        if icon is not None:
            data = base64.b64encode(icon.read_bytes()).decode("ascii")
            size = CONTROL_H - 6
            if node.get("icon_fill"):  # tło ikony z kodu (np. kolorowy kwadrat pod białą ikoną)
                c.rect(x, y, CONTROL_H + 6, CONTROL_H + 6, rx=4, fill=node["icon_fill"], stroke=node["icon_fill"],
                       layer="text")
                size = CONTROL_H - 6
            c.raw(f'<image href="data:image/png;base64,{data}" x="{x + 6:g}" y="{y + 6:g}" width="{size}" '
                  f'height="{size}" preserveAspectRatio="xMidYMid meet"/>', layer="text")
            tx = x + CONTROL_H + 16
        hint = c.one_line(caption, FS_SUB, w - (tx - x) - 8, True)
        box = (x, y, w, CONTROL_H + 6 + 22 * marked)
        c.text(hint, tx, y + (CONTROL_H + 6) / 2 + 4, FS_SUB, fill=t["muted"], owner=node["id"], box=box,
               kind="node")
        body_bottom = y + CONTROL_H + 6
    elif ctype == "image":
        # Grafika z zasobów aplikacji (np. flaga, logo) z podpisem; bez pliku: ramka z nazwą.
        path = node_image(model or {}, node)
        img_h = int(node.get("height") or 44)
        if path is not None:
            iw, ih = image_size(path)
            img_w = min(w, iw * img_h / ih)
            if node.get("align") == "center":  # np. logo wyśrodkowane na ekranie
                x += (w - img_w) / 2
                w = img_w
            data = base64.b64encode(path.read_bytes()).decode("ascii")
            c.raw(f'<image href="data:image/png;base64,{data}" x="{x:g}" y="{y:g}" width="{img_w:g}" '
                  f'height="{img_h:g}" preserveAspectRatio="xMinYMid meet"/>', layer="text")
        else:
            img_w = w
            c.rect(x, y, w, img_h, rx=4, fill=t["paper2"], stroke=t["rule"], width=1, dash="5 4")
        if marked:
            c.rect(x - 4, y - 4, img_w + 8, img_h + 8, rx=6, fill="none", stroke=stroke, width=width)
        # show_label: false - grafika bez podpisu (np. logo); 'label' zostaje w tekście alternatywnym.
        lines = wrap(node["label"], FS_SUB, max(img_w, 60), True) if node.get("show_label", True) else []
        box = (x, y, w, img_h + 6 + len(lines) * LINE_SUB + 22 * marked)
        if lines:
            c.text(lines, x, y + img_h + 18, FS_SUB, fill=t["muted"], owner=node["id"], box=box, kind="node",
                   line_h=LINE_SUB)
        c.nodes.append({"id": node["id"], "x": x, "y": y, "w": img_w, "h": img_h, "group": node.get("group")})
        body_bottom = y + img_h + 6 + len(lines) * LINE_SUB
    elif ctype in ("checkbox", "radio"):
        lines = wrap(caption, FS_SUB, w - 26, True)
        height = max(20, len(lines) * LINE_SUB + 4)
        box = (x, y, w, height + 22 * marked)
        c.rect(x, y + 2, 16, 16, rx=8 if ctype == "radio" else min(radius, 3), fill=fill, stroke=stroke, width=width)
        c.nodes.append({"id": node["id"], "x": x, "y": y + 2, "w": 16, "h": 16, "group": node.get("group")})
        c.text(lines, x + 26, y + 15, FS_SUB, weight=600, owner=node["id"], box=box, kind="node", line_h=LINE_SUB)
        body_bottom = y + height
    elif ctype == "label":
        height = label_h
        box = (x, y, w, height + 22 * marked)
        c.text(label, x, y + 12, FS_SUB, fill=t["muted"], owner=node["id"], box=box, kind="node", line_h=LINE_SUB)
        c.nodes.append({"id": node["id"], "x": x, "y": y, "w": w, "h": height, "group": node.get("group")})
        body_bottom = y + height
    elif ctype == "button":
        lines = wrap(node["label"], FS_SUB, w - 24, True)
        # stretch: przycisk na całą szerokość (np. „Zaloguj” w aplikacji mobilnej).
        bw = w if node.get("stretch") else min(w, block_width(lines, FS_SUB, True) + 32)
        bh = max(CONTROL_H, len(lines) * LINE_SUB + 14)
        box = (x, y, w, bh + 22 * marked)
        # Kolor przycisku głównego z kodu aplikacji (screen.style.primary), gdy jest podany.
        primary = style.get("primary") if node.get("variant") == "primary" and not removed else None
        c.rect(x, y, bw, bh, rx=_control_radius(style, 6), fill=primary or (fill if marked else t["paper2"]),
               stroke=stroke if marked else primary or stroke, width=width)
        c.nodes.append({"id": node["id"], "x": x, "y": y, "w": bw, "h": bh, "group": node.get("group")})
        c.text(lines, x + bw / 2, y + (bh - len(lines) * LINE_SUB) / 2 + 12, FS_SUB, anchor="middle", weight=600,
               fill=(style.get("on_primary") or "#FFFFFF") if primary else None, owner=node["id"], box=(x, y, bw, bh), kind="node",
               line_h=LINE_SUB)
        body_bottom = y + bh
    else:
        top = y + label_h + 6
        if ctype == "table":
            columns = [str(a) for a in node.get("attributes") or []]
            col_w = w / len(columns)
            heads = [wrap(col, FS_SUB, col_w - 12, True) for col in columns]
            head_h = max(len(h) for h in heads) * LINE_SUB + 12
            control_h = head_h + 2 * 24
        else:
            control_h = 3 * CONTROL_H if ctype == "textarea" else CONTROL_H
        box = (x, y, w, label_h + 6 + control_h + 22 * marked)
        c.text(label, x, y + 12, FS_SUB, weight=style.get("label_weight", 600), fill=style.get("label_ink"),
               owner=node["id"], box=box, kind="node", line_h=LINE_SUB)
        c.rect(x, top, w, control_h, rx=radius, fill=fill, stroke=stroke, width=width)
        c.nodes.append({"id": node["id"], "x": x, "y": top, "w": w, "h": control_h, "group": node.get("group")})
        if ctype == "select":
            c.path(f"M{x + w - 24:g} {top + 13:g} l5 6 l5 -6", stroke=t["muted"], width=1.5, layer="text")
        elif ctype == "date":
            c.rect(x + w - 26, top + 9, 14, 14, rx=2, fill="none", stroke=t["muted"], layer="text")
            c.path(f"M{x + w - 26:g} {top + 14:g} H{x + w - 12:g}", stroke=t["muted"], layer="text")
        elif ctype == "table":
            c.path(f"M{x:g} {top + head_h:g} H{x + w:g}", stroke=stroke, layer="text")
            c.path(f"M{x:g} {top + head_h + 24:g} H{x + w:g}", stroke=t["rule"], layer="text")
            for i, head in enumerate(heads):
                cx = x + i * col_w
                if i:
                    c.path(f"M{cx:g} {top:g} V{top + control_h:g}", stroke=t["rule"], layer="text")
                c.text(head, cx + 6, top + 18, FS_SUB, weight=600, fill=t["muted"], owner=node["id"],
                       box=(cx, top, col_w, head_h), kind="node", line_h=LINE_SUB)
        body_bottom = top + control_h
    if removed:
        _strike(c, c.nodes[-1], stroke)
    if marked and node.get("_shared_badge"):
        return body_bottom - y  # jedna wspólna plakietka pod sekcją (layout_screen_mockup)
    if marked:
        # W wąskiej komórce (np. pasek flag) plakietka łamie się na dwa wiersze.
        badge = wrap(mockup_badge(node), FS_BADGE, w, True)
        extra = (len(badge) - 1) * LINE_SUB
        # +1 px: pogrubiona pierwsza litera (np. „Z”) ma ujemny odstęp z lewej i wychodziła poza element.
        c.text(badge, x + 1, body_bottom + 16, FS_BADGE, weight=700, fill=t["accent"], owner=node["id"],
               box=(x, body_bottom, w, 22 + extra), kind="node", spacing="0.3", line_h=LINE_SUB)
        return body_bottom + 22 + extra - y
    return body_bottom - y


# --- Makieta na zrzucie ekranu -------------------------------------------------

SCREEN_STYLE = {           # domyślne wartości; model nadpisuje je w screen.style (kolory ze zrzutu)
    "page": "#F1F1F1", "card": "#FFFFFF", "card_head": "#F8F8F8", "border": "#DDDDDD", "ink": "#222222",
    "muted": "#666666", "primary": "#1F6FEB", "on_primary": "#FFFFFF", "placeholder": "#E2E2E2",
    "radius": 12, "font": None, "field": None, "font_size": 14, "label_size": 14, "label_weight": 600,
    "label_ink": None, "control_radius": None, "control_height": None,
}
SCREEN_HEAD = 48           # pasek z nazwą ekranu i dopiskiem o propozycji (px obrazu)
SCREEN_DISPLAY_W = 860     # szerokość rysunku w dokumencie; obraz zachowuje proporcje


def _screen_text(c: Canvas, style: dict, text, x, y, size, *, weight=400, fill=None, anchor="start",
                 owner=None, box=None, kind="node"):
    if box:  # margines na wysunięcia glifów (np. „T”, „j”) w czcionce przeglądarki
        box = (box[0] - 4, box[1] - 4, box[2] + 8, box[3] + 8)
    c.text(text, x, y, size, weight=weight, fill=fill or style["ink"], anchor=anchor, owner=owner, box=box,
           kind=kind, family=style["font"] or c.t["font"], line_h=round(size * 1.35))


def _chart_placeholder(c: Canvas, style: dict, chart: str, x: float, y: float, w: float, h: float) -> None:
    """Schemat wykresu bez danych: szare kształty, żadnych wartości ani etykiet."""
    fill = style["placeholder"]
    if chart == "bar":
        heights, slot = (0.55, 0.85, 0.4, 0.7, 0.3), w / 5
        c.path(f"M{x:g} {y + h:g} H{x + w:g}", stroke=style["border"], width=2, layer="node")
        for i, share in enumerate(heights):
            bh = (h - 8) * share
            c.rect(x + i * slot + slot * 0.2, y + h - bh, slot * 0.6, bh, rx=4, fill=fill, stroke=fill)
    elif chart == "hbar":
        widths, slot = (0.9, 0.65, 0.45, 0.3, 0.2), h / 5
        c.path(f"M{x:g} {y:g} V{y + h:g}", stroke=style["border"], width=2, layer="node")
        for i, share in enumerate(widths):
            c.rect(x, y + i * slot + slot * 0.2, (w - 8) * share, slot * 0.6, rx=4, fill=fill, stroke=fill)
    elif chart == "doughnut":
        r = min(w, h) / 2 - 6
        cx, cy = x + w / 2, y + h / 2
        c.raw(f'<circle cx="{cx:g}" cy="{cy:g}" r="{r * 0.78:g}" fill="none" stroke="{fill}" '
              f'stroke-width="{r * 0.44:g}"/>')


def _screen_panel(c: Canvas, style: dict, node: dict, x, y, w, h, *, modal: bool) -> None:
    radius = style["radius"]
    u = style["font_size"] / 14  # skala zrzutu: przy 2x okno ma dwa razy większy tytuł i odstępy
    shadow = 0.18 if modal else 0.06
    c.raw(f'<rect x="{x:g}" y="{y + (8 if modal else 2):g}" width="{w:g}" height="{h:g}" rx="{radius}" '
          f'fill="#000000" fill-opacity="{shadow}"/>')
    c.rect(x, y, w, h, rx=radius, fill=style["card"], stroke=style["border"])
    head_h = min(h, 60 * u)
    c.raw(f'<path d="M{x:g} {y + head_h:g} V{y + radius:g} Q{x:g} {y:g} {x + radius:g} {y:g} '
          f'H{x + w - radius:g} Q{x + w:g} {y:g} {x + w:g} {y + radius:g} V{y + head_h:g} Z" '
          f'fill="{style["card_head"]}"/>')
    if head_h < h:
        c.path(f"M{x:g} {y + head_h:g} H{x + w:g}", stroke=style["border"], layer="node")
    title = c.one_line(node["label"], round(17 * u), w - 80 * u, True)
    _screen_text(c, style, title, x + 22 * u, y + head_h / 2 + 6 * u, round(17 * u), weight=700, owner=node["id"],
                 box=(x, y, w, head_h))
    if modal:
        _screen_text(c, style, "×", x + w - 24 * u, y + head_h / 2 + 8 * u, round(24 * u), fill=style["muted"], anchor="middle",
                     owner=node["id"], box=(x, y, w, head_h))
    elif node.get("menu"):
        for i in (-6, 0, 6):
            c.raw(f'<circle cx="{x + w - 26 * u:g}" cy="{y + head_h / 2 + i * u:g}" r="{2.2 * u:g}" fill="{style["primary"]}"/>')
    chart = node.get("chart", "none")
    if chart != "none" and h - head_h > 60:
        _chart_placeholder(c, style, chart, x + 28, y + head_h + 24, w - 56, h - head_h - 48)


def _screen_table_column(c: Canvas, style: dict, node: dict, x, y, w, h) -> None:
    """Nowa kolumna w tabeli ze zrzutu: nagłówek i puste komórki w rytmie wierszy tabeli."""
    head, row = node["head"], node.get("row")
    size = node.get("font_size", style["font_size"])
    if not node.get("like"):  # z 'like' tło, linie i wiersze pochodzą z istniejącej kolumny (layout_screen_on_image)
        c.rect(x, y, w, h, rx=0, fill=style["card"], stroke=style["border"])
        c.rect(x, y, w, head, rx=0, fill=style["card_head"], stroke=style["border"])
    lines = wrap(node["label"], size, w - 12, node.get("weight", 700) >= 600)
    first = y + head / 2 + size * 0.35 - (len(lines) - 1) * round(size * 1.35) / 2
    middle = node.get("align") == "center"
    _screen_text(c, style, lines, x + w / 2 if middle else x + 8, first, size, weight=node.get("weight", 700),
                 fill=style.get("head_ink"), owner=node["id"], box=(x, y, w, head), anchor="middle" if middle else "start")
    if node.get("like"):
        return
    line = y + head + row
    while line < y + h - 1:
        c.path(f"M{x:g} {line:g} H{x + w:g}", stroke=style["border"], layer="text")
        line += row


def _screen_control(c: Canvas, style: dict, node: dict, x, y, w, h) -> None:
    ctype = node.get("type", "text-field")
    full = (x, w)
    radius = _control_radius(style, 8)
    line = max(1, round(style["font_size"] / 14))  # krawędź 1 px, a na zrzucie 2x 2 px
    caption = f'{node["label"]} *' if node.get("required") else node["label"]
    if node.get("status") == "removed":
        # Element zostaje widoczny na zrzucie, przygaszony i przekreślony.
        c.raw(f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" fill="{style["card"]}" fill-opacity="0.6"/>')
        _strike(c, {"x": x, "y": y, "w": w, "h": h}, c.t["accent"], 2)
    elif ctype == "table-column":
        _screen_table_column(c, style, node, x, y, w, h)
    elif ctype in CONTAINER_TYPES:
        _screen_panel(c, style, node, x, y, w, h, modal=ctype == "modal")
    elif ctype == "button":
        primary = node.get("variant", "primary") == "primary"
        fill = style["primary"] if primary else style["card"]
        size = style["font_size"]
        c.rect(x, y, w, h, rx=radius, fill=fill, stroke=style["primary"], width=line)
        _screen_text(c, style, c.one_line(node["label"], size, w - 12, True), x + w / 2, y + h / 2 + size * 0.35, size,
                     weight=600, fill=style["on_primary"] if primary else style["primary"], anchor="middle",
                     owner=node["id"], box=(x, y, w, h))
    elif ctype == "label":
        size = style["font_size"]
        lines = wrap(node["label"], size, w, node.get("weight", 400) >= 600)
        _screen_text(c, style, lines, x, y + size + 1, size, weight=node.get("weight", 400),
                     fill=style["muted"] if node.get("muted") else style["ink"], owner=node["id"], box=(x, y, w, h))
    elif ctype in ("checkbox", "radio"):
        size, side = style["font_size"], min(h, round(style["font_size"] * 1.15))
        lines = wrap(caption, size, w - side - 8)
        c.rect(x + 0.5, y + 0.5, side, side, rx=side / 2 if ctype == "radio" else min(radius, 3),
               fill=style["field"] or style["card"], stroke=style["border"], width=line)
        _screen_text(c, style, lines, x + side + 8, y + side / 2 + size * 0.35, size, owner=node["id"], box=(x, y, w, h))
    else:
        size, weight = style["label_size"], style["label_weight"]
        side_label = node.get("label_width")  # etykieta obok pola, jak w aplikacjach okienkowych
        _screen_text(c, style, c.one_line(caption, size, side_label or w, weight >= 600), x,
                     y + h / 2 + size * 0.35 if side_label else y + size + 1, size, weight=weight,
                     fill=style["label_ink"], owner=node["id"], box=(x, y, side_label or w, h))
        # Pole ma wysokość jak w aplikacji i przylega do dołu 'box', więc wyrównuje się z sąsiednimi polami.
        field_h = h if side_label else h - round(size * 1.35) - 5
        if side_label:
            x, w = x + side_label, w - side_label
        if style["control_height"] and ctype not in ("table", "textarea"):
            field_h = min(field_h, style["control_height"])
        top = y + h - field_h
        c.rect(x + 0.5, top + 0.5, w - 1, field_h - 1, rx=radius, fill=style["field"] or style["card"],
               stroke=style["border"], width=line)
        mid, unit = top + field_h / 2, size / 14
        if ctype == "table":
            columns, cell = [str(a) for a in node.get("attributes") or []], style["font_size"]
            col_w, head_h = w / len(columns), round(cell * 2.6)
            c.rect(x + 0.5, top + 0.5, w - 1, head_h, rx=radius, fill=style["card_head"], stroke=style["border"],
                   width=line)
            for i, column in enumerate(columns):
                if i:
                    c.path(f"M{x + i * col_w:g} {top:g} V{y + h:g}", stroke=style["border"], layer="text")
                _screen_text(c, style, c.one_line(column, cell, col_w - 16, True), x + i * col_w + 8,
                             top + head_h / 2 + cell * 0.35, cell, weight=600, fill=style.get("head_ink"),
                             owner=node["id"], box=(x + i * col_w, top, col_w, head_h))
        elif ctype == "select":
            c.path(f"M{x + w - 20 * unit:g} {mid - 2.5 * unit:g} l{5 * unit:g} {5 * unit:g} l{5 * unit:g} {-5 * unit:g}",
                   stroke=style["muted"], width=1.5 * unit, layer="text")
        elif ctype == "date":
            left, side = x + w - 22 * unit, 13 * unit
            c.rect(left, mid - side / 2, side, side, rx=2, fill="none", stroke=style["muted"], width=1.2 * unit, layer="text")
            c.path(f"M{left:g} {mid - side / 5:g} H{left + side:g} M{left + side * .3:g} {mid - side * .65:g} v{side * .3:g} "
                   f"M{left + side * .7:g} {mid - side * .65:g} v{side * .3:g}", stroke=style["muted"], width=1.2 * unit,
                   layer="text")
    c.nodes.append({"id": node["id"], "x": full[0], "y": y, "w": full[1], "h": h, "group": node.get("group"),
                    "container": ctype in CONTAINER_TYPES})


def frame_sides(marks: list[tuple], pad: float, clear: float) -> list[list[float]]:
    """Odstęp ramki od elementu (lewo, góra, prawo, dół); między sąsiednimi ramkami zostaje przerwa 'clear'."""
    sides = [[0.0 if node.get("type") == "table-column" else pad] * 4 for node, *_ in marks]
    for i, (_a, ax, ay, aw, ah) in enumerate(marks):
        for j, (_b, bx, by, bw, bh) in enumerate(marks):
            for near, far, distance, facing in (
                    (3, 1, by - ay - ah, ax < bx + bw and bx < ax + aw),   # j pod i
                    (2, 0, bx - ax - aw, ay < by + bh and by < ay + ah)):  # j po prawej stronie i
                if i != j and facing and 0 <= distance < 2 * pad + clear:
                    limit = max(0.0, (distance - clear) / 2)
                    sides[i][near] = min(sides[i][near], limit)
                    sides[j][far] = min(sides[j][far], limit)
    return sides


def layout_screen_on_image(c: Canvas, model: dict, _gap: int) -> None:
    """Makieta na zrzucie: wycinek prawdziwego ekranu i dorysowane nowe elementy w jego stylu."""
    t = c.t
    style = {**SCREEN_STYLE, **(model["screen"].get("style") or {})}
    (cx, cy, cw, ch), extend = screen_frame(model)
    image = screen_image(model)
    full_w, full_h = image_size(image)
    data = base64.b64encode(image.read_bytes()).decode("ascii")
    segments = screen_segments(model)
    ch = sum(s[2] for s in segments)
    k = max(1.0, cw / 1100)  # nagłówek i oznaczenia zachowują czytelność na szerokich zrzutach (np. 2x)
    head_size = round(17 * k)
    top = round(SCREEN_HEAD * k)
    c.rect(0, 0, cw, top + ch + extend, rx=0, fill=style["page"], stroke=style["page"], layer="back")
    c.rect(0, 0, cw, top, rx=0, fill=t["paper2"], stroke=t["rule"], layer="back")
    proposal_w = text_width(PROPOSAL_TEXT, head_size, True) + 20 * k if is_proposal(model) else 0
    baseline = top / 2 + head_size * 0.35
    c.text(c.one_line(model["screen"]["label"], head_size, cw - 40 * k - proposal_w, True), 20 * k, baseline, head_size,
           weight=600, kind="group")
    if is_proposal(model):
        c.text(PROPOSAL_TEXT, cw - 20 * k, baseline, head_size, weight=700, fill=t["accent"], anchor="end", kind="note")

    def piece(x, y, w, h, source: tuple) -> None:
        """Fragment zrzutu 'source' (piksele wycinka) narysowany w prostokącie x, y, w, h."""
        sx, sy, sw, sh = source
        c.raw(f'<svg x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" viewBox="{cx + sx:g} {cy + sy:g} {sw:g} {sh:g}" '
              f'preserveAspectRatio="none"><image href="data:image/png;base64,{data}" x="0" y="0" '
              f'width="{full_w}" height="{full_h}"/></svg>', layer="back")

    for source_y, target_y, height, inserted in segments:
        # Wstawione miejsce to powielony jeden wiersz pikseli: tło i krawędzie kart zostają ciągłe.
        piece(0, top + target_y, cw, height, (0, source_y + 0.25, cw, 0.5) if inserted else (0, source_y, cw, height))
    boxes = {n["id"]: n["box"] for n in model.get("nodes") or []}
    groups = table_column_groups(model)
    pixels = open_pixels(image) if groups else None
    for columns in groups:
        _x, y, _w, h = columns[0]["box"]
        table_x, table_w = columns[0]["table"]
        # Miejsce na kolumnę daje wolny obszar obok tabeli i puste pasy w niej; dopiero w ostateczności zwężenie.
        cuts = None if pixels is None else blank_cuts(
            columns, blank_runs(pixels, tuple(round(v) for v in (cx + table_x, cy + y, table_w, h))))
        parts, placed = table_layout(columns, cuts)
        boxes.update(placed)
        c.rect(table_x, y + top, table_w + table_grow(columns), h, rx=0, fill=style["card"], stroke=style["card"], layer="back")
        for number, (source_x, source_w, target_x, target_w) in enumerate(parts):
            # Zakładka 1 px pod następną część: bez niej przy skalowaniu widać szwy.
            lap = 1 if cuts is not None and number + 1 < len(parts) else 0
            piece(target_x, y + top, target_w + lap, h, (source_x, y, source_w + lap, h))
        for column in columns:
            if not column.get("like"):
                continue
            # Wygląd istniejącej kolumny: tło z jej lewego marginesu (bez tekstu) i prawa krawędź.
            (like_x, like_w), (x, _y, w, _h) = column["like"], placed[column["id"]]
            keep_y, keep_h = column.get("keep") or (y + h, 0)
            runs = [] if pixels is None or not keep_h else blank_runs(
                pixels, tuple(round(v) for v in (cx + like_x, cy + keep_y, like_w, keep_h)))
            start, width = max(runs, key=lambda r: r[1]) if runs else (0, like_w)
            split = start + width / 2  # środek pustego miejsca między tekstem a ikoną
            for band_y, band_h in ((y, keep_y - y), (keep_y, keep_h), (keep_y + keep_h, y + h - keep_y - keep_h)):
                if band_h > 0:
                    # Wąski wycinek ze środka piksela: szerszy wciąga przy skalowaniu skraj sąsiedniej litery.
                    clean = split if runs and band_y == keep_y else 1.5
                    piece(x, band_y + top, w, band_h, (like_x + clean - 0.05, band_y, 0.1, band_h))
                    piece(x + w - 2, band_y + top, 2, band_h, (like_x + like_w - 2, band_y, 2, band_h))
            if keep_h:
                # Wiersz przepisany (np. filtr): tekst przy lewej krawędzi, ikona przy prawej, podział w pustym miejscu.
                left = min(split, w)
                right = min(like_w - left, w - left)
                piece(x, keep_y + top, left, keep_h, (like_x, keep_y, left, keep_h))
                if right > 0:
                    piece(x + w - right, keep_y + top, right, keep_h, (like_x + like_w - right, keep_y, right, keep_h))
    if model["screen"].get("dim"):
        c.raw(f'<rect x="0" y="{top}" width="{cw}" height="{ch + extend}" fill="#000000" fill-opacity="0.45"/>',
              layer="back")
    for node in model.get("nodes") or []:
        x, y, w, h = boxes[node["id"]]
        _screen_control(c, style, node, x, y + top, w, h)
    marks = [(n, boxes[n["id"]][0], boxes[n["id"]][1] + top, *boxes[n["id"]][2:]) for n in marked_elements(model)]
    # Numer na ramce i legenda pod ekranem: opis zmiany nie zasłania sąsiednich elementów aplikacji.
    pad, dot, size = 5 * k, 10 * k, round(14 * k)
    legend_y = top + ch + extend + (14 * k if marks else 0)
    sides = frame_sides(marks, pad, 4 * k)
    for number, (node, x, y, w, h) in enumerate(marks, 1):
        # Kolumna tabeli styka się z sąsiednią: ramka biegnie po jej krawędzi, żeby nie zasłonić danych obok.
        gap = 0 if node.get("type") == "table-column" else pad
        left, above, right, below = sides[number - 1]
        c.rect(x - left, y - above, w + left + right, h + above + below, rx=_control_radius(style, 8) + gap if gap else 0, fill="none",
               stroke=t["accent"], width=round(2 * k, 1), dash=f"{6 * k:g} {4 * k:g}", layer="text")
        # Narożnik ramki, ale zawsze w całości na rysunku.
        spot_x, spot_y = min(x + w + right, cw - dot), max(y - (above if gap else dot), top + dot)
        lines = wrap(f"{mockup_badge(node)} · {str(node['label']).rstrip(': ')}", size, cw - 4 * dot)
        for cx_, cy_ in ((spot_x, spot_y), (dot, legend_y + dot)):
            c.raw(f'<circle cx="{cx_:g}" cy="{cy_:g}" r="{dot:g}" fill="{t["accent"]}" stroke="#FFFFFF" '
                  f'stroke-width="{1.5 * k:g}"/>', layer="text")
            c.text(str(number), cx_, cy_ + size * 0.32, round(12 * k), weight=700, fill="#FFFFFF", anchor="middle",
                   kind="badge")
        c.text(lines, 3 * dot, legend_y + dot + size * 0.35, size, kind="note")
        legend_y += max(2 * dot, len(lines) * round(size * 1.3)) + 8 * k
    c.width = cw
    c.height = legend_y
    # Wąskiego wycinka nie powiększamy ponad miarę: rozmyty zrzut wygląda gorzej niż mniejszy rysunek.
    c.display_width = min(SCREEN_DISPLAY_W, max(480, cw + 2 * MARGIN))
    # Kontener (karta, okno) zawiera inne elementy: nie sprawdzamy nachodzenia z jego zawartością.
    c.nodes = [n for n in c.nodes if not n["container"]]


def layout_screen_mockup(c: Canvas, model: dict, gap: int) -> None:
    if screen_image(model) is not None:
        layout_screen_on_image(c, model, gap)
        return
    paper = c.t
    mobile = screen_device(model) == "mobile"
    style = (model["screen"].get("style") or {})
    # Ekran w kolorach i czcionce aplikacji; oznaczenia zmian i tło rysunku zostają z motywu dokumentu.
    app = {"ink": style.get("ink"), "muted": style.get("muted"), "rule": style.get("border"),
           "node": style.get("field") or style.get("card"), "paper2": style.get("card_head"),
           "font": f"'{style['font']}', {paper['font']}" if style.get("font") else None}
    t = c.t = {**paper, **{key: value for key, value in app.items() if value}}
    mw = MOBILE_W if mobile else MOCK_W
    inner = mw - 2 * MOCK_PAD
    col_gap = max(16, gap // 2) if not mobile else 10
    label = c.one_line(model["screen"]["label"], FS_NODE, inner, True)
    if mobile:
        # Telefon: nazwa ekranu nad urządzeniem, pasek stanu, ekran w kolorze tła aplikacji.
        c.text(label, 0, 16, FS_NODE, weight=600, kind="group", fill=paper["ink"])
        frame_top = 30
        c.raw(f'<circle cx="{mw / 2:g}" cy="{frame_top + MOBILE_STATUS / 2:g}" r="4" fill="{t["ink"]}"/>',
              layer="back")
        y = frame_top + MOBILE_STATUS + 10
    else:
        c.rect(0, 0, mw, MOCK_BAR, rx=6, fill=t["paper2"], stroke=t["rule"], layer="back")
        c.text(label, MOCK_PAD, 23, FS_NODE, weight=600, kind="group")
        frame_top = 0
        y = MOCK_BAR + 12
    if is_proposal(model):
        c.text(PROPOSAL_TEXT, MOCK_PAD, y + 12, FS_SUB, weight=700, fill=t["accent"], kind="note")
        y += 24
    if screen_basis(model) == "code":
        c.text(CODE_SKETCH_TEXT, MOCK_PAD, y + 12, FS_SUB, weight=600, fill=t["muted"], kind="note")
        y += 24
    by_group: dict = {}
    for node in model["nodes"]:
        by_group.setdefault(node.get("group"), []).append(node)
    for group in model.get("groups") or []:
        nodes = by_group.get(group["id"], [])
        if not nodes:
            continue
        top = y + 8
        if str(group.get("label") or "").strip():
            c.text(c.one_line(group["label"], FS_SUB, inner, True), MOCK_PAD, top + 12, FS_SUB, weight=700,
                   fill=t["muted"], kind="group", spacing="0.4")
            c.path(f"M{MOCK_PAD:g} {top + 20:g} H{mw - MOCK_PAD:g}", stroke=t["rule"], layer="back")
            head = 32
        else:
            head = 8  # sekcja bez nazwy na ekranie (szkic z kodu): tylko odstęp
        cols = group.get("columns", 2)
        cell_w = (inner - (cols - 1) * col_gap) / cols
        row_y, col, row_h = top + head, 0, 0.0
        # Kilka elementów sekcji z tą samą zmianą (np. pasek flag): jedna plakietka pod sekcją.
        badges = {mockup_badge(n) for n in nodes if n.get("status", "existing") != "existing"}
        marked_count = sum(n.get("status", "existing") != "existing" for n in nodes)
        shared = next(iter(badges)) if len(badges) == 1 and marked_count > 1 else None
        nodes = [dict(n, _shared_badge=True) if shared and n.get("status", "existing") != "existing" else n
                 for n in nodes]
        for node in nodes:
            span = min(int(node.get("span") or (cols if node.get("type") == "table" else 1)), cols)
            if col + span > cols:
                row_y, col, row_h = row_y + row_h + 16, 0, 0.0
            x = MOCK_PAD + col * (cell_w + col_gap)
            height = _mock_control(c, node, x, row_y, cell_w * span + col_gap * (span - 1), model)
            row_h = max(row_h, height)
            col += span
        bottom = row_y + row_h
        if shared:
            c.text(shared, MOCK_PAD + 1, bottom + 18, FS_BADGE, weight=700, fill=t["accent"], kind="note",
                   spacing="0.3")
            bottom += 24
        c.groups.append({"id": group["id"], "x": MOCK_PAD, "y": top, "w": inner, "h": bottom - top})
        if style.get("card") and str(group.get("label") or "").strip():
            # Sekcja jako karta w kolorach aplikacji.
            c.layers["back"].insert(0, f'<rect x="{MOCK_PAD - 12}" y="{top - 6:g}" width="{inner + 24}" '
                                       f'height="{bottom - top + 18:g}" rx="{min(style.get("radius", 6), 12)}" '
                                       f'fill="{style["card"]}" stroke="{t["rule"]}" stroke-width="1"/>')
            bottom += 12
        y = bottom + 12
    c.t = paper
    c.width = mw
    page = style.get("page") or t["node"]
    if mobile:
        # Proporcje telefonu: ekran pionowy, co najmniej 1,7 jego szerokości (mniej pustego miejsca w dokumencie).
        c.height = max(y + MOCK_PAD + 24, frame_top + 1.7 * mw)
        c.path(f"M{mw / 2 - 50:g} {c.height - 14:g} H{mw / 2 + 50:g}", stroke=t["ink"], width=4, layer="text")
        # Obudowa telefonu: gruba ramka z zaokrąglonymi rogami wokół ekranu.
        c.layers["back"].insert(0, f'<rect x="0" y="{frame_top}" width="{mw}" height="{c.height - frame_top:g}" '
                                   f'rx="26" fill="{page}" stroke="{t["ink"]}" stroke-width="8"/>')
    else:
        c.height = y + MOCK_PAD - 12
        # Rama okna pod paskiem tytułu: rysowana na początku warstwy tła.
        c.layers["back"].insert(0, f'<rect x="0" y="0" width="{mw}" height="{c.height:g}" rx="6" '
                                   f'fill="{page}" stroke="{t["rule"]}" stroke-width="1"/>')


# --- Elementy wspólne ----------------------------------------------------------

def add_header_and_notes(c: Canvas, model: dict) -> None:
    t = c.t
    if t["name"] == "full-editorial":
        title = wrap(model["title"], 24, max(c.width, 420))
        height = 34 + len(title) * 30 + 12
        c.top = -height
        c.text(TYPE_LABELS[model["type"]].upper(), 0, -height + 14, 11, weight=700, fill=t["accent"], kind="group", spacing="1.4")
        c.text(title, 0, -height + 46, 24, family=t["heading"], kind="group", line_h=30)
        c.width = max(c.width, block_width(title, 24))
        c.path(f"M0 -10 H{c.width:g}", stroke=t["rule"], layer="back")
    y = c.height + 22
    for i, note in enumerate(model.get("annotations") or [], 1):
        lines = wrap(f'{i}) {note["text"]}', FS_SUB, max(c.width, 420))
        c.width = max(c.width, block_width(lines, FS_SUB))
        c.text(lines, 0, y, FS_SUB, fill=t["muted"], kind="note", line_h=LINE_SUB)
        y += len(lines) * LINE_SUB + 6
    c.height = y - 14 if y > c.height + 22 else c.height


def _segments(points):
    return list(zip(points, points[1:]))


def _hits(seg, box, inset=1.0) -> bool:
    (x1, y1), (x2, y2) = seg
    left, right = min(x1, x2), max(x1, x2)
    top, bottom = min(y1, y2), max(y1, y2)
    return (right > box["x"] + inset and left < box["x"] + box["w"] - inset
            and bottom > box["y"] + inset and top < box["y"] + box["h"] - inset)


def check_scene(c: Canvas, model: dict) -> list[str]:
    """Kontrola geometrii: nachodzenie, kadrowanie, kolizje linii i czytelność."""
    issues = list(c.issues)
    for text in c.texts:
        if UNCERTAIN_RE.search(text["text"]):
            issues.append(f"niepewna treść na obrazie: '{text['text']}'")
    width = c.width + 2 * MARGIN
    if width > MAX_WIDTH + 2 * MARGIN and not c.display_width:
        issues.append(f"diagram ma {width:.0f}px szerokości (limit {MAX_WIDTH + 2 * MARGIN}px): podziel go na przegląd i szczegóły")
    for i, a in enumerate(c.nodes):
        for b in c.nodes[i + 1:]:
            if a["x"] < b["x"] + b["w"] and b["x"] < a["x"] + a["w"] and a["y"] < b["y"] + b["h"] and b["y"] < a["y"] + a["h"]:
                issues.append(f"węzły nachodzą na siebie: {a['id']} i {b['id']}")
    for group in c.groups:
        for node in c.nodes:
            inside = node["x"] < group["x"] + group["w"] and group["x"] < node["x"] + node["w"] and node["y"] < group["y"] + group["h"] and group["y"] < node["y"] + node["h"]
            if inside and node.get("group") != group["id"]:
                issues.append(f"węzeł {node['id']} wchodzi w obszar grupy {group['id']}")
    for text in c.texts:
        if text["x"] < -MARGIN or text["x"] + text["w"] > c.width + MARGIN or text["y"] < c.top - MARGIN or text["y"] + text["h"] > c.height + MARGIN:
            issues.append(f"tekst poza kadrem: '{text['text']}'")
        if text["box"]:
            x, y, w, h = text["box"]
            if text["x"] < x - 0.5 or text["x"] + text["w"] > x + w + 0.5 or text["y"] < y - 0.5 or text["y"] + text["h"] > y + h + 0.5:
                issues.append(f"tekst wychodzi poza element: '{text['text']}'")
    labels = [t for t in c.texts if t["kind"] in ("edge", "group", "note")]
    for i, a in enumerate(labels):
        for b in c.texts:
            if a is b or (b in labels and c.texts.index(b) <= c.texts.index(a)):
                continue
            if a["x"] < b["x"] + b["w"] and b["x"] < a["x"] + a["w"] and a["y"] < b["y"] + b["h"] and b["y"] < a["y"] + a["h"]:
                issues.append(f"teksty nachodzą na siebie: '{a['text']}' i '{b['text']}'")
    if model["type"] not in SEQUENCE_TYPES:
        for edge in c.edges:
            for seg in _segments(edge["points"]):
                for node in c.nodes:
                    if node["id"] not in (edge["source"], edge["target"]) and _hits(seg, node):
                        issues.append(f"linia {edge['id']} przechodzi przez węzeł {node['id']}")
                for text in c.texts:
                    if text["kind"] == "edge" and _hits(seg, text, 0.5):
                        issues.append(f"linia {edge['id']} przecina etykietę '{text['text']}'")
    return sorted(set(issues))


LAYOUTS = (
    (LAYERED_TYPES, layout_layered), (SEQUENCE_TYPES, layout_sequence),
    (TIMELINE_TYPES, layout_timeline), (MATRIX_TYPES, layout_matrix),
    (MOCKUP_TYPES, layout_screen_mockup),
)


def render(model: dict, brand: dict | None = None) -> tuple[Canvas, list[str]]:
    """Renderuje diagram; przy kolizjach automatycznie rozluźnia układ."""
    layout = next(fn for types, fn in LAYOUTS if model["type"] in types)
    best = None
    for gap in LAYOUT_GAPS:
        canvas = Canvas(build_theme(model, brand))
        layout(canvas, model, gap)
        add_header_and_notes(canvas, model)
        issues = check_scene(canvas, model)
        if best is None or len(issues) < len(best[1]):
            best = (canvas, issues)
        if not issues:
            break
    return best


def html_page(model: dict, svg: str, theme: dict) -> str:
    return (
        '<!doctype html>\n<html lang="pl"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f'<title>{escape(str(model["id"]))} {escape(str(model["title"]))}</title>'
        f'<style>body{{margin:0;padding:24px;background:{theme["paper"]};color:{theme["ink"]};'
        f'font-family:{theme["font"]}}}figure{{margin:0 auto;max-width:960px}}'
        'svg{max-width:100%;height:auto;display:block}figcaption{margin-top:12px;font-size:14px;font-style:italic}'
        f'</style></head><body><figure>{svg}<figcaption>{escape(str(model["caption"]))}</figcaption></figure></body></html>\n'
    )


def brand_from_template(path: str | Path) -> dict:
    """Odczytuje kolor akcentu i czcionkę z motywu szablonu .docx (bez jego modyfikacji)."""
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        themes = [n for n in names if re.match(r"word/theme/theme\d*\.xml$", n)]
        xml = archive.read(themes[0]).decode("utf-8", "ignore") if themes else ""
        styles = archive.read("word/styles.xml").decode("utf-8", "ignore") if "word/styles.xml" in names else ""
    brand = {}
    accent = re.search(r"<a:accent1>\s*<a:srgbClr val=\"([0-9A-Fa-f]{6})\"", xml)
    if accent:
        brand["accent"] = f"#{accent.group(1)}"
    # Czcionka akapitu podstawowego ma pierwszeństwo przed czcionką motywu.
    normal = re.search(r"<w:style\b[^>]*w:styleId=\"Normal\"[^>]*>.*?</w:style>", styles, re.DOTALL)
    defaults = re.search(r"<w:docDefaults>.*?</w:docDefaults>", styles, re.DOTALL)
    theme_font = re.search(r"<a:minorFont>\s*<a:latin typeface=\"([^\"]+)\"", xml)
    for block in (normal, defaults):
        font = re.search(r"<w:rFonts\b[^>]*w:ascii=\"([^\"]+)\"", block.group(0)) if block else None
        if font:
            brand["font"] = font.group(1)
            break
    else:
        if theme_font:
            brand["font"] = theme_font.group(1)
    return brand


def base_name(model: dict) -> str:
    return f'{model["id"]}-{model["type"]}'


def changes_since_last(path: Path, model: dict, out: Path) -> list[str]:
    """Co zmieniło się w modelu od poprzedniego generowania (kopia modelu w katalogu wyjściowym)."""
    previous = out / f"{base_name(model)}.yaml"
    if not previous.exists() or previous.resolve() == path.resolve():
        return []
    try:
        old = load_model(previous)
        return [f"ZMIANA {c}" for c in model_changes(old, model)] + [f"UWAGA {n}" for n in old_names(old, model)]
    except (ModelError, OSError, UnicodeDecodeError, yaml.YAMLError):
        return ["UWAGA poprzedniego modelu nie da się odczytać: porównaj rysunki ręcznie"]


def generate(path: Path, out: Path, mode: str, brand: dict | None, changes: list[str] | None = None) -> list[str]:
    try:
        model = load_model(path)
    except ModelError as error:
        return error.errors
    errors = validate_model(model, mode)
    if errors:
        return errors
    canvas, issues = render(model, brand)
    if issues:
        return issues
    if changes is not None:
        changes += changes_since_last(path, model, out)
    out.mkdir(parents=True, exist_ok=True)
    svg = canvas.to_svg(model)
    name = base_name(model)
    (out / f"{name}.svg").write_text(svg, encoding="utf-8")
    (out / f"{name}.html").write_text(html_page(model, svg, canvas.t), encoding="utf-8")
    target = out / f"{name}.yaml"
    if path.resolve() != target.resolve():
        shutil.copyfile(path, target)
        image = screen_image(model)
        if image is not None and not Path(str(model["screen"]["image"])).is_absolute():
            # Kopia modelu leży w innym katalogu: ścieżka zrzutu musi wskazywać ten sam plik.
            relative = Path(os.path.relpath(image.resolve(), target.parent.resolve())).as_posix()
            text = target.read_text(encoding="utf-8")
            text = re.sub(r"(?m)^(\s*image:\s*).*$", lambda m: f'{m.group(1)}"{relative}"', text, count=1)
            target.write_text(text, encoding="utf-8")
        for node in model.get("nodes") or []:
            for key, source in (("file", node_image(model, node)), ("icon", control_icon(model, node))):
                if source is None or Path(str(node[key])).is_absolute():
                    continue
                # Grafiki kontrolek ('file', 'icon') też muszą wskazywać te same pliki z kopii modelu.
                relative = Path(os.path.relpath(source.resolve(), target.parent.resolve())).as_posix()
                text = target.read_text(encoding="utf-8")
                text = re.sub(rf"({key}:\s*)[\"']?{re.escape(str(node[key]))}[\"']?",
                              lambda m: f'{m.group(1)}"{relative}"', text, count=1)
                target.write_text(text, encoding="utf-8")
        if (model.get("screen") or {}).get("style_from"):
            source = Path(model["_dir"]) / str(model["screen"]["style_from"])
            if not Path(str(model["screen"]["style_from"])).is_absolute():
                relative = Path(os.path.relpath(source.resolve(), target.parent.resolve())).as_posix()
                text = target.read_text(encoding="utf-8")
                text = re.sub(r"(style_from:\s*)[\"']?" + re.escape(str(model["screen"]["style_from"])) + r"[\"']?",
                              lambda m: f'{m.group(1)}"{relative}"', text, count=1)
                target.write_text(text, encoding="utf-8")
    return []


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("models", nargs="+", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--mode", choices=("working", "final"), default="working")
    parser.add_argument("--brand-from", type=Path, help="szablon .docx, z którego pobrać kolor i czcionkę")
    args = parser.parse_args()
    brand = brand_from_template(args.brand_from) if args.brand_from else None
    failed, done = 0, []
    for path in args.models:
        changes: list[str] = []
        errors = generate(path, args.out, args.mode, brand, changes)
        if errors:
            failed += 1
            print(f"BŁĄD {path.name}:")
            for error in errors:
                print(f"  - {error}")
        else:
            print(f"OK {path.name}")
            for change in changes:
                print(f"  {change}")
            done.append(load_model(path))
    for warning in style_warnings(done) + [w for model in done for w in coverage_warnings(model)]:
        print(f"UWAGA {warning}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
