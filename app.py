# venv\Scripts\activate
# cd aruco_entry_system
from flask import Flask, render_template, jsonify, request, send_file, session, redirect, url_for
from pymongo import MongoClient
from datetime import datetime
import pandas as pd
from report import generate_excel
from generate_pdf import generate_pdf

app = Flask(__name__)

# 🔐 Secret Key (Required for login session)
app.secret_key = "super_secret_key"

# 🔹 MongoDB connection
client = MongoClient("mongodb://localhost:27017/")
db = client["aruco_system"]
collection = db["logs"]


# =========================
# 🔐 LOGIN SYSTEM
# =========================
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        # 🔥 Static credentials (can upgrade later)
        if username == "Boghara Prushangi" and password == "abc@123":
            session["user"] = username
            return redirect(url_for("index"))
        else:
            return "Invalid Credentials"

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.pop("user", None)
    return redirect(url_for("login"))


# =========================
# 🏠 MAIN DASHBOARD (PROTECTED)
# =========================
@app.route("/")
def index():
    if "user" not in session:
        return redirect(url_for("login"))
    return render_template("index.html")


# =========================
# 🔹 API: LOGS (PROTECTED)
# =========================
@app.route("/api/logs")
def get_logs():
    if "user" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    date = request.args.get("date")
    query = {}

    if date:
        start = datetime.strptime(date, "%Y-%m-%d")
        end = start.replace(hour=23, minute=59, second=59)
        query["timestamp"] = {"$gte": start, "$lte": end}

    logs = list(collection.find(query).sort("timestamp", -1))

    for log in logs:
        log["_id"] = str(log["_id"])
        if "timestamp" in log:
            log["timestamp"] = log["timestamp"].isoformat()

    return jsonify(logs)


# =========================
# 📊 EXCEL DOWNLOAD (PROTECTED)
# =========================
@app.route("/download/excel")
def download_excel():
    if "user" not in session:
        return redirect(url_for("login"))

    date = request.args.get("date")

    file_name = generate_excel(date)

    if not file_name:
        return "No data available"

    return send_file(file_name, as_attachment=True)


# =========================
# 📄 PDF DOWNLOAD (PROTECTED)
# =========================
@app.route("/download/pdf")
def download_pdf():
    if "user" not in session:
        return redirect(url_for("login"))

    date = request.args.get("date")

    file_name = generate_pdf(date)

    if not file_name:
        return "No data available"

    return send_file(file_name, as_attachment=True)


# =========================
# 📈 ANALYTICS API (PROTECTED)
# =========================
@app.route("/api/analytics")
def analytics():
    if "user" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    from collections import Counter

    date = request.args.get("date")
    query = {}

    if date:
        start = datetime.strptime(date, "%Y-%m-%d")
        end = start.replace(hour=23, minute=59, second=59)
        query["timestamp"] = {"$gte": start, "$lte": end}

    logs = list(collection.find(query))

    hourly = Counter()
    unique_users = set()

    for log in logs:
        if "timestamp" in log:
            hour = log["timestamp"].hour
            hourly[hour] += 1

        if "marker_id" in log:
            unique_users.add(log["marker_id"])

    return jsonify({
        "hours": sorted(hourly.keys()),
        "counts": [hourly[h] for h in sorted(hourly.keys())],
        "unique_users": len(unique_users)
    })


# =========================
# 🚀 RUN APP
# =========================
if __name__ == "__main__":
    app.run(debug=True)