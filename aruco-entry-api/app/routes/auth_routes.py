import os
from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from werkzeug.security import check_password_hash, generate_password_hash

bp = Blueprint("auth", __name__)


def _verify(username: str, password: str) -> bool:
    expected_user = os.environ.get("ADMIN_USER", "admin")
    pw_hash = os.environ.get("ADMIN_PASSWORD_HASH")
    plain_pw = os.environ.get("ADMIN_PASSWORD")

    if username != expected_user:
        return False
    if pw_hash:
        return check_password_hash(pw_hash, password)
    if plain_pw:
        return password == plain_pw
    return password == "admin"


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")
        if _verify(username, password):
            session["user"] = username
            return redirect(url_for("dashboard.index"))
        flash("Invalid credentials", "error")
        return render_template("auth/login.html"), 401
    return render_template("auth/login.html")


@bp.route("/logout")
def logout():
    session.pop("user", None)
    return redirect(url_for("auth.login"))


@bp.cli.command("hash-password")
def hash_password_cmd() -> None:
    import getpass
    pw = getpass.getpass("New password: ")
    print(generate_password_hash(pw))
