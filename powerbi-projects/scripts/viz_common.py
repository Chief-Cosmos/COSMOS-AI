"""Shared drawing helpers for the Power BI project assets (schema diagrams and dashboard previews)."""
from __future__ import annotations

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

# Palette
BG = "#0f1720"
CARD = "#1a2632"
EDGE = "#2c3e4f"
TXT = "#e8eef4"
MUTED = "#8ea4b8"
TEAL = "#2ec4b6"
AMBER = "#ffb703"
CORAL = "#ef476f"
BLUE = "#4aa3df"
LIGHT_BG = "#ffffff"
INK = "#1b2a38"

PROJECT_COLORS = [TEAL, BLUE, AMBER, CORAL, "#9b8cff", "#7bd389"]


def _new_fig(w=12, h=7.5):
    fig = plt.figure(figsize=(w, h), dpi=100)
    fig.patch.set_facecolor(BG)
    return fig


def draw_schema(tables, relationships, title, subtitle, out_path, note=None):
    """Draw an entity-relationship diagram.

    tables: list of dicts {name, x, y, cols, color} where x/y are the top-left of the box
            in a 0-100 x 0-100 coordinate system (y grows upward).
    relationships: list of (parent_table, child_table, label) tuples.
    """
    fig = _new_fig(13, 8.2)
    ax = fig.add_axes([0.02, 0.04, 0.96, 0.80])
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")

    fig.text(0.035, 0.945, title, color=TXT, fontsize=20, fontweight="bold")
    fig.text(0.035, 0.905, subtitle, color=MUTED, fontsize=11.5)
    if note:
        fig.text(0.035, 0.025, note, color=MUTED, fontsize=9.2)

    boxes = {}
    for t in tables:
        color = t.get("color", TEAL)
        cols = t["cols"]
        x, ytop, w = t["x"], t["y"], t.get("w", 24)
        head_h = 7.0
        row_h = 5.4
        body_h = max(row_h * len(cols) + 3.0, 10)
        ybot = ytop - head_h - body_h
        # shadow
        ax.add_patch(FancyBboxPatch((x + 0.7, ybot - 0.7), w, head_h + body_h,
                                    boxstyle="round,pad=0.2,rounding_size=1.2",
                                    linewidth=0, facecolor="#000000", alpha=0.25))
        # body
        ax.add_patch(FancyBboxPatch((x, ybot), w, head_h + body_h,
                                    boxstyle="round,pad=0.2,rounding_size=1.2",
                                    linewidth=1.4, edgecolor=color, facecolor=CARD))
        # header
        ax.add_patch(FancyBboxPatch((x, ytop - head_h), w, head_h,
                                    boxstyle="round,pad=0.2,rounding_size=1.2",
                                    linewidth=0, facecolor=color))
        ax.text(x + 1.6, ytop - head_h / 2 - 0.2, t["name"], color="#08131b",
                fontsize=11.5, fontweight="bold", va="center", ha="left")
        for i, c in enumerate(cols):
            cy = ytop - head_h - 3.1 - i * row_h
            is_key = c.startswith("*") or c.startswith("#")
            txt = c.lstrip("*#")
            ax.text(x + 1.6, cy, txt, color=(AMBER if is_key else TXT),
                    fontsize=9.3, va="center", ha="left",
                    fontweight=("bold" if is_key else "normal"))
        boxes[t["name"]] = (x, ybot, x + w, ytop)

    def anchor_point(box, side, frac=0.5):
        x0, y0, x1, y1 = box
        cx, cy = x0 + frac * (x1 - x0), y0 + frac * (y1 - y0)
        return {"left": (x0, cy), "right": (x1, cy), "top": (cx, y1), "bottom": (cx, y0)}[side]

    for rel in relationships:
        parent, child, label = rel[0], rel[1], rel[2]
        explicit = len(rel) >= 5
        if parent not in boxes or child not in boxes:
            continue
        pb, cb = boxes[parent], boxes[child]
        pcx, pcy = (pb[0] + pb[2]) / 2, (pb[1] + pb[3]) / 2
        ccx, ccy = (cb[0] + cb[2]) / 2, (cb[1] + cb[3]) / 2
        dx, dy = ccx - pcx, ccy - pcy
        if explicit:
            p_side, c_side = rel[3], rel[4]
        elif abs(dx) >= abs(dy):
            p_side, c_side = ("right", "left") if dx > 0 else ("left", "right")
        else:
            p_side, c_side = ("top", "bottom") if dy > 0 else ("bottom", "top")
        p_frac = rel[5] if len(rel) >= 7 else 0.5
        c_frac = rel[6] if len(rel) >= 7 else 0.5
        p1, p2 = anchor_point(pb, p_side, p_frac), anchor_point(cb, c_side, c_frac)
        if explicit:
            rad = 0.0
        else:
            rad = 0.12 if abs(dx) >= abs(dy) else -0.12
        ax.add_patch(FancyArrowPatch(p1, p2, arrowstyle="-|>", mutation_scale=13,
                                     linewidth=1.5, color="#9fb6ca",
                                     connectionstyle=f"arc3,rad={rad}", shrinkA=2, shrinkB=2))
        dx, dy = p2[0] - p1[0], p2[1] - p1[1]
        dist = (dx ** 2 + dy ** 2) ** 0.5 or 1.0
        # cardinality labels sit near their own end of the arrow, offset perpendicular
        if abs(dx) >= abs(dy):
            ax.text(p1[0] + 0.30 * dx, p1[1] + 0.30 * dy + 2.2, "1",
                    color=AMBER, fontsize=9, fontweight="bold", ha="center")
            ax.text(p1[0] + 0.70 * dx, p1[1] + 0.70 * dy - 2.2, "*",
                    color=AMBER, fontsize=10, fontweight="bold", ha="center")
            if label and dist >= 24:
                ax.text(p1[0] + 0.5 * dx, p1[1] + 0.5 * dy - 3.4, label,
                        color=MUTED, fontsize=7.8, ha="center", style="italic")
        else:
            ax.text(p1[0] + 0.30 * dx - 1.5, p1[1] + 0.30 * dy, "1",
                    color=AMBER, fontsize=9, fontweight="bold", ha="center")
            ax.text(p1[0] + 0.70 * dx + 1.5, p1[1] + 0.70 * dy, "*",
                    color=AMBER, fontsize=10, fontweight="bold", ha="center")
            if label and dist >= 24:
                ax.text(p1[0] + 0.5 * dx + 2.6, p1[1] + 0.5 * dy, label,
                        color=MUTED, fontsize=7.8, ha="left", va="center", style="italic")

    fig.savefig(out_path, facecolor=BG)
    plt.close(fig)


def draw_dashboard(title, subtitle, kpis, panels, out_path, footer=None):
    """Draw a dashboard preview image.

    kpis: list of (label, value, note, colour) up to 4.
    panels: list of dicts:
        {type: "line"|"bar"|"barh", title, labels, values, color, ylabel, value_fmt}
    """
    fig = _new_fig(13.2, 7.6)
    fig.text(0.04, 0.945, title, color=TXT, fontsize=19, fontweight="bold")
    fig.text(0.04, 0.908, subtitle, color=MUTED, fontsize=10.6)

    n = max(len(kpis), 1)
    gap = 0.018
    left = 0.04
    width = (0.92 - gap * (n - 1)) / n
    for i, (label, value, note, color) in enumerate(kpis):
        x = left + i * (width + gap)
        fig.patches.append(FancyBboxPatch((x, 0.705), width, 0.155,
                           boxstyle="round,pad=0.006,rounding_size=0.012",
                           transform=fig.transFigure, facecolor=CARD,
                           edgecolor=color, linewidth=1.5))
        fig.text(x + 0.018, 0.822, label.upper(), color=MUTED, fontsize=8.6, fontweight="bold")
        fig.text(x + 0.018, 0.762, str(value), color=TXT, fontsize=24, fontweight="bold")
        fig.text(x + 0.018, 0.722, note, color=MUTED, fontsize=8.2)

    # Two panels side by side; if more than 2, use a 2-row grid.
    m = len(panels)
    for idx, p in enumerate(panels):
        col = idx % 2
        row = idx // 2
        rows = (m + 1) // 2
        bottom_area = 0.07
        top_area = 0.655
        h_each = (top_area - bottom_area - 0.035 * (rows - 1)) / rows
        bottom = top_area - (row + 1) * h_each - row * 0.035
        if p["type"] == "barh":
            ax_left = 0.205 if col == 0 else 0.635
            ax_width = 0.335 if col == 0 else 0.325
        else:
            ax_left = 0.06 + col * 0.50
            ax_width = 0.415
        ax = fig.add_axes([ax_left, bottom, ax_width, h_each])
        ax.set_facecolor(CARD)
        for s in ax.spines.values():
            s.set_color(EDGE)
        color = p.get("color", TEAL)
        labels, values = list(p["labels"]), list(p["values"])
        fmt = p.get("value_fmt", "{:.1f}")
        if p["type"] == "line":
            xs = list(range(len(values)))
            v2 = list(p["values2"]) if p.get("values2") is not None else None
            ax.plot(xs, values, color=color, linewidth=2.3, marker="o", markersize=3.6, label=p.get("label"))
            if v2 is not None:
                ax.plot(xs, v2, color=p.get("color2", AMBER), linewidth=2.3, marker="o", markersize=3.6, label=p.get("label2"))
                low, high = min(min(values), min(v2)), max(max(values), max(v2))
            else:
                low, high = min(values), max(values)
            ax.fill_between(xs, values, low * 0.9 if low > 0 else 0, color=color, alpha=0.10)
            step = max(1, len(labels) // 7)
            ax.set_xticks(xs[::step])
            ax.set_xticklabels(labels[::step], color=MUTED, fontsize=8.2)
            ax.set_ylim(bottom=low * 0.88 if low > 0 else 0, top=high * 1.08)
            if p.get("label") or p.get("label2"):
                ax.legend(loc="upper left", fontsize=8, labelcolor=TXT, frameon=False, ncol=2)
        elif p["type"] == "bar":
            cols = [p.get("colors", [color] * len(values))[i] if isinstance(p.get("colors"), list) else color for i in range(len(values))]
            bars = ax.bar(labels, values, color=cols, width=0.62)
            ax.bar_label(bars, labels=[fmt.format(v) for v in values], color=TXT, fontsize=8.0, padding=2)
            ax.tick_params(axis="x", colors=MUTED, labelsize=8.2, rotation=p.get("rotate", 0))
            ax.set_ylim(0, max(values) * 1.16)
        else:  # barh
            cols = [p.get("colors", [color] * len(values))[i] if isinstance(p.get("colors"), list) else color for i in range(len(values))]
            bars = ax.barh(labels, values, color=cols, height=0.6)
            ax.bar_label(bars, labels=[fmt.format(v) for v in values], color=TXT, fontsize=8.0, padding=3)
            ax.invert_yaxis()
            ax.set_xlim(0, max(values) * 1.18)
            ax.tick_params(axis="y", colors=TXT, labelsize=8.4)
        ax.set_title(p["title"], color=TXT, fontsize=10.8, loc="left", pad=10)
        ax.tick_params(axis="y", colors=MUTED, labelsize=8.0)
        ax.grid(axis="both" if p["type"] == "line" else ("x" if p["type"] == "bar" else "x"),
                color=EDGE, linewidth=0.6, alpha=0.65)
        ax.set_axisbelow(True)
        if p.get("ylabel"):
            ax.set_ylabel(p["ylabel"], color=MUTED, fontsize=8.4)

    if footer:
        fig.text(0.04, 0.018, footer, color=MUTED, fontsize=8.4)
    fig.savefig(out_path, facecolor=BG)
    plt.close(fig)
