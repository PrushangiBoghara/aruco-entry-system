from datetime import datetime
from .client import get_assets_collection

STATUS_IN_STORAGE = "in_storage"
STATUS_CHECKED_OUT = "checked_out"


def list_assets(active_only: bool = True) -> list[dict]:
    query = {"is_active": True} if active_only else {}
    assets = list(get_assets_collection().find(query).sort("asset_id", 1))
    for a in assets:
        a["_id"] = str(a["_id"])
        for k in ("registered_at", "last_event_at"):
            if a.get(k) and isinstance(a[k], datetime):
                a[k] = a[k].isoformat()
    return assets


def get_asset(asset_id: int) -> dict | None:
    asset = get_assets_collection().find_one({"asset_id": asset_id})
    if not asset:
        return None
    asset["_id"] = str(asset["_id"])
    for k in ("registered_at", "last_event_at"):
        if asset.get(k) and isinstance(asset[k], datetime):
            asset[k] = asset[k].isoformat()
    return asset


def create_asset(data: dict) -> dict:
    doc = {
        "asset_id": int(data["asset_id"]),
        "name": data.get("name", "").strip(),
        "category": data.get("category", "").strip(),
        "serial_number": data.get("serial_number", "").strip(),
        "description": data.get("description", "").strip(),
        "owner": data.get("owner", "").strip(),
        "notes": data.get("notes", "").strip(),
        "registered_at": datetime.now(),
        "is_active": True,
        "current_status": STATUS_IN_STORAGE,
        "last_event_at": None,
    }
    get_assets_collection().insert_one(doc)
    return doc


def update_asset(asset_id: int, data: dict) -> bool:
    fields = {}
    for key in ("name", "category", "serial_number", "description", "owner", "notes"):
        if key in data:
            fields[key] = data[key].strip() if isinstance(data[key], str) else data[key]
    if not fields:
        return False
    result = get_assets_collection().update_one(
        {"asset_id": asset_id}, {"$set": fields}
    )
    return result.modified_count > 0


def soft_delete_asset(asset_id: int) -> bool:
    result = get_assets_collection().update_one(
        {"asset_id": asset_id}, {"$set": {"is_active": False}}
    )
    return result.modified_count > 0


def update_status(asset_id: int, status: str) -> None:
    get_assets_collection().update_one(
        {"asset_id": asset_id},
        {"$set": {"current_status": status, "last_event_at": datetime.now()}},
    )


def count_checked_out() -> int:
    return get_assets_collection().count_documents(
        {"is_active": True, "current_status": STATUS_CHECKED_OUT}
    )


def asset_id_exists(asset_id: int) -> bool:
    return get_assets_collection().count_documents({"asset_id": asset_id}) > 0


def next_available_asset_id(min_id: int = 0, max_id: int = 49) -> int | None:
    used_ids = set(
        get_assets_collection().distinct(
            "asset_id",
            {"asset_id": {"$gte": min_id, "$lte": max_id}},
        )
    )
    for asset_id in range(min_id, max_id + 1):
        if asset_id not in used_ids:
            return asset_id
    return None
