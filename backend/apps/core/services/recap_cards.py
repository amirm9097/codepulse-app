"""Render a shareable recap card as a PNG with Pillow.

Only the fields the user selects are drawn. Emails, bios, and private data are
never part of a recap, so they cannot leak into a shared card.
"""
import io

from PIL import Image, ImageDraw, ImageFont

from .recaps import RECAP_FIELDS

BACKGROUND = (11, 15, 14)
CARD = (17, 23, 21)
TEXT = (235, 244, 240)
MUTED = (140, 158, 150)
ACCENT = (52, 211, 153)
WIDTH = 1080
HEIGHT = 1080


def _font(size):
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # older Pillow
        return ImageFont.load_default()


def _row_value(recap, field):
    if field == "solved":
        return str(recap["solved"]), "problems solved"
    if field == "attempted":
        return str(recap["attempted"]), "attempts recorded"
    if field == "acceptance":
        value = recap["acceptance"]
        return (f"{value}%" if value is not None else "—"), "acceptance on tracked work"
    if field == "rating":
        change = recap["rating"]["change"]
        end = recap["rating"]["end"]
        if end is None:
            return "—", "no rated contest this period"
        sign = "+" if change and change > 0 else ""
        return f"{end} ({sign}{change})", "rating at period end"
    if field == "contests":
        return str(recap["contests"]["count"]), "contests completed"
    if field == "workout":
        return str(recap["stages"]["workout"]), "workout stages"
    if field == "challenger":
        return str(recap["stages"]["challenger"]), "challenger stages"
    if field == "bonus":
        return str(recap["stages"]["bonus"]), "bonus stages"
    if field == "battles":
        return (
            f"{recap['competition']['battles_won']}/{recap['competition']['battles_played']}",
            "battles won / played",
        )
    if field == "trophies":
        return str(recap["competition"]["trophies"]), "trophies earned"
    return None, None


def render_recap_card(user, recap, fields=None, show_name=True):
    selected = [field for field in (fields or ["solved", "attempted", "acceptance", "rating"])
                if field in RECAP_FIELDS]
    image = Image.new("RGB", (WIDTH, HEIGHT), BACKGROUND)
    draw = ImageDraw.Draw(image)
    draw.rectangle([0, 0, WIDTH, 12], fill=ACCENT)
    draw.rounded_rectangle([48, 64, WIDTH - 48, HEIGHT - 64], radius=28, fill=CARD)

    title_font = _font(54)
    subtitle_font = _font(26)
    label_font = _font(30)
    value_font = _font(40)
    small_font = _font(24)

    draw.text((92, 118), "CODEPULSE", font=subtitle_font, fill=ACCENT)
    draw.text((92, 166), recap["label"], font=title_font, fill=TEXT)
    draw.text((92, 236), f"{recap['start']} to {recap['end']}", font=subtitle_font, fill=MUTED)
    if show_name:
        name = (getattr(getattr(user, "profile", None), "display_name", "") or user.username)[:32]
        draw.text((92, 280), name, font=label_font, fill=TEXT)

    y = 360
    for field in selected:
        value, description = _row_value(recap, field)
        if value is None:
            continue
        draw.text((92, y), value, font=value_font, fill=ACCENT)
        draw.text((92, y + 54), description, font=small_font, fill=MUTED)
        y += 128
        if y > 840:
            break

    draw.text((92, HEIGHT - 140), "Built from verified CODEPULSE records.", font=small_font, fill=MUTED)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()
