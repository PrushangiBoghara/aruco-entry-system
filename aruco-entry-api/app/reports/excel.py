from datetime import datetime
import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.chart import BarChart, Reference

from ..db.client import get_logs_collection


def generate_excel(date: str | None = None, file_name: str = "report.xlsx") -> str | None:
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

    with pd.ExcelWriter(file_name, engine="openpyxl") as writer:
        df.to_excel(writer, sheet_name="Raw Data", index=False)
        summary = df.groupby(["date", "action"]).size().unstack(fill_value=0).reset_index()
        summary.to_excel(writer, sheet_name="Daily Summary", index=False)

    wb = load_workbook(file_name)

    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="4CAF50", fill_type="solid")
    center = Alignment(horizontal="center")

    ws = wb["Raw Data"]
    for col in ws[1]:
        col.font = header_font
        col.fill = header_fill
        col.alignment = center
    for column in ws.columns:
        max_len = max(len(str(cell.value)) if cell.value else 0 for cell in column)
        ws.column_dimensions[column[0].column_letter].width = max_len + 4

    action_col_idx = list(df.columns).index("action") if "action" in df.columns else None
    if action_col_idx is not None:
        for row in ws.iter_rows(min_row=2):
            action = row[action_col_idx].value
            if action == "RETURNED":
                fill = PatternFill(start_color="C8E6C9", fill_type="solid")
            elif action == "REMOVED":
                fill = PatternFill(start_color="FFCDD2", fill_type="solid")
            else:
                continue
            for cell in row:
                cell.fill = fill
                cell.alignment = center

    ws.auto_filter.ref = ws.dimensions

    ws2 = wb["Daily Summary"]
    for col in ws2[1]:
        col.font = header_font
        col.fill = header_fill
        col.alignment = center
    for column in ws2.columns:
        max_len = max(len(str(cell.value)) if cell.value else 0 for cell in column)
        ws2.column_dimensions[column[0].column_letter].width = max_len + 4
    for row in ws2.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = center

    chart = BarChart()
    chart.title = "Daily REMOVED vs RETURNED"
    chart.y_axis.title = "Count"
    chart.x_axis.title = "Date"
    data_ref = Reference(
        ws2, min_col=2, max_col=ws2.max_column, min_row=1, max_row=ws2.max_row
    )
    categories = Reference(ws2, min_col=1, min_row=2, max_row=ws2.max_row)
    chart.add_data(data_ref, titles_from_data=True)
    chart.set_categories(categories)
    ws2.add_chart(chart, "F2")

    wb.save(file_name)
    return file_name
