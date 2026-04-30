from pymongo import MongoClient
from datetime import datetime

client = MongoClient("mongodb://localhost:27017/")

db = client["aruco_system"]
collection = db["logs"]


def log_event(marker_id, action):
    data = {
        "marker_id": marker_id,
        "action": action,
        "timestamp": datetime.now()   
    }

    collection.insert_one(data)
    print("Saved:", data)