import os
from pymongo import MongoClient
from pymongo.database import Database

_client: MongoClient | None = None
_db: Database | None = None


def get_client() -> MongoClient:
    global _client
    if _client is None:
        uri = os.environ.get("MONGO_URI", "mongodb://localhost:27017/")
        _client = MongoClient(uri)
    return _client


def get_db() -> Database:
    global _db
    if _db is None:
        name = os.environ.get("MONGO_DB", "aruco_system")
        _db = get_client()[name]
    return _db


def get_logs_collection():
    return get_db()["logs"]


def get_assets_collection():
    return get_db()["assets"]
