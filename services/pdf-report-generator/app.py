"""Build a PDF from ordered paragraphs, lists, and tables."""

from io import BytesIO
import math
from pathlib import Path
from xml.sax.saxutils import escape

from flask import Flask, jsonify, request, send_file
import reportlab
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

app = Flask(__name__)

# ReportLab includes this font, so no machine-specific font path is needed.
font = TTFont("ReportFont", str(Path(reportlab.__file__).parent / "fonts" / "Vera.ttf"))
pdfmetrics.registerFont(font)
body_style = ParagraphStyle("Body", fontName="ReportFont", fontSize=12, leading=16)
title_style = ParagraphStyle("Title", parent=body_style, fontSize=20, leading=26, spaceAfter=16)


def text(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a nonblank string.")
    # Reject characters the bundled font cannot display instead of losing text.
    if any(ord(char) not in font.face.charToGlyph for char in value if char not in "\n\r\t"):
        raise ValueError(f"{name} contains a character not supported by the report font.")
    return value


def paragraph(value, style=body_style):
    # Treat user content as plain text, not ReportLab markup.
    return Paragraph(escape(value).replace("\n", "<br/>"), style)


def validate_report(data):
    if not isinstance(data, dict):
        raise ValueError("Send a JSON object.")
    text(data.get("title"), "title")
    content = data.get("content")
    if not isinstance(content, list) or not content:
        raise ValueError("content must contain at least one paragraph, list, or table.")

    for index, block in enumerate(content, 1):
        name = f"content block {index}"
        if not isinstance(block, dict):
            raise ValueError(f"{name} must be an object.")
        kind = block.get("type")
        if kind == "paragraph":
            text(block.get("text"), f"{name} text")
        elif kind == "list":
            items = block.get("items")
            if not isinstance(items, list) or not items:
                raise ValueError(f"{name} items must be a nonempty list.")
            for item in items:
                text(item, f"{name} list item")
        elif kind == "table":
            fields, records = block.get("fields"), block.get("records")
            if not isinstance(fields, list) or not fields:
                raise ValueError(f"{name} fields must be a nonempty list.")
            for field in fields:
                text(field, f"{name} field")
            if len(set(fields)) != len(fields):
                raise ValueError(f"{name} fields must be unique.")
            if not isinstance(records, list) or not records:
                raise ValueError(f"{name} records must be a nonempty list.")
            for number, record in enumerate(records, 1):
                if not isinstance(record, dict):
                    raise ValueError(f"{name} record {number} must be an object.")
                for field in fields:
                    if field not in record or record[field] is None:
                        raise ValueError(f"{name} record {number} is missing field '{field}'.")
                    value = record[field]
                    if type(value) not in (str, int, float, bool):
                        raise ValueError(f"{name} record {number} field '{field}' must be text or a number.")
                    if isinstance(value, float) and not math.isfinite(value):
                        raise ValueError(f"{name} record {number} field '{field}' must be finite.")
                    text(str(value), f"{name} record {number} field '{field}'")
        else:
            raise ValueError(f"{name} type must be paragraph, list, or table.")


def build_report(data):
    # Widen pages when necessary so every table column has room for 12-point text.
    columns = max([len(block["fields"]) for block in data["content"]
                   if block["type"] == "table"] or [1])
    page_width = max(612, columns * 120 + 72)
    output = BytesIO()
    document = SimpleDocTemplate(output, pagesize=(page_width, 792),
                                 leftMargin=36, rightMargin=36, topMargin=36, bottomMargin=36,
                                 title=data["title"])
    story = [paragraph(data["title"], title_style)]
    for block in data["content"]:
        if block["type"] == "paragraph":
            story.append(paragraph(block["text"]))
        elif block["type"] == "list":
            for item in block["items"]:
                story.append(paragraph("- " + item))
        else:
            fields = block["fields"]
            rows = [[paragraph(field) for field in fields]]
            rows += [[paragraph(str(record[field])) for field in fields] for record in block["records"]]
            table = Table(rows, colWidths=[(page_width - 72) / len(fields)] * len(fields),
                          repeatRows=1, splitInRow=1)
            table.setStyle(TableStyle([
                ("GRID", (0, 0), (-1, -1), 0.6, colors.black),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#DBEAFE")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]))
            story.append(table)
        story.append(Spacer(1, 12))
    document.build(story)
    output.seek(0)
    return output


@app.post("/reports")
def create_report():
    data = request.get_json(silent=True)
    try:
        # Validate every record before generating any PDF data.
        validate_report(data)
    except ValueError as error:
        return jsonify(success=False, error=str(error)), 400
    return send_file(build_report(data), mimetype="application/pdf",
                     as_attachment=True, download_name="report.pdf")


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5011)
