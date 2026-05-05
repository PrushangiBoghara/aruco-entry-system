from datetime import datetime
from collections import Counter
from .client import get_logs_collection

SOURCE_AUTO = "auto"      # Camera-detected event
SOURCE_MANUAL = "manual"  # Operator-logged event from the dashboard


def log_event(
    asset_id: int,
    action: str,
    asset_name: str | None = None,
    source: str = SOURCE_AUTO,
    operator: str | None = None,
) -> dict:
    doc = {
        "asset_id": asset_id,
        "action": action,
        "asset_name": asset_name,
        "source": source,
        "operator": operator,
        "timestamp": datetime.now(),
    }
    get_logs_collection().insert_one(doc)
    return doc


def query_logs(date: str | None = None) -> list[dict]:
    query = {}
    if date:
        start = datetime.strptime(date, "%Y-%m-%d")
        end = start.replace(hour=23, minute=59, second=59)
        query["timestamp"] = {"$gte": start, "$lte": end}

    logs = list(get_logs_collection().find(query).sort("timestamp", -1))

    for log in logs:
        log["_id"] = str(log["_id"])
        if "timestamp" in log:
            log["timestamp"] = log["timestamp"].isoformat()

    return logs


def query_logs_for_asset(asset_id: int) -> list[dict]:
    logs = list(
        get_logs_collection()
        .find({"asset_id": asset_id})
        .sort("timestamp", -1)
    )
    for log in logs:
        log["_id"] = str(log["_id"])
        if "timestamp" in log:
            log["timestamp"] = log["timestamp"].isoformat()
    return logs


def query_analytics(date: str | None = None) -> dict:
    query = {}
    if date:
        start = datetime.strptime(date, "%Y-%m-%d")
        end = start.replace(hour=23, minute=59, second=59)
        query["timestamp"] = {"$gte": start, "$lte": end}

    logs = list(get_logs_collection().find(query))

    hourly: Counter = Counter()
    unique_assets: set = set()

    for log in logs:
        if "timestamp" in log:
            hourly[log["timestamp"].hour] += 1
        if "asset_id" in log:
            unique_assets.add(log["asset_id"])

    return {
        "hours": sorted(hourly.keys()),
        "counts": [hourly[h] for h in sorted(hourly.keys())],
        "unique_assets": len(unique_assets),
    }
