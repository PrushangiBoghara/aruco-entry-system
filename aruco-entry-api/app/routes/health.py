from flask import Blueprint, jsonify
from ..auth import login_required
from ..core import heartbeat as hb

bp = Blueprint("health", __name__, url_prefix="/api/health")


@bp.route("/detector")
@login_required
def detector_status():
    return jsonify(hb.detector_status())


@bp.route("/detector/stop", methods=["POST"])
@login_required
def stop_detector():
    success, message = hb.stop_detector()
    return jsonify({"success": success, "message": message}), (200 if success else 400)


@bp.route("/detector/start", methods=["POST"])
@login_required
def start_detector():
    success, message = hb.start_detector()
    return jsonify({"success": success, "message": message}), (200 if success else 400)
