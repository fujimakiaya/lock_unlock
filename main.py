from flask import Flask, request, jsonify
import firebase_admin
from firebase_admin import credentials, firestore
from datetime import datetime
from datetime import datetime, timedelta, timezone

app = Flask(__name__)

# Firebase初期化
if not firebase_admin._apps:
    cred = credentials.Certificate("firebase_key.json")
    firebase_admin.initialize_app(cred)
db = firestore.client()


# ロックをかける
def update_lock(app_id: int, record_id: int):
    docs = (
        db.collection("record_locks")
        .where("app_id", "==", app_id)
        .where("record_id", "==", record_id)
        .stream()
    )
    docs_list = list(docs)
    if not docs_list:
        db.collection("record_locks").add(
            {
                "app_id": app_id,
                "record_id": record_id,
                "locked_status": True,
                "locked_at": firestore.SERVER_TIMESTAMP,
            }
        )
        return {"status": "locked", "message": "new record locked"}

    doc = docs_list[0]
    data = doc.to_dict()

    # 時間判定処理
    locked_at = data.get("locked_at")
    now = datetime.now(timezone.utc)

    # locked_atがNoneならすぐロック可能とする
    expired = False
    if locked_at is None:
        expired = True
    elif isinstance(locked_at, datetime):
        if now - locked_at > timedelta(hours=1):
            expired = True

    if not data.get("locked_status", False) or expired:
        doc.reference.update(
            {"locked_status": True, "locked_at": firestore.SERVER_TIMESTAMP}
        )
        return {"status": "locked", "message": "The record has been (re)locked."}
    else:
        return {"status": "already_locked", "message": "Already locked."}


# ロックを外す
def release_lock(app_id: int, record_id: int):
    docs = (
        db.collection("record_locks")
        .where("app_id", "==", app_id)
        .where("record_id", "==", record_id)
        .stream()
    )
    docs_list = list(docs)
    if not docs_list:
        return {
            "status": "no_record",
            "message": "The specified record does not exist.",
        }
    doc = docs_list[0]
    data = doc.to_dict()
    if data.get("locked_status", True):
        doc.reference.update(
            {"locked_status": False, "locked_at": firestore.DELETE_FIELD}
        )
        return {"status": "unlocked", "message": "The lock has been released."}
    else:
        return {"status": "not_locked", "message": "Not locked."}


@app.route("/test", methods=["GET"])
def test():
    return "Hello"


# ロックをかける
@app.route("/updateLock", methods=["POST"])
def update_lock_api():
    req_json = request.get_json(force=True)
    try:
        app_id = int(req_json["app_id"])
        record_id = int(req_json["record_id"])
    except (KeyError, ValueError):
        return jsonify({"error": "Invalid input"}), 400

    result = update_lock(app_id, record_id)
    return jsonify(result)


# ロックを外す
@app.route("/releaseLock", methods=["POST"])
def release_lock_api():
    req_json = request.get_json(force=True)
    try:
        app_id = int(req_json["app_id"])
        record_id = int(req_json["record_id"])
    except (KeyError, ValueError):
        return jsonify({"error": "Invalid input"}), 400

    result = release_lock(app_id, record_id)
    return jsonify(result)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
