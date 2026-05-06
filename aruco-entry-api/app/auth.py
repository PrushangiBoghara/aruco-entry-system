from functools import wraps
from flask import session, redirect, url_for, jsonify, request


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if "user" not in session:
            if request.path.startswith("/api/"):
                return jsonify({"error": "Unauthorized"}), 401
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)
    return wrapper
