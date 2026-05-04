from flask import Blueprint, jsonify, request
from ..auth import login_required
from ..db import logs as logs_db

bp = Blueprint("logs", __name__, url_prefix="/api")


@bp.route("/logs")
@login_required
def get_logs():
    date = request.args.get("date")
    return jsonify(logs_db.query_logs(date))
