from flask import Blueprint, jsonify
from ..auth import login_required
from ..core import heartbeat as hb

bp = Blueprint("health", __name__, url_prefix="/api/health")


@bp.route("/detector")
@login_required
def detector_status():
    """Returns the current detector heartbeat status (online / offline / never_started)."""
    return jsonify(hb.detector_status())
