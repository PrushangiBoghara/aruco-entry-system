from flask import Blueprint, request, send_file
from ..auth import login_required
from ..reports.excel import generate_excel
from ..reports.pdf import generate_pdf

bp = Blueprint("reports", __name__, url_prefix="/download")


@bp.route("/excel")
@login_required
def download_excel():
    date = request.args.get("date")
    file_name = generate_excel(date)
    if not file_name:
        return "No data available", 404
    return send_file(file_name, as_attachment=True)


@bp.route("/pdf")
@login_required
def download_pdf():
    date = request.args.get("date")
    file_name = generate_pdf(date)
    if not file_name:
        return "No data available", 404
    return send_file(file_name, as_attachment=True)
