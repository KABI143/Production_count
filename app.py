from flask import Flask, render_template, request, jsonify, redirect
import time
from datetime import datetime

app = Flask(__name__)

# ---------------- Data -------------------
production_data = {
    "current_item": "",
    "time_in_sec": 0,
    "count": 0,
    "start_time": None,
    "running": False,
    "target_count": 0,
    "items_queue": []   # List of items with seconds and target_count
}

report_history = []  # stores production sessions

# Shift timings
shifts = {
    "A": (6, 14),     # 6 AM - 2 PM
    "B": (14, 22),    # 2 PM - 10 PM
    "C": (22, 6)      # 10 PM - 6 AM
}

# ---------------- ROUTES -------------------

# Dashboard
@app.route("/")
def dashboard():
    return render_template("dashboard.html", data=production_data)

# Settings page
@app.route("/settings")
def settings():
    return render_template("settings.html", production_data=production_data)

# Save settings
@app.route("/save_settings", methods=["POST"])
def save_settings():
    item = request.form["item"]
    seconds = int(request.form["seconds"])
    total_count = int(request.form["total_count"])

    production_data["items_queue"].append({
        "item": item,
        "seconds": seconds,
        "target_count": total_count
    })

    # Set first item if not set already
    if not production_data["current_item"]:
        first = production_data["items_queue"][0]
        production_data["current_item"] = first["item"]
        production_data["time_in_sec"] = first["seconds"]
        production_data["target_count"] = first["target_count"]
        production_data["count"] = 0

    return redirect("/settings")

# Start production
@app.route("/start", methods=["POST"])
def start():
    if not production_data["running"] and production_data["current_item"]:
        production_data["start_time"] = time.time()
        production_data["running"] = True
    return jsonify({"status": "started"})

# Stop production
@app.route("/stop", methods=["POST"])
def stop():
    production_data["running"] = False
    return jsonify({"status": "stopped"})

# ---------------- UPDATE FUNCTION (FINAL) -------------------
@app.route("/update")
def update():
    elapsed_seconds = 0

    if production_data["running"] and production_data["time_in_sec"] > 0:

        elapsed_seconds = int(time.time() - production_data["start_time"])
        count = elapsed_seconds // production_data["time_in_sec"]

        # Target reached
        if count >= production_data["target_count"]:

            start_time_dt = datetime.fromtimestamp(production_data["start_time"])
            stop_time_dt = datetime.now()

            # Detect shift
            start_hour = start_time_dt.hour
            shift_name = "C"

            for s, (h_start, h_end) in shifts.items():
                if h_start < h_end:    # normal shift
                    if h_start <= start_hour < h_end:
                        shift_name = s
                else:   # overnight shift (C shift)
                    if start_hour >= h_start or start_hour < h_end:
                        shift_name = s

            # Save report
            report_history.append({
                "item": production_data["current_item"],
                "seconds_per_item": production_data["time_in_sec"],
                "count": production_data["target_count"],
                "start_time": start_time_dt.strftime("%Y-%m-%d %H:%M:%S"),
                "stop_time": stop_time_dt.strftime("%Y-%m-%d %H:%M:%S"),
                "total_seconds": production_data["target_count"] * production_data["time_in_sec"],
                "shift": shift_name
            })

            # Move to next item
            if production_data["items_queue"]:
                production_data["items_queue"].pop(0)

            if production_data["items_queue"]:
                nxt = production_data["items_queue"][0]
                production_data["current_item"] = nxt["item"]
                production_data["time_in_sec"] = nxt["seconds"]
                production_data["target_count"] = nxt["target_count"]
                production_data["count"] = 0
                production_data["start_time"] = time.time()

            else:
                # No more items
                production_data["running"] = False
                production_data["count"] = production_data["target_count"]

        else:
            production_data["count"] = count

    # FINAL JSON OUTPUT FOR DASHBOARD
    return jsonify({
        "current_item": production_data["current_item"],
        "time_in_sec": production_data["time_in_sec"],           # Seconds per item
        "count": production_data["count"],                       # Live count
        "target_count": production_data["target_count"],
        "elapsed_seconds": elapsed_seconds,                      # Elapsed time
        "running": production_data["running"]
    })

# ---------------- REPORT PAGE -------------------
@app.route("/report", methods=["GET"])
def report():
    filtered_reports = report_history

    from_date = request.args.get("from_date")
    to_date = request.args.get("to_date")
    report_type = request.args.get("report_type")
    month_filter = request.args.get("month")
    shift_filter = request.args.get("shift")

    # Date filter
    if from_date and to_date:
        filtered_reports = [
            r for r in filtered_reports
            if from_date <= r["start_time"][:10] <= to_date
        ]

    # Month filter
    if report_type == "month" and month_filter:
        filtered_reports = [r for r in filtered_reports if r["start_time"][:7] == month_filter]

    # Shift filter
    if report_type == "shift" and shift_filter:
        filtered_reports = [r for r in filtered_reports if r.get("shift") == shift_filter]

    return render_template("report.html", reports=filtered_reports, report_type=report_type)

# ---------------- RUN -------------------
if __name__ == "__main__":
    app.run(debug=True)
