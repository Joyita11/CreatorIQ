"""Render a short, fictional active-account walkthrough for CreatorIQ.

Requires Pillow, NumPy, and OpenCV. Every metric in the resulting video is
illustrative and is not connected to a real CreatorIQ account.
"""

from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs" / "CreatorIQ-Active-Accounts-Preview.mp4"
POSTER = ROOT / "docs" / "CreatorIQ-Active-Accounts-Poster.png"

WIDTH, HEIGHT, FPS = 1280, 720, 24
SCENE_SECONDS = 4.8
TRANSITION_SECONDS = 0.55

INK = "#252735"
MUTED = "#8a90a0"
LINE = "#eceef2"
CANVAS = "#f5f6f8"
PURPLE = "#6558d3"
TEAL = "#2da995"
GREEN = "#289776"
PINK = "#df629b"
AMBER = "#e29a2d"
WHITE = "#ffffff"


@lru_cache(maxsize=32)
def font(size: int, bold: bool = False):
    names = ["segoeuib.ttf", "arialbd.ttf"] if bold else ["segoeui.ttf", "arial.ttf"]
    for name in names:
        path = Path("C:/Windows/Fonts") / name
        if path.exists():
            return ImageFont.truetype(str(path), size=size)
    return ImageFont.load_default()


def rgb(color: str):
    color = color.lstrip("#")
    return tuple(int(color[i:i + 2], 16) for i in (0, 2, 4))


def ease(value: float) -> float:
    value = min(1.0, max(0.0, value))
    return 1 - (1 - value) ** 3


def text(draw, xy, value, size=14, color=INK, bold=False, anchor=None):
    draw.text(xy, str(value), font=font(size, bold), fill=color, anchor=anchor)


def rounded(draw, box, fill, radius=12, outline=None, width=1):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def pill(draw, x, y, label, fill, color, size=10, pad_x=10, pad_y=5, outline=None):
    f = font(size, True)
    bounds = draw.textbbox((0, 0), label, font=f)
    w = bounds[2] - bounds[0] + pad_x * 2
    h = bounds[3] - bounds[1] + pad_y * 2 + 2
    rounded(draw, (x, y, x + w, y + h), fill, radius=h // 2, outline=outline)
    draw.text((x + pad_x, y + pad_y - bounds[1]), label, font=f, fill=color)
    return w


def draw_logo(draw, x, y, scale=1):
    size = int(34 * scale)
    rounded(draw, (x, y, x + size, y + size), PURPLE, radius=int(10 * scale))
    points = [(x + 7 * scale, y + 18 * scale), (x + 12 * scale, y + 18 * scale),
              (x + 15 * scale, y + 10 * scale), (x + 19 * scale, y + 25 * scale),
              (x + 23 * scale, y + 15 * scale), (x + 28 * scale, y + 15 * scale)]
    draw.line(points, fill=WHITE, width=max(2, int(2.4 * scale)), joint="curve")


def draw_sidebar(draw, active_nav: str, active_platform: str | None):
    draw.rectangle((0, 0, 216, HEIGHT), fill=WHITE)
    draw.line((215, 0, 215, HEIGHT), fill=LINE, width=1)
    draw_logo(draw, 22, 20)
    text(draw, (65, 25), "creator", 21, INK, True)
    text(draw, (131, 25), "iq", 21, PURPLE, True)

    rounded(draw, (16, 73, 200, 126), "#f8f8fb", radius=11, outline="#f0f0f4")
    rounded(draw, (27, 83, 61, 117), "#e8e5fa", radius=9)
    text(draw, (44, 100), "C", 17, PURPLE, True, anchor="mm")
    text(draw, (70, 82), "WORKSPACE", 9, MUTED, True)
    text(draw, (70, 99), "Creator workspace", 11, INK, True)
    draw.line((179, 95, 184, 100, 189, 95), fill=rgb(MUTED), width=2)

    text(draw, (25, 151), "WORKSPACE", 9, "#a0a4b1", True)
    nav = [("Overview", "O"), ("Content analytics", "C"), ("Audience insights", "A"),
           ("Growth & trends", "G"), ("Team & access", "T")]
    for index, (label, icon) in enumerate(nav):
        y = 170 + index * 38
        if label == active_nav:
            rounded(draw, (16, y, 200, y + 34), "#f0effb", radius=9)
        active = label == active_nav
        color = PURPLE if active else "#717685"
        rounded(draw, (27, y + 7, 45, y + 25), PURPLE if active else "#f0f1f5", radius=6)
        text(draw, (36, y + 16), icon, 9, WHITE if active else "#818695", True, anchor="mm")
        text(draw, (56, y + 10), label, 11, color, True)

    text(draw, (25, 370), "CONNECTED CHANNELS", 9, "#a0a4b1", True)
    platforms = [
        ("YouTube", "Y", "#d9504d", "#fcebea"),
        ("Instagram", "IG", "#bd4b89", "#faeaf3"),
        ("Facebook", "f", "#4167b2", "#e9effb"),
        ("LinkedIn", "in", "#1769aa", "#e6f2fb"),
    ]
    for i, (label, icon, fg, bg) in enumerate(platforms):
        y = 390 + i * 35
        rounded(draw, (25, y, 49, y + 24), bg, radius=7)
        text(draw, (37, y + 12), icon, 8 if label in {"Instagram", "LinkedIn"} else 11, fg, True, anchor="mm")
        text(draw, (58, y + 6), label, 11, PURPLE if active_platform == label else "#6d7280", True)
        draw.ellipse((181, y + 8, 189, y + 16), fill=TEAL)

    draw.line((20, 548, 195, 548), fill=LINE, width=1)
    rounded(draw, (27, 565, 46, 584), "#f0f1f5", radius=6)
    text(draw, (36, 574), "S", 9, "#818695", True, anchor="mm")
    text(draw, (57, 569), "Settings", 11, "#717685", True)
    rounded(draw, (22, 622, 54, 654), "#e8e6f8", radius=16)
    text(draw, (38, 638), "JM", 10, PURPLE, True, anchor="mm")
    text(draw, (64, 625), "Demo Creator", 10, INK, True)
    text(draw, (64, 641), "Content creator", 9, MUTED)


def draw_header(draw, scene):
    draw.rectangle((216, 0, WIDTH, 58), fill=WHITE)
    draw.line((216, 57, WIDTH, 57), fill=LINE)
    text(draw, (250, 22), "Creator workspace", 11, MUTED)
    text(draw, (363, 21), "/", 14, "#c1c4ce")
    text(draw, (379, 22), scene["page"], 11, INK, True)
    text(draw, (1041, 21), "?  Help center", 10, MUTED)
    rounded(draw, (1190, 12, 1225, 47), "#e8e6f8", radius=18)
    text(draw, (1207, 29), "JM", 10, PURPLE, True, anchor="mm")
    draw.line((1240, 25, 1244, 29, 1248, 25), fill=rgb(MUTED), width=1)


def draw_page_heading(draw, scene, t):
    entry = ease(t / 0.5)
    x = 250
    y = 83 + int((1 - entry) * 8)
    text(draw, (x, y), scene["kicker"].upper(), 9, "#959baa", True)
    text(draw, (x, y + 21), scene["title"], 25, INK, True)
    text(draw, (x, y + 56), scene["subtitle"], 11, MUTED)
    pill(draw, 1048, y + 10, "ACTIVE ACCOUNT DEMO · SAMPLE DATA", "#f0effb", PURPLE, 8, 9, 5)
    rounded(draw, (1050, y + 51, 1235, y + 86), WHITE, 10, outline=LINE)
    draw.ellipse((1065, y + 64, 1072, y + 71), fill=TEAL)
    text(draw, (1081, y + 61), scene.get("range", "Last 30 days"), 10, "#5f6372", True)
    draw.line((1211, y + 67, 1215, y + 71, 1219, y + 67), fill=rgb(MUTED), width=1)


def format_metric(metric, progress):
    target = metric.get("number")
    if target is None:
        return metric["value"]
    value = target * ease(progress / 1.2)
    decimals = metric.get("decimals", 0)
    suffix = metric.get("suffix", "")
    if suffix in {"K", "M", "K hrs"}:
        return f"{value:,.1f}{suffix}"
    if decimals:
        return f"{value:,.{decimals}f}{suffix}"
    return f"{int(round(value)):,}{suffix}"


def draw_metric_cards(draw, metrics, t):
    start_x, gap, width, height = 250, 14, 239, 110
    for i, item in enumerate(metrics):
        progress = t - 0.12 * i
        entry = ease(progress / 0.55)
        y = 210 + int((1 - entry) * 14)
        x = start_x + i * (width + gap)
        rounded(draw, (x, y, x + width, y + height), WHITE, 15, outline="#eceef2")
        text(draw, (x + 19, y + 18), item["label"], 10, "#858b99", True)
        rounded(draw, (x + width - 48, y + 13, x + width - 15, y + 46), item["light"], 10)
        text(draw, (x + width - 31.5, y + 30), item["icon"], 10, item["color"], True, anchor="mm")
        value = format_metric(item, progress)
        text(draw, (x + 19, y + 51), value, 23, INK, True)
        text(draw, (x + 19, y + 86), item["helper"], 9, MUTED)


def draw_panel(draw, x, y, w, h, kicker, title, subtitle=""):
    rounded(draw, (x, y, x + w, y + h), WHITE, 15, outline="#eceef2")
    text(draw, (x + 21, y + 18), kicker.upper(), 8, "#999eac", True)
    text(draw, (x + 21, y + 36), title, 16, INK, True)
    if subtitle:
        text(draw, (x + 21, y + 61), subtitle, 9, MUTED)


def draw_chart(draw, x, y, w, h, series, t, legend=True):
    left, right = x + 46, x + w - 22
    top, bottom = y + 95, y + h - 32
    for frac, label in zip((0, 0.5, 1), ("100K", "50K", "0")):
        yy = top + (bottom - top) * frac
        draw.line((left, yy, right, yy), fill="#eef0f4", width=1)
        text(draw, (x + 13, yy - 6), label, 8, "#a2a7b2")
    for i, label in enumerate(("Nov 1", "Nov 8", "Nov 15", "Nov 22")):
        xx = left + (right - left) * i / 3
        text(draw, (xx, bottom + 10), label, 8, "#a2a7b2", anchor="mt")

    reveal = max(1, int((len(series[0]["values"]) - 1) * ease(max(0, (t - 0.35) / 1.6)) + 1))
    for item in series:
        values = item["values"]
        max_value = max(max(values), 1)
        points = []
        for index, value in enumerate(values):
            xx = left + (right - left) * index / (len(values) - 1)
            yy = bottom - (bottom - top) * (value / max_value) * 0.86 - 7
            points.append((int(xx), int(yy)))
        visible = points[:reveal]
        if len(visible) > 1:
            draw.line(visible, fill=item["color"], width=3, joint="curve")
        for px, py in visible:
            draw.ellipse((px - 3, py - 3, px + 3, py + 3), fill=WHITE, outline=item["color"], width=2)
    if legend:
        lx = x + 24
        for item in series:
            draw.ellipse((lx, y + 78, lx + 7, y + 85), fill=item["color"])
            text(draw, (lx + 13, y + 76), item["label"], 8, MUTED)
            lx += 115


def draw_horizontal_bars(draw, x, y, w, entries, t, max_rows=None):
    entries = entries[:max_rows] if max_rows else entries
    for i, entry in enumerate(entries):
        yy = y + i * 35
        text(draw, (x, yy), entry["label"], 9, "#626777", True)
        text(draw, (x + w, yy), entry["value"], 9, INK, True, anchor="ra")
        rounded(draw, (x, yy + 16, x + w, yy + 23), "#f1f2f6", radius=4)
        bar_w = max(3, int((w - 1) * entry["fraction"] * ease((t - 0.15 * i) / 1.1)))
        rounded(draw, (x, yy + 16, x + bar_w, yy + 23), entry.get("color", PURPLE), radius=4)


def draw_table(draw, x, y, w, h, headers, rows, t, col_widths=None):
    draw_panel(draw, x, y, w, h, "LATEST SYNC", "Recent content and reported activity", "Each row belongs to this platform’s connected account.")
    table_y = y + 91
    if col_widths is None:
        col_widths = [0.41] + [0.59 / (len(headers) - 1)] * (len(headers) - 1)
    positions = [x + 21]
    for ratio in col_widths[:-1]:
        positions.append(positions[-1] + int((w - 42) * ratio))
    for i, heading in enumerate(headers):
        text(draw, (positions[i], table_y), heading.upper(), 8, "#a0a4b0", True)
    draw.line((x + 20, table_y + 19, x + w - 20, table_y + 19), fill=LINE)
    for r, row in enumerate(rows):
        row_progress = ease((t - 0.45 - r * 0.18) / 0.4)
        if row_progress <= 0:
            continue
        yy = table_y + 30 + r * 42 + int((1 - row_progress) * 5)
        for c, cell in enumerate(row):
            color = INK if c == 0 else (TEAL if c == 1 else "#676d7a")
            text(draw, (positions[c], yy), cell, 9 if c else 9, color, c == 0)
        if r < len(rows) - 1:
            draw.line((x + 20, yy + 25, x + w - 20, yy + 25), fill="#f2f3f6")


def scene_frame(scene, time_s):
    image = Image.new("RGB", (WIDTH, HEIGHT), CANVAS)
    draw = ImageDraw.Draw(image)
    draw_sidebar(draw, scene["nav"], scene.get("platform"))
    draw_header(draw, scene)
    draw_page_heading(draw, scene, time_s)
    draw_metric_cards(draw, scene["metrics"], time_s)

    if scene["layout"] == "overview":
        draw_panel(draw, 250, 340, 620, 317, "PERFORMANCE", "Views & engagement", "Across active connected accounts · sample period")
        draw_chart(draw, 250, 340, 620, 317, scene["series"], time_s)
        draw_panel(draw, 887, 340, 348, 317, "CONNECTED CHANNELS", "Your platform mix", "Each platform keeps its own metrics.")
        draw_horizontal_bars(draw, 908, 444, 302, scene["bars"], time_s)
    elif scene["layout"] == "table":
        draw_table(draw, 250, 340, 985, 317, scene["headers"], scene["rows"], time_s, scene.get("col_widths"))
        if scene.get("note"):
            rounded(draw, (266, 604, 1219, 640), "#f3f1ff", 9)
            text(draw, (280, 616), scene["note"], 9, "#5e55ae")
    elif scene["layout"] == "audience":
        draw_panel(draw, 250, 340, 555, 317, "AROUND THE WORLD", "Where viewers are", "Country distribution returned by YouTube Analytics · sample data")
        draw_horizontal_bars(draw, 274, 445, 500, scene["countries"], time_s)
        draw_panel(draw, 822, 340, 413, 317, "WHO’S WATCHING", "Age & gender mix", "Viewer distribution for this channel")
        draw_horizontal_bars(draw, 847, 445, 360, scene["demographics"], time_s)
    elif scene["layout"] == "growth":
        draw_panel(draw, 250, 340, 665, 317, "GROWTH FROM SYNC SNAPSHOTS", scene["chart_title"], "Observed counters recorded by CreatorIQ at each sync.")
        draw_chart(draw, 250, 340, 665, 317, scene["series"], time_s, legend=False)
        draw_panel(draw, 932, 340, 303, 317, "TREND SUMMARY", "What changed", "From the first to latest sample sync")
        summary_y = 435
        for i, item in enumerate(scene["summaries"]):
            yy = summary_y + i * 58
            text(draw, (954, yy), item["label"], 9, MUTED, True)
            text(draw, (954, yy + 19), item["value"], 18, INK, True)
            text(draw, (1179, yy + 23), item["change"], 10, GREEN, True, anchor="ra")
        rounded(draw, (952, 603, 1216, 635), "#f3f1ff", 9)
        text(draw, (965, 613), "Sync regularly to build a real trend line.", 8, "#5e55ae")

    footer = "Preview only · Sample account names and metrics · No live social data"
    text(draw, (250, 682), footer, 8, "#9ba0ae")
    # Subtle video timeline progress.
    draw.rectangle((0, HEIGHT - 4, WIDTH, HEIGHT), fill="#e4e3f1")
    draw.rectangle((0, HEIGHT - 4, int(WIDTH * min(1, time_s / SCENE_SECONDS)), HEIGHT), fill=PURPLE)
    return image


def intro_frame(time_s):
    image = Image.new("RGB", (WIDTH, HEIGHT), "#f6f5fc")
    draw = ImageDraw.Draw(image)
    for x in range(WIDTH):
        ratio = x / WIDTH
        color = (int(103 - 22 * ratio), int(90 - 8 * ratio), int(211 - 16 * ratio))
        draw.line((x, 0, x, HEIGHT), fill=color)
    draw.ellipse((770, -190, 1400, 450), fill="#ffffff14")
    draw.ellipse((900, 410, 1430, 940), fill="#ffffff12")
    draw_logo(draw, 98, 83, 1.3)
    text(draw, (155, 92), "creator", 30, WHITE, True)
    text(draw, (247, 92), "iq", 30, "#dedbff", True)
    pill(draw, 100, 179, "ACTIVE ACCOUNT WALKTHROUGH", "#8176db", WHITE, 10, 14, 8, outline="#a9a1e9")
    text(draw, (100, 243), "One workspace.", 49, WHITE, True)
    text(draw, (100, 301), "Separate platform insights.", 43, "#e1deff", True)
    text(draw, (102, 380), "A preview of CreatorIQ with active YouTube, Instagram,", 16, "#f3f2ff")
    text(draw, (102, 407), "Facebook, and LinkedIn accounts.", 16, "#f3f2ff")
    rounded(draw, (100, 497, 395, 543), "#5e51bc", 13, outline="#887ddc")
    text(draw, (121, 512), "ILLUSTRATIVE SAMPLE DATA", 11, WHITE, True)
    # Floating metric preview card.
    rounded(draw, (758, 205, 1168, 504), WHITE, 22)
    text(draw, (790, 235), "YOUR CREATOR OVERVIEW", 9, "#969baa", True)
    text(draw, (790, 262), "Good morning, creator", 23, INK, True)
    for i, (label, value, color) in enumerate((("Views", "128.4K", PURPLE), ("Interactions", "9.2K", PINK), ("Audience", "24.6K", TEAL))):
        yy = 318 + i * 54
        rounded(draw, (790, yy, 1134, yy + 42), "#f8f8fb", 10)
        draw.ellipse((805, yy + 15, 813, yy + 23), fill=color)
        text(draw, (825, yy + 13), label, 11, MUTED, True)
        text(draw, (1115, yy + 11), value, 15, INK, True, anchor="ra")
    text(draw, (792, 474), "Metrics shown here are examples, not live account data.", 8, MUTED)
    text(draw, (100, 650), "CreatorIQ · Product preview", 10, "#ffffffc9")
    return image


def outro_frame(time_s):
    image = Image.new("RGB", (WIDTH, HEIGHT), CANVAS)
    draw = ImageDraw.Draw(image)
    draw_sidebar(draw, "Overview", None)
    draw_header(draw, {"page": "Overview"})
    rounded(draw, (270, 105, 1235, 630), WHITE, 24, outline="#eceef2")
    draw_logo(draw, 726, 172, 1.5)
    text(draw, (752, 245), "One workspace.", 31, INK, True, anchor="mt")
    text(draw, (752, 286), "Separate platform insights.", 24, PURPLE, True, anchor="mt")
    text(draw, (752, 330), "Connect accounts · sync activity · compare growth", 12, MUTED, anchor="mt")
    x = 500
    for name, color, bg in (("YouTube", "#d9504d", "#fcebea"), ("Instagram", "#bd4b89", "#faeaf3"),
                            ("Facebook", "#4167b2", "#e9effb"), ("LinkedIn", "#1769aa", "#e6f2fb")):
        w = pill(draw, x, 432, name, bg, color, 10, 13, 8)
        x += w + 12
    pill(draw, 610, 520, "SAMPLE DATA PREVIEW", "#f0effb", PURPLE, 9, 13, 7)
    text(draw, (250, 682), "Preview only · Sample account names and metrics · No live social data", 8, "#9ba0ae")
    draw.rectangle((0, HEIGHT - 4, WIDTH, HEIGHT), fill="#e4e3f1")
    draw.rectangle((0, HEIGHT - 4, int(WIDTH * min(1, time_s / SCENE_SECONDS)), HEIGHT), fill=PURPLE)
    return image


def scenes():
    return [
        {"page": "Overview", "nav": "Overview", "platform": None, "kicker": "Creator overview", "title": "Good morning, creator", "subtitle": "A clear view of what’s happening across your connected channels.", "range": "Last 30 days", "layout": "overview",
         "metrics": [
             {"label": "Total views", "number": 128.4, "scale": 1000, "suffix": "K", "helper": "across connected channels", "icon": "V", "color": PURPLE, "light": "#f0effb"},
             {"label": "Interactions", "number": 9.2, "scale": 1000, "suffix": "K", "helper": "likes, comments and shares", "icon": "I", "color": PINK, "light": "#fbecf3"},
             {"label": "Total followers", "number": 24.6, "scale": 1000, "suffix": "K", "helper": "combined sample audience", "icon": "F", "color": TEAL, "light": "#e7f6f3"},
             {"label": "Connected platforms", "number": 4, "helper": "YouTube · Instagram · Facebook · LinkedIn", "icon": "4", "color": AMBER, "light": "#fff4e5"},
         ],
         "series": [{"label": "Views", "color": PURPLE, "values": [24, 30, 27, 43, 50, 57, 66, 71]}, {"label": "Interactions", "color": TEAL, "values": [9, 14, 12, 22, 25, 33, 36, 41]}],
         "bars": [{"label": "YouTube", "value": "128.4K views", "fraction": 0.94, "color": "#e35b55"}, {"label": "Instagram", "value": "63.2K views", "fraction": 0.68, "color": "#c85291"}, {"label": "Facebook", "value": "42.8K views", "fraction": 0.48, "color": "#4c73bd"}, {"label": "LinkedIn", "value": "18.7K impressions", "fraction": 0.28, "color": "#1d78b7"}]},
        {"page": "Content analytics", "nav": "Content analytics", "platform": "Instagram", "kicker": "Instagram · separate channel view", "title": "Instagram content", "subtitle": "Reels and media performance from this professional account.", "range": "Latest sync", "layout": "table",
         "metrics": [
             {"label": "Followers", "number": 12.8, "scale": 1000, "suffix": "K", "helper": "latest profile count", "icon": "F", "color": TEAL, "light": "#e7f6f3"},
             {"label": "Media synced", "number": 18, "helper": "posts and reels", "icon": "M", "color": PURPLE, "light": "#f0effb"},
             {"label": "Video views", "number": 63.2, "scale": 1000, "suffix": "K", "helper": "views reported for reels and videos", "icon": "V", "color": AMBER, "light": "#fff4e5"},
             {"label": "Post interactions", "number": 4.8, "scale": 1000, "suffix": "K", "helper": "likes + comments + shares", "icon": "I", "color": PINK, "light": "#fbecf3"},
         ], "headers": ["Media", "Views", "Likes", "Comments", "Shares", "Saves"],
         "col_widths": [0.38, 0.12, 0.12, 0.15, 0.12, 0.11],
         "rows": [["Morning routine reel", "21.4K", "1,840", "94", "72", "214"], ["Studio tour carousel", "—", "1,215", "63", "38", "176"], ["A week in my life", "16.7K", "1,520", "81", "58", "193"], ["Behind the scenes", "11.9K", "903", "42", "31", "121"]],
         "note": "A dash means Instagram did not return that field. Images and videos use the metrics each media type supports."},
        {"page": "Content analytics", "nav": "Content analytics", "platform": "Facebook", "kicker": "Facebook Pages · separate channel view", "title": "Facebook Page performance", "subtitle": "Page reach and post activity stay separate from your other channels.", "range": "Last 28 days", "layout": "table",
         "metrics": [
             {"label": "Page followers", "number": 8.1, "scale": 1000, "suffix": "K", "helper": "latest Page audience", "icon": "F", "color": TEAL, "light": "#e7f6f3"},
             {"label": "Page posts", "number": 12, "helper": "recent posts imported", "icon": "P", "color": PURPLE, "light": "#f0effb"},
             {"label": "Page views", "number": 42.8, "scale": 1000, "suffix": "K", "helper": "Page Insights · 28 days", "icon": "V", "color": AMBER, "light": "#fff4e5"},
             {"label": "Post interactions", "number": 2.3, "scale": 1000, "suffix": "K", "helper": "reactions + comments + shares", "icon": "I", "color": PINK, "light": "#fbecf3"},
         ], "headers": ["Page post", "Reactions", "Comments", "Shares", "Published"],
         "col_widths": [0.42, 0.16, 0.16, 0.13, 0.13],
         "rows": [["Creator tips for your week", "482", "41", "26", "Nov 22"], ["Behind the new collection", "376", "34", "18", "Nov 19"], ["Live Q&A highlights", "291", "52", "31", "Nov 16"], ["Five ideas to try today", "264", "28", "14", "Nov 12"]],
         "note": "Page view insights depend on what Meta returns for the connected Page."},
        {"page": "Content analytics", "nav": "Content analytics", "platform": "LinkedIn", "kicker": "LinkedIn · member post analytics", "title": "LinkedIn post performance", "subtitle": "Impressions, reach, reactions, comments, and reshares for approved access.", "range": "Latest sync", "layout": "table",
         "metrics": [
             {"label": "Impressions", "number": 18.7, "scale": 1000, "suffix": "K", "helper": "member posts · lifetime", "icon": "I", "color": PURPLE, "light": "#f0effb"},
             {"label": "Members reached", "number": 10.2, "scale": 1000, "suffix": "K", "helper": "unique members reached", "icon": "R", "color": TEAL, "light": "#e7f6f3"},
             {"label": "Reactions", "number": 831, "helper": "on member posts", "icon": "R", "color": PINK, "light": "#fbecf3"},
             {"label": "Comments + reshares", "number": 128, "helper": "combined member activity", "icon": "C", "color": AMBER, "light": "#fff4e5"},
         ], "headers": ["Member post", "Impressions", "Reach", "Reactions", "Comments", "Reshares"],
         "col_widths": [0.38, 0.14, 0.12, 0.13, 0.12, 0.11],
         "rows": [["A practical guide to creator analytics", "7.6K", "3.8K", "312", "26", "12"], ["What I learned from building in public", "6.2K", "3.4K", "281", "31", "17"], ["Three ways to improve your workflow", "4.9K", "2.7K", "238", "29", "15"]],
         "note": "These LinkedIn fields require LinkedIn’s approved member post analytics permission."},
        {"page": "Audience insights", "nav": "Audience insights", "platform": "YouTube", "kicker": "YouTube · audience insights", "title": "Meet the people who watch", "subtitle": "Audience breakdowns and watch behavior reported for this channel.", "range": "Last 30 days", "layout": "audience",
         "metrics": [
             {"label": "Subscribers", "number": 24.6, "scale": 1000, "suffix": "K", "helper": "latest channel audience", "icon": "S", "color": TEAL, "light": "#e7f6f3"},
             {"label": "Watch time", "number": 1.2, "scale": 1, "suffix": "K hrs", "decimals": 1, "helper": "reported watch hours", "icon": "W", "color": PURPLE, "light": "#f0effb"},
             {"label": "Average watched", "number": 34.2, "suffix": "%", "decimals": 1, "helper": "average view percentage", "icon": "A", "color": PINK, "light": "#fbecf3"},
             {"label": "Top country", "value": "India", "helper": "largest reported audience", "icon": "C", "color": AMBER, "light": "#fff4e5"},
         ], "countries": [{"label": "India", "value": "42%", "fraction": 0.86, "color": PURPLE}, {"label": "United States", "value": "21%", "fraction": 0.54, "color": TEAL}, {"label": "United Kingdom", "value": "11%", "fraction": 0.34, "color": PINK}, {"label": "Other", "value": "26%", "fraction": 0.48, "color": AMBER}],
         "demographics": [{"label": "18–24 · women", "value": "31%", "fraction": 0.62, "color": PURPLE}, {"label": "25–34 · women", "value": "26%", "fraction": 0.52, "color": PINK}, {"label": "18–24 · men", "value": "19%", "fraction": 0.42, "color": TEAL}, {"label": "25–34 · men", "value": "15%", "fraction": 0.36, "color": AMBER}]},
        {"page": "Growth & trends", "nav": "Growth & trends", "platform": "Instagram", "kicker": "Instagram · growth from sync snapshots", "title": "Momentum, measured over time", "subtitle": "Only dates CreatorIQ actually synced are plotted.", "range": "Last 30 days", "layout": "growth", "chart_title": "Instagram video views",
         "metrics": [
             {"label": "Views", "number": 63.2, "scale": 1000, "suffix": "K", "helper": "latest synced counter", "icon": "V", "color": PURPLE, "light": "#f0effb"},
             {"label": "Interactions", "number": 4.8, "scale": 1000, "suffix": "K", "helper": "latest synced counter", "icon": "I", "color": PINK, "light": "#fbecf3"},
             {"label": "Followers", "number": 12.8, "scale": 1000, "suffix": "K", "helper": "latest profile count", "icon": "F", "color": TEAL, "light": "#e7f6f3"},
             {"label": "Sync dates", "number": 4, "helper": "history captured so far", "icon": "S", "color": AMBER, "light": "#fff4e5"},
         ], "series": [{"label": "Views", "color": PURPLE, "values": [24, 37, 48, 63]}],
         "summaries": [{"label": "VIDEO VIEWS", "value": "63.2K", "change": "+38%"}, {"label": "FOLLOWERS", "value": "12.8K", "change": "+6%"}, {"label": "SYNC HISTORY", "value": "4 dates", "change": "building"}]},
    ]


def build_video():
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    codec = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(OUTPUT), codec, FPS, (WIDTH, HEIGHT))
    if not writer.isOpened():
        raise RuntimeError("OpenCV could not open the MP4 writer on this machine.")

    storyboard = scenes()
    images = [intro_frame(0.7)] + [scene_frame(item, 2.0) for item in storyboard] + [outro_frame(2.0)]
    images[1].save(POSTER)

    sequence = [(intro_frame, None)] + [(scene_frame, item) for item in storyboard] + [(outro_frame, None)]
    lengths = [3.0] + [SCENE_SECONDS] * len(storyboard) + [3.8]
    for scene_index, ((render, scene_data), duration) in enumerate(zip(sequence, lengths)):
        frame_count = int(duration * FPS)
        for frame_index in range(frame_count):
            time_s = frame_index / FPS
            if render in (intro_frame, outro_frame):
                current = render(time_s)
            else:
                current = render(scene_data, time_s)

            if scene_index > 0 and time_s < TRANSITION_SECONDS:
                prev_render, prev_data = sequence[scene_index - 1]
                prev_time = lengths[scene_index - 1] - TRANSITION_SECONDS + time_s
                previous = prev_render(prev_time) if prev_render in (intro_frame, outro_frame) else prev_render(prev_data, prev_time)
                current = Image.blend(previous, current, ease(time_s / TRANSITION_SECONDS))

            writer.write(cv2.cvtColor(np.asarray(current), cv2.COLOR_RGB2BGR))

    writer.release()
    print(f"Video: {OUTPUT}")
    print(f"Poster: {POSTER}")


if __name__ == "__main__":
    build_video()
