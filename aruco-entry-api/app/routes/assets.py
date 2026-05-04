from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, abort
from ..auth import login_required
from ..db import assets as assets_db
from ..db import logs as logs_db

bp = Blueprint("assets", __name__)


@bp.route("/assets")
@login_required
def list_view():
    assets = assets_db.list_assets(active_only=True)
    return render_template("assets/list.html", assets=assets)


@bp.route("/assets/new", methods=["GET", "POST"])
@login_required
def new():
    if request.method == "POST":
        try:
            asset_id = int(request.form["asset_id"])
        except (KeyError, ValueError):
            flash("Asset ID must be an integer (1-49 for DICT_4X4_50).", "error")
            return render_template("assets/form.html", asset=None, mode="new")

        if assets_db.asset_id_exists(asset_id):
            flash(f"Asset ID {asset_id} already exists.", "error")
            return render_template("assets/form.html", asset=request.form, mode="new")

        assets_db.create_asset(request.form)
        flash(f"Asset #{asset_id} registered.", "success")
        return redirect(url_for("assets.list_view"))

    return render_template("assets/form.html", asset=None, mode="new")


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


@bp.route("/api/assets")
@login_required
def api_list():
    return jsonify(assets_db.list_assets(active_only=True))
