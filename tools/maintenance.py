"""Offline database maintenance. Stop Ajna first and keep MongoDB running."""
import argparse
import getpass
import json
from pathlib import Path
import re
import sys
import time
from zipfile import ZipFile, ZIP_DEFLATED

from bson import BSON, decode_file_iter
from pymongo import MongoClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend/src"))
from eval_engine.config import settings
from eval_engine.governance import Policy, expired


def log(db, action, target):
    db.auth_events.insert_one(dict(action=action, actor="console:" + getpass.getuser(),
                                   target=target, at=time.time()))


def backup(db, path):
    if Path(path).resolve().is_relative_to(ROOT):
        raise ValueError("Store backups outside the source tree.")
    counts = {}
    with ZipFile(path, "x", compression=ZIP_DEFLATED) as archive:
        for name in sorted(db.list_collection_names()):
            if name.startswith("system."):
                continue
            counts[name] = 0
            with archive.open(name + ".bson", "w", force_zip64=True) as stream:
                for row in db[name].find():
                    stream.write(BSON.encode(row))
                    counts[name] += 1
        archive.writestr("manifest.json", json.dumps(dict(version=1, counts=counts)))
    log(db, "backup_created", db.name)
    return counts


def restore(client, path, target):
    if not re.fullmatch(r"ajna_restore_[a-z0-9_]{1,40}", target) or target in client.list_database_names():
        raise ValueError("Use a new database named ajna_restore_<name>.")
    db = client[target]
    with ZipFile(path) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        if manifest["version"] != 1 or archive.testzip():
            raise ValueError("Invalid backup.")
        counts = manifest["counts"]
        for name in counts:
            if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", name):
                raise ValueError("Invalid collection name.")
            with archive.open(name + ".bson") as stream:
                if sum(1 for _ in decode_file_iter(stream)) != counts[name]:
                    raise ValueError("Collection count mismatch.")
        for name in counts:
            collection = db.create_collection(name)
            with archive.open(name + ".bson") as stream:
                for row in decode_file_iter(stream):
                    if name == "users":
                        for field in ("auth_session", "refresh_id", "reset_hash", "reset_until"):
                            row.pop(field, None)
                    collection.insert_one(row)
            if collection.count_documents({}) != counts[name]:
                raise ValueError("Restore incomplete.")
    log(db, "backup_restored", target)
    return counts


def eligible(db):
    config = Policy.model_validate(db.admin_settings.find_one({"_id": "policy"}, {"_id": 0}) or {})
    return expired(config)


def purge(db, uid):
    query = dict(eligible(db), id=uid)
    row = db.assignments.find_one(query)
    if not row:
        raise ValueError("Assignment is not eligible.")
    log(db, "purge_started", uid)
    db.interview_audio.delete_many({"run": {"$in": list(row.get("runs", {}))}})
    for collection in (db.audio_reviews, db.transcript_reviews):
        collection.delete_many({"assignment": uid})
    db.answer_reviews.delete_many({"_id": {"$in": [f"{uid}:{i}" for i in range(len(row["questions"]))]}})
    if db.assignments.delete_one(dict(query, revision=row["revision"])).deleted_count != 1:
        raise ValueError("Assignment changed. Inspect before retrying.")
    log(db, "purge_completed", uid)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("backup").add_argument("file")
    restore_cmd = sub.add_parser("restore")
    restore_cmd.add_argument("file")
    restore_cmd.add_argument("target")
    sub.add_parser("preview")
    delete = sub.add_parser("purge")
    delete.add_argument("uid")
    delete.add_argument("--confirm", required=True)
    args = parser.parse_args()
    with MongoClient(settings.mongodb_uri, serverSelectionTimeoutMS=5000) as client:
        db = client[settings.mongodb_db_name]
        if args.action == "backup":
            print(backup(db, args.file))
        elif args.action == "restore":
            print(restore(client, args.file, args.target))
        elif args.action == "preview":
            for item in db.assignments.find(eligible(db), {"_id": 0, "id": 1, "published": 1}):
                print(item)
        elif args.confirm == db.name + "/" + args.uid:
            purge(db, args.uid)
            print("Deleted eligible assignment", args.uid)
        else:
            parser.error("Confirm with <database>/<assignment-id>.")


if __name__ == "__main__":
    main()
