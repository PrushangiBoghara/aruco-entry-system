from database import collection
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER
import pandas as pd
from datetime import datetime


def generate_pdf(date=None):

    # =========================
    # 🔹 FETCH DATA (WITH FILTER)
    # =========================
    query = {}

    if date:
        start = datetime.strptime(date, "%Y-%m-%d")
        end = start.replace(hour=23, minute=59, second=59)
        query["timestamp"] = {"$gte": start, "$lte": end}

    data = list(collection.find(query, {"_id": 0}))

    if not data:
        return None

    df = pd.DataFrame(data)

    # =========================
    # 🔹 FORMAT DATA
    # =========================
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df["date"] = df["timestamp"].dt.strftime("%Y-%m-%d")
    df["time"] = df["timestamp"].dt.strftime("%H:%M:%S")

    df = df[["marker_id", "action", "date", "time"]]

    # =========================
    # 📊 SUMMARY
    # =========================
    total_in = (df["action"] == "IN").sum()
    total_out = (df["action"] == "OUT").sum()

    daily = df.groupby(["date", "action"]).size().unstack(fill_value=0)
    daily = daily.reset_index()

    # =========================
    # 📄 CREATE PDF
    # =========================
    pdf_file = "final_report.pdf"
    doc = SimpleDocTemplate(pdf_file, pagesize=A4)

    elements = []
    styles = getSampleStyleSheet()

    # =========================
    # 🎯 HEADER
    # =========================
    title_style = ParagraphStyle(
        name="TitleStyle",
        fontSize=18,
        alignment=TA_CENTER,
        spaceAfter=10,
    )

    subtitle_style = ParagraphStyle(
        name="SubTitleStyle",
        fontSize=12,
        alignment=TA_CENTER,
        textColor=colors.grey,
        spaceAfter=10
    )

    date_style = ParagraphStyle(
        name="DateStyle",
        fontSize=10,
        alignment=TA_CENTER,
        spaceAfter=20
    )

    elements.append(Paragraph("ARUCO ENTRY MONITORING SYSTEM REPORT", title_style))
    elements.append(Paragraph("Automated Entry / Exit Tracking Report", subtitle_style))

    current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    elements.append(Paragraph(f"Generated on: {current_time}", date_style))

    if date:
        elements.append(Paragraph(f"Filter Date: {date}", styles["Normal"]))
        elements.append(Spacer(1, 10))

    # =========================
    # 📊 SUMMARY TABLE
    # =========================
    summary_data = [
        ["Metric", "Count"],
        ["Total IN", total_in],
        ["Total OUT", total_out],
        ["Total Entries", len(df)]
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

    # =========================
    # 📅 DAILY TABLE
    # =========================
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

    # =========================
    # 📋 DETAILED LOGS
    # =========================
    table_data = [list(df.columns)] + df.values.tolist()

    table = Table(table_data, repeatRows=1)

    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.darkgreen),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
    ]))

    # Row coloring
    for i in range(1, len(table_data)):
        if table_data[i][1] == "IN":
            table.setStyle([("BACKGROUND", (0, i), (-1, i), colors.lightgreen)])
        elif table_data[i][1] == "OUT":
            table.setStyle([("BACKGROUND", (0, i), (-1, i), colors.pink)])

    elements.append(Paragraph("Detailed Logs", styles["Heading2"]))
    elements.append(table)

    # =========================
    # 🔹 BUILD PDF
    # =========================
    doc.build(elements)

    print("🔥 Professional PDF Generated")

    return pdf_file