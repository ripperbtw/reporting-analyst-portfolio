"""Render the one-page reconciliation scorecard from the generated metrics."""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = PROJECT_ROOT / "output"
PREVIEW_PATH = PROJECT_ROOT / "dashboard-preview.png"

W, H = 1800, 1200
BG = "#FFFFFF"
INK = "#0F172A"
SLATE = "#64748B"
BLUE = "#1D4ED8"
DEEP = "#1E3A8A"
PALE = "#EFF6FF"
LIGHT = "#DBEAFE"
MID = "#93C5FD"
MUTED_BLUE = "#BFDBFE"

FONT_FILES = {
    "regular": ["segoeui.ttf", "DejaVuSans.ttf"],
    "semibold": ["seguisb.ttf", "DejaVuSans-Bold.ttf"],
    "bold": ["segoeuib.ttf", "DejaVuSans-Bold.ttf"],
}
FONT_DIRS = [
    Path(r"C:\Windows\Fonts"),
    Path("/usr/share/fonts/truetype/dejavu"),
    Path("/usr/share/fonts/truetype/liberation2"),
]

CHART_LABELS = {
    "PROVIDER_EXPORT_DUPLICATE": "Provider export duplicates",
    "PROVIDER_ONLY": "Unapplied provider receipts",
    "INTERNAL_ONLY": "Internal paid, no provider cash",
    "DUPLICATE_INTERNAL_ENTRY": "Duplicate internal postings",
    "DUPLICATE_PROVIDER_CAPTURE": "Duplicate provider captures",
    "CURRENCY_MISMATCH": "Currency mismatches",
    "AMOUNT_MISMATCH_FEE": "Processor fee not deducted",
    "AMOUNT_MISMATCH_UNEXPLAINED": "Other amount differences",
}


def font(kind: str, size: int) -> ImageFont.FreeTypeFont:
    for directory in FONT_DIRS:
        for filename in FONT_FILES[kind]:
            path = directory / filename
            if path.exists():
                return ImageFont.truetype(str(path), size=size)
    return ImageFont.load_default()


def money(value: float) -> str:
    return f"${value:,.2f}"


def draw_gradient_bar(draw: ImageDraw.ImageDraw, xy: tuple[int, int, int, int]) -> None:
    x0, y0, x1, y1 = xy
    if x1 <= x0:
        return
    bar = Image.new("RGB", (x1 - x0, y1 - y0))
    px = bar.load()
    start = (147, 197, 253)  # #93C5FD
    end = (29, 78, 216)  # #1D4ED8
    for x in range(x1 - x0):
        if x1 - x0 == 1:
            t = 1.0
        else:
            t = x / (x1 - x0 - 1)
        color = tuple(round(start[i] + (end[i] - start[i]) * t) for i in range(3))
        for y in range(y1 - y0):
            px[x, y] = color
    mask = Image.new("L", (x1 - x0, y1 - y0), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, x1 - x0 - 1, y1 - y0 - 1), radius=10, fill=255)
    draw._image.paste(bar, (x0, y0), mask)


def render() -> Path:
    metrics = json.loads((OUTPUT_DIR / "metrics.json").read_text(encoding="utf-8"))
    image = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(image)

    # Header
    tag_font = font("semibold", 19)
    title_font = font("bold", 48)
    subtitle_font = font("regular", 22)
    draw.text((72, 52), "DATA QUALITY  /  RECONCILIATION AUDIT", font=tag_font, fill=BLUE)
    draw.text((72, 90), "Payment Reconciliation & Data Quality Audit", font=title_font, fill=INK)
    draw.text(
        (72, 164),
        "Synthetic case study  ·  January–March 2026  ·  provider settlement export vs internal billing ledger",
        font=subtitle_font,
        fill=SLATE,
    )

    # KPI cards
    cards = [
        (str(metrics["business_order_count"]), "orders reconciled", "provider + internal keys"),
        (
            f"{(metrics['matched_exact'] + metrics['matched_with_1day_timing']) / metrics['business_order_count'] * 100:.1f}%",
            "clean inside tolerance",
            f"{metrics['matched_exact']} exact + {metrics['matched_with_1day_timing']} one-day timing",
        ),
        (
            str(metrics["review_required"]),
            "exceptions to review",
            f"{metrics['review_rate_pct']:.1f}% of orders",
        ),
        (money(metrics["estimated_exposure_usd"]), "estimated exposure", "sum of absolute exception values"),
    ]
    card_top, card_height, gap = 232, 166, 22
    card_w = (W - 144 - gap * 3) // 4
    label_font = font("semibold", 19)
    note_font = font("regular", 17)
    kpi_font = font("bold", 49)
    for index, (value, label, note) in enumerate(cards):
        x = 72 + index * (card_w + gap)
        draw.rounded_rectangle((x, card_top, x + card_w, card_top + card_height), radius=20, fill=PALE)
        draw.text((x + 26, card_top + 16), value, font=kpi_font, fill=DEEP)
        draw.text((x + 26, card_top + 91), label, font=label_font, fill=INK)
        draw.text((x + 26, card_top + 124), note, font=note_font, fill=SLATE)

    # Outcome mix: exact / timing / exceptions, using only blue tones.
    exact = metrics["matched_exact"]
    timing = metrics["matched_with_1day_timing"]
    review = metrics["review_required"]
    total = metrics["business_order_count"]
    draw.text((72, 431), "Outcome mix", font=font("semibold", 20), fill=INK)
    legend_font = font("regular", 18)
    legend_y = 434
    legend = [
        (DEEP, f"Exact match  {exact}"),
        (MID, f"One-day timing  {timing}"),
        (BLUE, f"Review  {review}"),
    ]
    lx = 620
    for color, text in legend:
        draw.ellipse((lx, legend_y + 7, lx + 12, legend_y + 19), fill=color)
        draw.text((lx + 20, legend_y), text, font=legend_font, fill=SLATE)
        lx += int(draw.textlength(text, font=legend_font)) + 58
    bar_x0, bar_x1, bar_y0, bar_y1 = 72, W - 72, 475, 499
    draw.rounded_rectangle((bar_x0, bar_y0, bar_x1, bar_y1), radius=12, fill=LIGHT)
    cursor = bar_x0
    for value, color, gap_px in [
        (exact, DEEP, 4),
        (timing, MID, 4),
        (review, BLUE, 0),
    ]:
        width = round((bar_x1 - bar_x0) * value / total)
        right = min(cursor + width - (gap_px if width > gap_px + 12 else 0), bar_x1)
        if right > cursor:
            draw.rounded_rectangle((cursor, bar_y0, right, bar_y1), radius=10, fill=color)
        cursor += width
    draw.text(
        (72, 517),
        f"After cleanup: provider net {money(metrics['provider_net_usd_after_ordinary_dedup'])}  ·  "
        f"internal booked {money(metrics['internal_booked_usd_after_ordinary_dedup'])}  ·  "
        f"net provider excess {money(metrics['net_provider_excess_usd'])}",
        font=font("semibold", 20),
        fill=DEEP,
    )

    # Left: exposure by exception type.
    draw.text((72, 580), "Where the exposure sits", font=font("bold", 29), fill=INK)
    draw.text((72, 620), "Estimated correction exposure by exception type (USD)", font=font("regular", 18), fill=SLATE)
    chart = []
    for status, label in CHART_LABELS.items():
        amount = float(metrics["status_exposure_usd"].get(status, 0))
        count = int(metrics["status_counts"].get(status, 0))
        if count:
            chart.append((status, label, count, amount))
    chart.sort(key=lambda item: item[3], reverse=True)
    max_amount = max(item[3] for item in chart)
    label_font_small = font("regular", 20)
    value_font = font("semibold", 20)
    count_font = font("regular", 17)
    for row, (_, label, count, amount) in enumerate(chart):
        y = 657 + row * 48
        draw.text((72, y), label, font=label_font_small, fill=INK)
        x0, x1_limit = 443, 787
        width = max(6, round((x1_limit - x0) * amount / max_amount))
        draw_gradient_bar(draw, (x0, y + 2, x0 + width, y + 25))
        draw.text((x1_limit + 28, y), money(amount), font=value_font, fill=DEEP)
        draw.text((x1_limit + 174, y + 2), f"{count} orders", font=count_font, fill=SLATE)

    # Right: grouped reading of the same 48 exceptions.
    panel_x, panel_top, panel_w, panel_h = 1120, 592, 608, 436
    draw.rounded_rectangle((panel_x, panel_top, panel_x + panel_w, panel_top + panel_h), radius=24, fill=PALE)
    px = panel_x + 32
    draw.text((px, panel_top + 26), "Patterns behind the gap", font=font("bold", 26), fill=DEEP)
    draw.text((px, panel_top + 68), "48 reviewed orders · grouped by control failure", font=font("regular", 17), fill=SLATE)
    def grouped(statuses: list[str]) -> tuple[int, float]:
        count = sum(int(metrics["status_counts"].get(status, 0)) for status in statuses)
        exposure = sum(float(metrics["status_exposure_usd"].get(status, 0)) for status in statuses)
        return count, round(exposure, 2)

    groups = [
        ("Duplicates & overstatement", *grouped([
            "PROVIDER_EXPORT_DUPLICATE", "DUPLICATE_PROVIDER_CAPTURE", "DUPLICATE_INTERNAL_ENTRY",
        ])),
        ("Missing on one side", *grouped(["PROVIDER_ONLY", "INTERNAL_ONLY"])),
        ("Value, fee & currency gaps", *grouped([
            "AMOUNT_MISMATCH_FEE", "AMOUNT_MISMATCH_UNEXPLAINED", "CURRENCY_MISMATCH",
        ])),
        ("Date policy only", *grouped(["DATE_MISMATCH"])),
    ]
    for i, (name, count, amount) in enumerate(groups):
        y = panel_top + 108 + i * 65
        draw.text((px, y), name, font=font("semibold", 21), fill=INK)
        draw.text((px, y + 27), f"{count} orders", font=font("regular", 17), fill=SLATE)
        draw.text((panel_x + panel_w - 32, y + 1), money(amount), font=font("bold", 23), fill=DEEP, anchor="ra")
    top_item = metrics["top_action_items"][0]
    draw.text((px, panel_top + panel_h - 65), f"Largest single item: {CHART_LABELS.get(top_item['status'], top_item['status']).lower()}",
              font=font("regular", 17), fill=SLATE)
    draw.text(
        (px, panel_top + panel_h - 40),
        f"{top_item['order_id']}  ·  {money(top_item['exposure_usd'])}",
        font=font("semibold", 19),
        fill=DEEP,
    )

    # Footer
    footer_font = font("regular", 17)
    draw.text(
        (72, 1110),
        "Synthetic data  ·  USD equivalents use illustrative 31-Mar-2026 rates  ·  SQLite + Python",
        font=footer_font,
        fill=SLATE,
    )
    draw.text(
        (72, 1140),
        "Full rules, evidence CSVs and ranked action queue: reconciliation-audit/README.md  ·  output/exception_action_queue.csv",
        font=font("regular", 16),
        fill=SLATE,
    )

    image.save(PREVIEW_PATH)
    return PREVIEW_PATH


if __name__ == "__main__":
    print(render())
