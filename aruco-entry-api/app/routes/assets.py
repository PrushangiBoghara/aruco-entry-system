import os

from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, abort, send_file, session
from ..auth import login_required
from ..core import markers
from ..db import assets as assets_db
from ..db import logs as logs_db

bp = Blueprint("assets", __name__)


# Mirrors core.tracker constants — duplicated here so the routes module
# does not need to import OpenCV (which core.tracker pulls in transitively).
ACTION_REMOVED = "REMOVED"
ACTION_RETURNED = "RETURNED"


@bp.route("/assets")
@login_required
def list_view():
    assets = assets_db.list_assets(active_only=True)
    return render_template("assets/list.html", assets=assets)


@bp.route("/assets/new", methods=["GET", "POST"])
@login_required
def new():
    if request.method == "POST":
        form_data = request.form.to_dict()
        try:
            next_asset_id = assets_db.next_available_asset_id()
            requested_asset_id = form_data.get("asset_id")
            if not requested_asset_id and next_asset_id is None:
                flash("All ArUco marker IDs (0-49) are already assigned.", "error")
                return render_template(
                    "assets/form.html",
                    asset=form_data,
                    mode="new",
                    next_asset_id=None,
                )
            asset_id = int(requested_asset_id or next_asset_id)
        except (KeyError, TypeError, ValueError):
            flash("Asset ID must be an integer (0-49 for DICT_4X4_50).", "error")
            return render_template(
                "assets/form.html",
                asset=form_data,
                mode="new",
                next_asset_id=assets_db.next_available_asset_id(),
            )

        if asset_id < markers.MARKER_MIN_ID or asset_id > markers.MARKER_MAX_ID:
            flash("Asset ID must be between 0 and 49 for DICT_4X4_50.", "error")
            return render_template(
                "assets/form.html",
                asset=form_data,
                mode="new",
                next_asset_id=assets_db.next_available_asset_id(),
            )

        if assets_db.asset_id_exists(asset_id):
            flash(f"Asset ID {asset_id} already exists.", "error")
            return render_template(
                "assets/form.html",
                asset=form_data,
                mode="new",
                next_asset_id=assets_db.next_available_asset_id(),
            )

        form_data["asset_id"] = asset_id
        assets_db.create_asset(form_data)
        try:
            markers.ensure_marker_image(asset_id, form_data.get("name"))
            flash(f"Asset #{asset_id} registered and marker created.", "success")
        except Exception as exc:
            flash(f"Asset #{asset_id} registered, but marker creation failed: {exc}", "error")
        return redirect(url_for("assets.list_view"))

    return render_template(
        "assets/form.html",
        asset=None,
        mode="new",
        next_asset_id=assets_db.next_available_asset_id(),
    )


@bp.route("/assets/<int:asset_id>")
@login_required
def detail(asset_id: int):
    asset = assets_db.get_asset(asset_id)
    if not asset:
        abort(404)
    history = logs_db.query_logs_for_asset(asset_id)
    return render_template("assets/detail.html", asset=asset, history=history)


@bp.route("/assets/<int:asset_id>/edit", methods=["GET", "POST"])
@login_required
def edit(asset_id: int):
    asset = assets_db.get_asset(asset_id)
    if not asset:
        abort(404)

    if request.method == "POST":
        assets_db.update_asset(asset_id, request.form)
        try:
            markers.ensure_marker_image(asset_id, request.form.get("name"), overwrite=True)
        except Exception as exc:
            flash(f"Asset updated, but marker refresh failed: {exc}", "error")
            return redirect(url_for("assets.detail", asset_id=asset_id))
        flash("Asset updated.", "success")
        return redirect(url_for("assets.detail", asset_id=asset_id))

    return render_template("assets/form.html", asset=asset, mode="edit")


@bp.route("/assets/<int:asset_id>/delete", methods=["POST"])
@login_required
def delete(asset_id: int):
    if assets_db.soft_delete_asset(asset_id):
        flash(f"Asset #{asset_id} archived.", "success")
    else:
        flash(f"Asset #{asset_id} not found.", "error")
    return redirect(url_for("assets.list_view"))


@bp.route("/assets/<int:asset_id>/check-out", methods=["POST"])
@login_required
def manual_check_out(asset_id: int):
    """Manual checkout — fallback when the camera detector is unavailable."""
    asset = assets_db.get_asset(asset_id)
    if not asset:
        abort(404)

    if asset.get("current_status") == assets_db.STATUS_CHECKED_OUT:
        flash(f"{asset['name']} is already checked out.", "error")
        return redirect(url_for("assets.detail", asset_id=asset_id))

    operator = session.get("user")
    logs_db.log_event(
        asset_id, ACTION_REMOVED, asset.get("name"),
        source=logs_db.SOURCE_MANUAL, operator=operator,
    )
    assets_db.update_status(asset_id, assets_db.STATUS_CHECKED_OUT)
    flash(f"{asset['name']} checked out (manual entry).", "success")
    return redirect(url_for("assets.detail", asset_id=asset_id))


@bp.route("/assets/<int:asset_id>/return", methods=["POST"])
@login_required
def manual_return(asset_id: int):
    """Manual return — fallback when the camera detector is unavailable."""
    asset = assets_db.get_asset(asset_id)
    if not asset:
        abort(404)

    if asset.get("current_status") == assets_db.STATUS_IN_STORAGE:
        flash(f"{asset['name']} is already in storage.", "error")
        return redirect(url_for("assets.detail", asset_id=asset_id))

    operator = session.get("user")
    logs_db.log_event(
        asset_id, ACTION_RETURNED, asset.get("name"),
        source=logs_db.SOURCE_MANUAL, operator=operator,
    )
    assets_db.update_status(asset_id, assets_db.STATUS_IN_STORAGE)
    flash(f"{asset['name']} returned (manual entry).", "success")
    return redirect(url_for("assets.detail", asset_id=asset_id))


@bp.route("/assets/<int:asset_id>/marker")
@login_required
def download_marker(asset_id: int):
    asset = assets_db.get_asset(asset_id)
    if not asset:
        abort(404)

    marker_path = markers.ensure_marker_image(asset_id, asset.get("name"))
    return send_file(
        marker_path,
        as_attachment=True,
        download_name=os.path.basename(marker_path),
        mimetype="image/png",
    )


@bp.route("/api/assets")
@login_required
def api_list():
    return jsonify(assets_db.list_assets(active_only=True))
