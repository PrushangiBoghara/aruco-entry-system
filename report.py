from database import collection
import pandas as pd
from datetime import datetime
from openpyxl import load_workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.chart import BarChart, Reference


def generate_excel(date=None):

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

    file_name = "report.xlsx"

    # =========================
    # 💾 SAVE DATA
    # =========================
    with pd.ExcelWriter(file_name, engine="openpyxl") as writer:
        df.to_excel(writer, sheet_name="Raw Data", index=False)

        summary = df.groupby(["date", "action"]).size().unstack(fill_value=0)
        summary = summary.reset_index()
        summary.to_excel(writer, sheet_name="Daily Summary", index=False)

    wb = load_workbook(file_name)

    # =========================
    # 🎨 COMMON STYLES
    # =========================
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="4CAF50", fill_type="solid")
    center_align = Alignment(horizontal="center")

    # =========================
    # 📋 RAW DATA STYLING
    # =========================
    ws = wb["Raw Data"]

    for col in ws[1]:
        col.font = header_font
        col.fill = header_fill
        col.alignment = center_align

    for column in ws.columns:
        max_len = max(len(str(cell.value)) if cell.value else 0 for cell in column)
        ws.column_dimensions[column[0].column_letter].width = max_len + 4

    for row in ws.iter_rows(min_row=2):
        action = row[1].value

        if action == "IN":
            fill = PatternFill(start_color="C8E6C9", fill_type="solid")
        elif action == "OUT":
            fill = PatternFill(start_color="FFCDD2", fill_type="solid")
        else:
            continue

        for cell in row:
            cell.fill = fill
            cell.alignment = center_align

    ws.auto_filter.ref = ws.dimensions

    # =========================
    # 📊 SUMMARY + CHART
    # =========================
    ws2 = wb["Daily Summary"]

    for col in ws2[1]:
        col.font = header_font
        col.fill = header_fill
        col.alignment = center_align

    for column in ws2.columns:
        max_len = max(len(str(cell.value)) if cell.value else 0 for cell in column)
        ws2.column_dimensions[column[0].column_letter].width = max_len + 4

    for row in ws2.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = center_align

    # 🔹 Chart
    chart = BarChart()
    chart.title = "Daily IN vs OUT"
    chart.y_axis.title = "Count"
    chart.x_axis.title = "Date"

    data_ref = Reference(ws2, min_col=2, max_col=ws2.max_column,
                         min_row=1, max_row=ws2.max_row)

    categories = Reference(ws2, min_col=1, min_row=2,
                           max_row=ws2.max_row)

    chart.add_data(data_ref, titles_from_data=True)
    chart.set_categories(categories)

    ws2.add_chart(chart, "E2")

    # =========================
    # 💾 SAVE FILE
    # =========================
    wb.save(file_name)

    print("🔥 Excel Report Generated")

    return file_name