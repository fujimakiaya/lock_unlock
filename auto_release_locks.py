import firebase_admin
from firebase_admin import credentials, firestore
from datetime import datetime, timedelta, timezone

# Firebase初期化（サービスアカウントキーのパスは適宜変更）
cred = credentials.Certificate("path/to/your/firebase_key.json")
firebase_admin.initialize_app(cred)

db = firestore.client()


def release_old_locks():
    now = datetime.now(timezone.utc)
    three_hours_ago = now - timedelta(hours=3)

    # 3時間以上前にロックされたものを取得
    locks_ref = db.collection("record_locks")
    query = locks_ref.where("lock_status", "==", True).where(
        "locked_at", "<=", three_hours_ago
    )

    docs = query.stream()

    batch = db.batch()
    count = 0

    for doc in docs:
        print(f"Unlocking doc {doc.id}")
        batch.update(doc.reference, {"lock_status": False})
        count += 1

    if count > 0:
        batch.commit()
        print(f"Released {count} locks.")
    else:
        print("No locks to release.")


if __name__ == "__main__":
    release_old_locks()
