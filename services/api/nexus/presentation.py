"""Editable charts and speaker notes tied to a pinned workbook scenario."""

import io
from typing import Any

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches, Pt

from .decks import Outline
from .finance import Assumptions, forecast


def rgb(value: str) -> RGBColor:
    return RGBColor.from_string(value.lstrip("#").upper())  # type: ignore[no-any-return,no-untyped-call]


def label(
    slide: Any,
    x: float,
    y: float,
    w: float,
    h: float,
    text: str,
    size: int,
    color: str = "162332",
    bold: bool = False,
) -> Any:
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    frame = box.text_frame
    frame.word_wrap = True
    p = frame.paragraphs[0]
    p.text = text
    p.font.size = Pt(size)
    p.font.name = "Calibri"
    p.font.bold = bold
    p.font.color.rgb = rgb(color)
    return p


def series(slide: Any, values: list[float], labels: list[str], accent: str) -> None:
    data = CategoryChartData()  # type: ignore[no-untyped-call]
    data.categories = labels
    data.add_series("Projected INR", values)  # type: ignore[no-untyped-call]
    chart = slide.shapes.add_chart(
        XL_CHART_TYPE.COLUMN_CLUSTERED,
        Inches(0.65),
        Inches(2.1),
        Inches(12),
        Inches(4.16),
        data,
    ).chart
    chart.has_legend = False
    chart.has_title = False
    chart.font.size = Pt(12)
    chart.value_axis.has_major_gridlines = True
    chart.value_axis.tick_labels.number_format = "#,##0"
    chart.value_axis.maximum_scale = (
        max(0, max(values)) + max(1, max(map(abs, values))) * 0.2
    )
    chart.value_axis.minimum_scale = (
        min(0, min(values)) - max(1, max(map(abs, values))) * 0.1
    )
    plot = chart.plots[0]
    plot.has_data_labels = True
    plot.data_labels.number_format = "#,##0"
    plot.data_labels.font.size = Pt(10)
    plot.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
    for point, v in zip(chart.series[0].points, values, strict=True):
        point.format.fill.solid()
        point.format.fill.fore_color.rgb = rgb(accent if v >= 0 else "BE375A")


def build(outline: Outline, source: dict[str, Any], a: Assumptions) -> bytes:
    deck = Presentation()
    deck.slide_width = Inches(13.333)
    deck.slide_height = Inches(7.5)
    result = forecast(a)
    for i, title in enumerate(outline.titles):
        slide = deck.slides.add_slide(deck.slide_layouts[6])
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = rgb("101F35" if i == 0 else "F5F7FC")
        band = slide.shapes.add_shape(
            MSO_SHAPE.RECTANGLE, 0, 0, Inches(0.16), Inches(7.5)
        )
        band.fill.solid()
        band.fill.fore_color.rgb = rgb(outline.accent)
        band.line.fill.background()
        ink = "FFFFFF" if i == 0 else "142640"
        secondary = "8EECD9" if i == 0 else "4B5870"
        label(slide, 0.7, 0.34, 10, 0.45, outline.brand, 15, secondary, True)
        label(slide, 11.63, 0.34, 1.2, 0.45, f"0{i + 1} / 04", 13, secondary, True)
        label(
            slide,
            0.7,
            2.05 if i == 0 else 0.88,
            12,
            1.5 if i == 0 else 1.05,
            title,
            32 if i == 0 else 27,
            ink,
            True,
        )
        slide.notes_slide.notes_text_frame.text = outline.notes[i]
        if i == 0:
            label(slide, 0.7, 3.8, 11.9, 1.1, a.name, 21, "D2E5FF")
            label(
                slide,
                0.7,
                5,
                11.9,
                1.0,
                f"Month 12 closing cash     INR {result['monthly'][-1]:,}",
                24,
                "8EECD9",
                True,
            )
            footer = "HYPOTHETICAL PROJECTION    /    12 MONTHS    /    INR"
        elif i == 1:
            excerpt = " ".join(source["excerpt"].split())
            label(
                slide, 0.7, 2, 11.7, 3.2, excerpt, 15 if len(excerpt) > 300 else 20, ink
            )
            link = label(slide, 0.7, 5.55, 11.6, 0.9, source["title"], 16, ink, True)
            if not source["sample"]:
                link.runs[0].hyperlink.address = source["url"]
                slide.notes_slide.notes_text_frame.text += "\n" + source["url"]
            footer = (
                (
                    "SAMPLE DATA"
                    if source["sample"]
                    else "ENGLISH WIKIPEDIA   /   CC BY-SA 4.0"
                )
                + "    /    CHECKED "
                + source["checked"][:10]
            )
        elif i == 2:
            series(
                slide,
                result["monthly"],
                [f"M{m}" for m in range(1, 13)],
                outline.accent,
            )
            footer = "PROJECTED CLOSING CASH   /   INR   /   CASH FLOW!G5:G16"
        else:
            series(
                slide,
                result["sensitivity"],
                ["−20%", "−10%", "Base", "+10%", "+20%"],
                outline.accent,
            )
            footer = "PROJECTED MONTH 12 CASH   /   INR   /   SENSITIVITY!C5:C9"
        label(slide, 0.7, 6.84, 11.8, 0.4, footer, 12, secondary, True)
    data = io.BytesIO()
    deck.save(data)
    return data.getvalue()
