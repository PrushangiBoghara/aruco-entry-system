from flask import Blueprint, jsonify, request
from ..auth import login_required
from ..db import logs as logs_db

bp = Blueprint("analytics", __name__, url_prefix="/api")


@bp.route("/analytics")
@login_required
def analytics():
    date = request.args.get("date")
    return jsonify(logs_db.query_analytics(date))
