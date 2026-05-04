from datetime import datetime
import pandas as pd
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER

from ..db.client import get_logs_collection


def generate_pdf(date: str | None = None, file_name: str = "final_report.pdf") -> str | None:
    query = {}
    if date:
        start = datetime.strptime(date, "%Y-%m-%d")
        end = start.replace(hour=23, minute=59, second=59)
        query["timestamp"] = {"$gte": start, "$lte": end}

    data = list(get_logs_collection().find(query, {"_id": 0}))
    if not data:
        return None

    df = pd.DataFrame(data)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df["date"] = df["timestamp"].dt.strftime("%Y-%m-%d")
    df["time"] = df["timestamp"].dt.strftime("%H:%M:%S")

    columns = ["asset_id", "asset_name", "action", "date", "time"]
    df = df[[c for c in columns if c in df.columns]]

    total_removed = (df["action"] == "REMOVED").sum()
    total_returned = (df["action"] == "RETURNED").sum()

    daily = df.groupby(["date", "action"]).size().unstack(fill_value=0).reset_index()

    doc = SimpleDocTemplate(file_name, pagesize=A4)
    elements: list = []
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(name="Title", fontSize=18, alignment=TA_CENTER, spaceAfter=10)
    subtitle_style = ParagraphStyle(
        name="Subtitle", fontSize=12, alignment=TA_CENTER, textColor=colors.grey, spaceAfter=10
    )
    date_style = ParagraphStyle(name="Date", fontSize=10, alignment=TA_CENTER, spaceAfter=20)

    elements.append(Paragraph("WORKSHOP ASSET TRACKING REPORT", title_style))
    elements.append(Paragraph("Tool checkout / return activity log", subtitle_style))
    elements.append(
        Paragraph(f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", date_style)
    )

    if date:
        elements.append(Paragraph(f"Filter Date: {date}", styles["Normal"]))
        elements.append(Spacer(1, 10))

    summary_data = [
        ["Metric", "Count"],
        ["Total REMOVED (checked out)", total_removed],
        ["Total RETURNED (checked in)", total_returned],
        ["Total Events", len(df)],
    ]
    summary_table = Table(summary_data)
    summary_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.green),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("GRID", (0, 0), (-1, -1), 1, colors.black),
    ]))
    elements.append(Paragraph("Summary", styles["Heading2"]))
    elements.append(summary_table)
    elements.append(Spacer(1, 20))

    daily_data = [list(daily.columns)] + daily.values.tolist()
    daily_table = Table(daily_data)
    daily_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.blue),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("GRID", (0, 0), (-1, -1), 1, colors.black),
    ]))
    elements.append(Paragraph("Daily Report", styles["Heading2"]))
    elements.append(daily_table)
    elements.append(Spacer(1, 20))

    table_data = [list(df.columns)] + df.values.tolist()
    table = Table(table_data, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.darkgreen),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
    ]))

    action_col_idx = list(df.columns).index("action") if "action" in df.columns else None
    if action_col_idx is not None:
        for i in range(1, len(table_data)):
            if table_data[i][action_col_idx] == "RETURNED":
                table.setStyle([("BACKGROUND", (0, i), (-1, i), colors.lightgreen)])
            elif table_data[i][action_col_idx] == "REMOVED":
                table.setStyle([("BACKGROUND", (0, i), (-1, i), colors.pink)])

    elements.append(Paragraph("Detailed Events", styles["Heading2"]))
    elements.append(table)

    doc.build(elements)
    return file_name
