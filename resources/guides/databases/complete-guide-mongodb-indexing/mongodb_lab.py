"""Reproducible MongoDB 8.0 indexing laboratory."""

from __future__ import annotations

import csv
import hashlib
import json
import random
import socket
import statistics
import subprocess
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from bson import json_util
from pymongo import ASCENDING, DESCENDING, MongoClient, UpdateOne
from pymongo.errors import PyMongoError

ROOT = Path(__file__).resolve().parent
OUTPUTS = ROOT / "outputs"
SEED = 20270102
MONGO_IMAGE = "mongo:8.0"
DATABASE = "stackp_index_lab"


def jsonable(value: Any) -> Any:
    return json.loads(json_util.dumps(value))


def write_json(name: str, payload: dict[str, Any]) -> None:
    OUTPUTS.mkdir(parents=True, exist_ok=True)
    (OUTPUTS / name).write_text(json.dumps(jsonable(payload), indent=2) + "\n", encoding="utf-8")


def docker(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["docker", *args], text=True, capture_output=True, check=check)


def find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


class MongoContainer:
    """Short-lived MongoDB container bound only to localhost."""

    def __init__(self, image: str = MONGO_IMAGE) -> None:
        self.image = image
        self.name = f"stackp-index-lab-{uuid.uuid4().hex[:10]}"
        self.host_port = find_free_port()

    def __enter__(self) -> "MongoContainer":
        docker("pull", self.image)
        docker(
            "run",
            "-d",
            "--name",
            self.name,
            "-p",
            f"127.0.0.1:{self.host_port}:27017",
            self.image,
        )
        deadline = time.monotonic() + 90
        last_error: Exception | None = None
        while time.monotonic() < deadline:
            try:
                client = self.client()
                client.admin.command("ping")
                client.close()
                return self
            except PyMongoError as exc:
                last_error = exc
                time.sleep(1)
        raise RuntimeError(f"MongoDB did not become ready: {last_error}")

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        docker("rm", "-f", self.name, check=False)

    def client(self) -> MongoClient:
        return MongoClient(
            f"mongodb://127.0.0.1:{self.host_port}/",
            directConnection=True,
            serverSelectionTimeoutMS=1500,
        )


def batched(values: list[Any], size: int) -> list[list[Any]]:
    return [values[index : index + size] for index in range(0, len(values), size)]


def seed_orders(collection: Any, count: int = 80_000, seed: int = SEED) -> None:
    rng = random.Random(seed)
    base = datetime(2026, 1, 1, tzinfo=timezone.utc)
    documents = []
    for index in range(count):
        status_roll = index % 100
        status = "paid" if status_roll < 35 else "pending" if status_roll < 65 else "refunded" if status_roll < 82 else "cancelled"
        documents.append(
            {
                "orderId": f"ord-{index:06d}",
                "status": status,
                "createdAt": base + timedelta(seconds=index * 17 + rng.randrange(11)),
                "total": 25 + ((index * 37) % 1200),
                "customerId": f"cust-{index % 12000}",
                "region": ["eu", "us", "latam", "apac"][index % 4],
                "email": f"buyer{index}@example.test",
            }
        )
    for batch in batched(documents, 1000):
        collection.insert_many(batch, ordered=True)


def seed_users(collection: Any, count: int = 30_000, seed: int = SEED) -> None:
    rng = random.Random(seed + 7)
    base = datetime(2026, 1, 1, tzinfo=timezone.utc)
    documents = []
    for index in range(count):
        documents.append(
            {
                "userId": f"user-{index:06d}",
                "status": "active" if index % 100 < 15 else "inactive" if index % 100 < 78 else "suspended",
                "email": f"user{index}@example.test",
                "lastLogin": base + timedelta(minutes=index * 3 + rng.randrange(5)),
                "age": 18 + (index % 57),
            }
        )
    for batch in batched(documents, 1000):
        collection.insert_many(batch, ordered=True)


def collect_stage_names(plan: dict[str, Any]) -> list[str]:
    names: list[str] = []

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            stage = node.get("stage")
            if isinstance(stage, str):
                names.append(stage)
            for child_key in ("inputStage", "inputStages", "thenStage", "elseStage", "outerStage", "innerStage"):
                if child_key in node:
                    walk(node[child_key])
        elif isinstance(node, list):
            for child in node:
                walk(child)

    walk(plan)
    return names


def find_values(plan: Any, key: str) -> list[Any]:
    found: list[Any] = []
    if isinstance(plan, dict):
        for current_key, value in plan.items():
            if current_key == key:
                found.append(value)
            found.extend(find_values(value, key))
    elif isinstance(plan, list):
        for item in plan:
            found.extend(find_values(item, key))
    return found


def explain_find(
    db: Any,
    collection_name: str,
    *,
    filter: dict[str, Any],
    sort: dict[str, int] | None = None,
    projection: dict[str, int] | None = None,
    limit: int | None = None,
    hint: str | None = None,
) -> dict[str, Any]:
    command: dict[str, Any] = {"find": collection_name, "filter": filter}
    if sort:
        command["sort"] = sort
    if projection:
        command["projection"] = projection
    if limit is not None:
        command["limit"] = limit
    if hint:
        command["hint"] = hint
    return db.command({"explain": command, "verbosity": "executionStats"})


def summarize_explain(explain: dict[str, Any]) -> dict[str, Any]:
    planner = explain["queryPlanner"]
    winning_plan = planner["winningPlan"]
    execution = explain["executionStats"]
    stages = collect_stage_names(winning_plan)
    index_names = [str(value) for value in find_values(winning_plan, "indexName")]
    return {
        "stages": stages,
        "stagePath": " -> ".join(stages),
        "indexNames": sorted(set(index_names)),
        "namespace": planner.get("namespace"),
        "hasFetch": "FETCH" in stages,
        "executionStats": {
            "nReturned": execution.get("nReturned", 0),
            "totalKeysExamined": execution.get("totalKeysExamined", 0),
            "totalDocsExamined": execution.get("totalDocsExamined", 0),
            "executionTimeMillis": execution.get("executionTimeMillis", 0),
        },
        "winningPlan": winning_plan,
    }


def run_esr_experiment(db: Any) -> dict[str, Any]:
    collection = db["lab_esr_orders"]
    collection.drop()
    seed_orders(collection)
    query_filter = {"status": "paid", "total": {"$gte": 700}}
    sort = {"createdAt": -1}
    limit = 200

    no_index_explain = explain_find(db, collection.name, filter=query_filter, sort=sort, limit=limit)

    wrong_keys = {"status": ASCENDING, "total": ASCENDING, "createdAt": DESCENDING}
    wrong_name = collection.create_index(list(wrong_keys.items()), name="wrong_status_total_created")
    wrong_explain = explain_find(db, collection.name, filter=query_filter, sort=sort, limit=limit, hint=wrong_name)
    collection.drop_index(wrong_name)

    esr_keys = {"status": ASCENDING, "createdAt": DESCENDING, "total": ASCENDING}
    esr_name = collection.create_index(list(esr_keys.items()), name="esr_status_created_total")
    esr_explain = explain_find(db, collection.name, filter=query_filter, sort=sort, limit=limit, hint=esr_name)

    def summarize(name: str | None, explain: dict[str, Any], keys: dict[str, int] | None) -> dict[str, Any]:
        summary = summarize_explain(explain)
        summary["indexName"] = name
        summary["indexKeys"] = keys
        return summary

    return {
        "query": {
            "filter": {"status": "paid", "total": {"$gte": 700}},
            "sort": {"createdAt": -1},
            "limit": limit,
        },
        "documentCount": collection.count_documents({}),
        "configurations": {
            "no_index": summarize(None, no_index_explain, None),
            "wrong_order": summarize(wrong_name, wrong_explain, {"status": 1, "total": 1, "createdAt": -1}),
            "esr": summarize(esr_name, esr_explain, {"status": 1, "createdAt": -1, "total": 1}),
        },
    }


def run_covered_query_experiment(db: Any) -> dict[str, Any]:
    collection = db["lab_covered_users"]
    collection.drop()
    seed_users(collection)
    keys = {"status": ASCENDING, "email": ASCENDING, "lastLogin": DESCENDING}
    index_name = collection.create_index(list(keys.items()), name="covered_status_email_lastlogin")
    query_filter = {"status": "active"}
    without_id_projection = {"email": 1, "lastLogin": 1, "_id": 0}
    with_id_projection = {"email": 1, "lastLogin": 1, "_id": 1}

    without_id = summarize_explain(
        explain_find(db, collection.name, filter=query_filter, projection=without_id_projection, hint=index_name)
    )
    with_id = summarize_explain(
        explain_find(db, collection.name, filter=query_filter, projection=with_id_projection, hint=index_name)
    )
    return {
        "indexName": index_name,
        "indexKeys": {"status": 1, "email": 1, "lastLogin": -1},
        "filter": query_filter,
        "withoutId": {**without_id, "projection": without_id_projection},
        "withId": {**with_id, "projection": with_id_projection},
    }


def run_partial_index_experiment(db: Any) -> dict[str, Any]:
    collection = db["lab_partial_users"]
    collection.drop()
    seed_users(collection)
    index_name = collection.create_index(
        [("email", ASCENDING)],
        name="partial_active_email",
        partialFilterExpression={"status": "active"},
    )
    guaranteed_filter = {"status": "active", "email": "user0@example.test"}
    not_guaranteed_filter = {"email": "user0@example.test"}
    guaranteed = summarize_explain(explain_find(db, collection.name, filter=guaranteed_filter))
    not_guaranteed = summarize_explain(explain_find(db, collection.name, filter=not_guaranteed_filter))
    return {
        "indexName": index_name,
        "partialFilterExpression": {"status": "active"},
        "guaranteed": {**guaranteed, "filter": guaranteed_filter, "usedPartialIndex": index_name in guaranteed["indexNames"]},
        "notGuaranteed": {
            **not_guaranteed,
            "filter": not_guaranteed_filter,
            "usedPartialIndex": index_name in not_guaranteed["indexNames"],
        },
    }


def index_sizes(db: Any, collection_name: str) -> dict[str, int]:
    stats = db.command("collStats", collection_name)
    return {name: int(size) for name, size in stats.get("indexSizes", {}).items()}


def run_index_size_anatomy_experiment(db: Any, documents: int = 10_000) -> dict[str, Any]:
    """Measure index size anatomy: multikey cardinality scaling and wildcard cost.

    Sizes come from collStats on WiredTiger, so absolute bytes depend on
    compression; the honest signal is the comparison across shapes that share
    corpus, documents, and server.
    """
    rng = random.Random(SEED)
    tag_pool = [f"tag-{index}" for index in range(200)]

    scaling_collections: list[dict[str, Any]] = []
    for length in (1, 5, 20):
        name = f"lab_size_multikey_{length}"
        collection = db[name]
        collection.drop()
        docs = []
        for index in range(documents):
            tags = rng.sample(tag_pool, length)
            docs.append({"sku": f"sku-{index}", "tags": tags, "price": 10 + (index % 90)})
        collection.insert_many(docs)
        collection.create_index([("tags", ASCENDING)], name="tags_multikey")
        sizes = index_sizes(db, name)
        scaling_collections.append(
            {
                "collection": name,
                "arrayLength": length,
                "documents": documents,
                "indexSizeBytes": sizes["tags_multikey"],
                "bytesPerDocument": round(sizes["tags_multikey"] / documents, 2),
            }
        )

    comparison_name = "lab_size_wildcard_products"
    comparison = db[comparison_name]
    comparison.drop()
    rng = random.Random(SEED)
    attrs_keys = ["color", "size", "material", "weight", "fit", "origin"]
    extra_pool = [f"attr{index}" for index in range(30)]
    docs = []
    for index in range(documents):
        attrs = {key: f"{key}-{index % 40}" for key in attrs_keys}
        for extra in rng.sample(extra_pool, 4):
            attrs[extra] = f"{extra}-{index % 25}"
        docs.append({"sku": f"sku-{index}", "attrs": attrs, "price": 10 + (index % 90)})
    comparison.insert_many(docs)
    comparison.create_index([("attrs.$**", ASCENDING)], name="attrs_wildcard")
    comparison.create_index(
        [("attrs.color", ASCENDING), ("attrs.size", ASCENDING)],
        name="attrs_targeted_compound",
    )
    sizes = index_sizes(db, comparison_name)

    return {
        "documentsPerCollection": documents,
        "multikeyScaling": {
            "documentsPerCollection": documents,
            "tagPoolSize": len(tag_pool),
            "collections": scaling_collections,
        },
        "wildcardVsTargeted": {
            "collection": comparison_name,
            "documents": documents,
            "attributeKeysPerDocument": len(attrs_keys) + 4,
            "wildcardIndex": {
                "name": "attrs_wildcard",
                "keyPattern": {"attrs.$**": 1},
                "sizeBytes": sizes["attrs_wildcard"],
                "bytesPerDocument": round(sizes["attrs_wildcard"] / documents, 2),
            },
            "targetedCompoundIndex": {
                "name": "attrs_targeted_compound",
                "keyPattern": {"attrs.color": 1, "attrs.size": 1},
                "sizeBytes": sizes["attrs_targeted_compound"],
                "bytesPerDocument": round(sizes["attrs_targeted_compound"] / documents, 2),
            },
        },
    }


def run_multikey_experiment(db: Any) -> dict[str, Any]:
    collection = db["lab_multikey_products"]
    collection.drop()
    products = []
    for index in range(5000):
        products.append(
            {
                "sku": f"sku-{index}",
                "tags": ["catalog", "searchable"] if index % 2 == 0 else ["catalog"],
                "categories": "hardware" if index % 2 == 0 else "software",
            }
        )
    collection.insert_many(products)
    tags_index = collection.create_index([("tags", ASCENDING)], name="tags_multikey")
    explain = explain_find(db, collection.name, filter={"tags": "searchable"})
    single = summarize_explain(explain)
    is_multikey_values = [
        bool(value)
        for key in ("isMultikey", "isMultiKey")
        for value in find_values(explain["queryPlanner"]["winningPlan"], key)
    ]

    compound_name = collection.create_index(
        [("tags", ASCENDING), ("categories", ASCENDING)],
        name="compound_tags_categories",
    )
    try:
        collection.insert_one({"sku": "bad-1", "tags": ["a", "b"], "categories": ["x", "y"]})
        violation: dict[str, Any] = {"ok": True, "errorCode": None, "errmsg": "insert unexpectedly succeeded"}
    except PyMongoError as exc:
        details = getattr(exc, "details", {}) or {}
        violation = {
            "ok": False,
            "errorCode": details.get("code", getattr(exc, "code", None)),
            "errmsg": str(exc),
        }

    return {
        "singleArrayIndex": {
            **single,
            "indexName": tags_index,
            "filter": {"tags": "searchable"},
            "usedIndex": tags_index in single["indexNames"],
            "isMultikey": any(is_multikey_values),
        },
        "compoundIndexName": compound_name,
        "compoundViolation": violation,
    }


def run_hide_index_experiment(db: Any) -> dict[str, Any]:
    collection = db["lab_hide_users"]
    collection.drop()
    seed_users(collection, count=10_000, seed=SEED + 11)
    index_name = collection.create_index([("status", ASCENDING)], name="status_lookup")
    query_filter = {"status": "suspended"}

    before = summarize_explain(explain_find(db, collection.name, filter=query_filter))
    db.command({"collMod": collection.name, "index": {"name": index_name, "hidden": True}})
    hidden = summarize_explain(explain_find(db, collection.name, filter=query_filter))
    db.command({"collMod": collection.name, "index": {"name": index_name, "hidden": False}})
    after = summarize_explain(explain_find(db, collection.name, filter=query_filter))

    return {
        "indexName": index_name,
        "filter": query_filter,
        "beforeHide": {**before, "usedIndex": index_name in before["indexNames"]},
        "whileHidden": {**hidden, "usedIndex": index_name in hidden["indexNames"]},
        "afterUnhide": {**after, "usedIndex": index_name in after["indexNames"]},
    }


def run_ttl_experiment(db: Any, poll_interval: float = 2.0, cap_seconds: int = 180) -> dict[str, Any]:
    """Measure the real lag between TTL expiry and physical deletion.

    The TTL monitor sweeps expired documents in periodic passes rather than at
    each document's expireAt, so deletion lag is tens of seconds. Deletion
    timestamps are upper bounds within one poll interval.
    """
    collection = db["lab_ttl_events"]
    collection.drop()
    group_count = 8
    per_group = 3
    stagger_seconds = 4
    start = datetime.now(timezone.utc)
    documents = []
    groups = []
    for group in range(group_count):
        expire_at = start + timedelta(seconds=group * stagger_seconds)
        for member in range(per_group):
            documents.append(
                {
                    "group": group,
                    "member": member,
                    "expireAt": expire_at,
                    "payload": f"ttl-{group}-{member}",
                }
            )
        groups.append({"group": group, "inserted": per_group, "expireAt": expire_at})
    collection.insert_many(documents)
    collection.create_index([("expireAt", ASCENDING)], expireAfterSeconds=0, name="ttl_expireAt")

    timeline: list[dict[str, Any]] = []
    deleted_at: dict[int, datetime] = {}
    deadline = time.monotonic() + cap_seconds
    t0 = time.monotonic()
    total_remaining = group_count * per_group
    while time.monotonic() < deadline and total_remaining > 0:
        counts = {
            row["_id"]: row["n"]
            for row in collection.aggregate([{"$group": {"_id": "$group", "n": {"$sum": 1}}}])
        }
        total_remaining = sum(counts.values())
        timeline.append({"t": round(time.monotonic() - t0, 1), "remaining": total_remaining})
        now = datetime.now(timezone.utc)
        for group in range(group_count):
            if counts.get(group, 0) == 0 and group not in deleted_at:
                deleted_at[group] = now
        if total_remaining > 0:
            time.sleep(poll_interval)
    if total_remaining == 0:
        timeline.append({"t": round(time.monotonic() - t0, 1), "remaining": 0})

    completed = total_remaining == 0
    rows = []
    lags = []
    for group in groups:
        detected = deleted_at.get(group["group"])
        lag = round((detected - group["expireAt"]).total_seconds(), 1) if detected else None
        if lag is not None:
            lags.append(lag)
        rows.append(
            {
                "group": group["group"],
                "inserted": group["inserted"],
                "expireAt": group["expireAt"],
                "deletedAt": detected,
                "lagSeconds": lag,
            }
        )

    return {
        "collection": collection.name,
        "expireAfterSeconds": 0,
        "pollIntervalSeconds": poll_interval,
        "resolutionNote": "deletedAt is the first poll observing zero documents; true deletion happened within one poll interval before it.",
        "groups": rows,
        "timeline": timeline,
        "stats": {
            "insertedCount": group_count * per_group,
            "deletedCount": sum(group["inserted"] for group in rows if group["deletedAt"] is not None),
            "lagMinSeconds": min(lags) if lags else None,
            "lagMedianSeconds": statistics.median(lags) if lags else None,
            "lagMaxSeconds": max(lags) if lags else None,
            "capSeconds": cap_seconds,
            "completedWithinCap": completed,
        },
    }


def validate_copyable_examples(container: MongoContainer, client: MongoClient) -> dict[str, Any]:
    scratch_db = client["app"]
    scratch_users = scratch_db["users"]
    scratch_orders = scratch_db["orders"]
    scratch_users.drop()
    scratch_orders.drop()
    scratch_users.insert_many(
        {"status": "suspended", "email": f"scratch{index}@example.test"}
        for index in range(100)
    )
    scratch_users.create_index([("status", ASCENDING)], name="status_lookup")

    results = []
    for script in sorted((ROOT / "examples").glob("*.js")):
        container_path = f"/tmp/{script.name}"
        docker("cp", str(script), f"{container.name}:{container_path}")
        completed = docker(
            "exec",
            container.name,
            "mongosh",
            "mongodb://127.0.0.1:27017/app",
            "--quiet",
            "--norc",
            "--file",
            container_path,
            check=False,
        )
        results.append(
            {
                "script": script.name,
                "sha256": hashlib.sha256(script.read_bytes()).hexdigest(),
                "returnCode": completed.returncode,
                "stderr": completed.stderr.strip(),
            }
        )
    failures = [row for row in results if row["returnCode"] != 0]
    if failures:
        raise RuntimeError(f"copyable example validation failed: {failures}")

    user_indexes = scratch_users.index_information()
    order_indexes = scratch_orders.index_information()
    post_checks = {
        "userCount": scratch_users.count_documents({}),
        "statusLookupHidden": bool(user_indexes["status_lookup"].get("hidden", False)),
        "coveredIndexExists": "covered_status_email_lastlogin" in user_indexes,
        "partialIndexExists": "partial_active_email" in user_indexes,
        "esrIndexExists": "esr_status_created_total" in order_indexes,
    }
    failed_checks = []
    if post_checks["statusLookupHidden"] is not False:
        failed_checks.append("statusLookupHidden")
    for name in ("coveredIndexExists", "partialIndexExists", "esrIndexExists"):
        if post_checks[name] is not True:
            failed_checks.append(name)
    if post_checks["userCount"] != 100 or failed_checks:
        raise RuntimeError(f"copyable example post-checks failed: {post_checks}")

    return {"database": "app", "scripts": results, "postChecks": post_checks}


def write_document(index: int, round_number: int) -> dict[str, Any]:
    base = datetime(2026, 1, 1, tzinfo=timezone.utc)
    return {
        "_id": f"w-{round_number}-{index}",
        "writeId": f"w-{round_number}-{index}",
        "status": ["paid", "pending", "refunded", "cancelled"][index % 4],
        "createdAt": base + timedelta(seconds=index),
        "customerId": f"customer-{index % 5000}",
        "total": 10 + (index % 900),
        "email": f"writer{index}@example.test",
        "region": ["eu", "us", "latam", "apac"][index % 4],
    }


def create_write_indexes(collection: Any, index_count: int) -> list[str]:
    specs = [
        ([("status", ASCENDING)], "write_status"),
        ([("createdAt", DESCENDING)], "write_created"),
        ([("customerId", ASCENDING)], "write_customer"),
        ([("total", ASCENDING)], "write_total"),
        ([("email", ASCENDING)], "write_email"),
        ([("region", ASCENDING)], "write_region"),
    ]
    names = []
    for keys, name in specs[:index_count]:
        names.append(collection.create_index(keys, name=name))
    return names


def bulk_insert_documents(collection: Any, count: int, round_number: int, batch_size: int = 500) -> float:
    documents = [write_document(index, round_number) for index in range(count)]
    started = time.perf_counter()
    for batch in batched(documents, batch_size):
        collection.insert_many(batch, ordered=True)
    return time.perf_counter() - started


UPDATE_PAYLOAD_FIELDS = ["status", "createdAt", "customerId", "total", "email", "region"]


def bulk_update_documents(collection: Any, count: int, round_number: int, batch_size: int = 500) -> float:
    operations: list[UpdateOne] = []
    for index in range(count):
        payload = {
            "status": ["paid", "pending", "refunded", "cancelled"][(index + 1) % 4],
            "createdAt": datetime(2027, 1, 1, tzinfo=timezone.utc) + timedelta(seconds=index),
            "customerId": f"customer-{(index + 17) % 5000}",
            "total": 20 + ((index + 13) % 900),
            "email": f"updated{index}@example.test",
            "region": ["eu", "us", "latam", "apac"][(index + 1) % 4],
        }
        operations.append(UpdateOne({"_id": f"w-{round_number}-{index}"}, {"$set": payload}))
    started = time.perf_counter()
    for batch in batched(operations, batch_size):
        collection.bulk_write(batch, ordered=True)
    return time.perf_counter() - started


def run_write_cost_experiment(db: Any, documents_per_round: int = 100_000, rounds: int = 5) -> dict[str, Any]:
    update_operations = documents_per_round // 2
    rows: list[dict[str, Any]] = []
    configurations: list[dict[str, Any]] = []
    index_counts = [0, 1, 3, 6]
    measurements = {
        index_count: {"insert_times": [], "update_times": [], "index_sizes": []}
        for index_count in index_counts
    }

    warmup = db["lab_write_warmup"]
    warmup.drop()
    warmup.insert_many([write_document(index, 99) for index in range(5000)])
    warmup.drop()

    evaluation_orders: list[list[int]] = []
    for round_number in range(rounds):
        round_index_counts = list(index_counts)
        random.Random(SEED + 1000 + round_number).shuffle(round_index_counts)
        evaluation_orders.append(round_index_counts)
        for index_count in round_index_counts:
            collection = db[f"lab_write_{index_count}_{round_number}"]
            collection.drop()
            create_write_indexes(collection, index_count)

            insert_seconds = bulk_insert_documents(collection, documents_per_round, round_number)
            update_seconds = bulk_update_documents(collection, update_operations, round_number)
            stats = db.command("collStats", collection.name)
            total_index_size = int(stats.get("totalIndexSize", 0))

            measurements[index_count]["insert_times"].append(insert_seconds)
            measurements[index_count]["update_times"].append(update_seconds)
            measurements[index_count]["index_sizes"].append(total_index_size)
            rows.append(
                {
                    "indexCount": index_count,
                    "round": round_number + 1,
                    "operation": "insert",
                    "operations": documents_per_round,
                    "seconds": round(insert_seconds, 6),
                    "operationsPerSecond": round(documents_per_round / insert_seconds, 2),
                    "totalIndexSizeBytes": total_index_size,
                }
            )
            rows.append(
                {
                    "indexCount": index_count,
                    "round": round_number + 1,
                    "operation": "update",
                    "operations": update_operations,
                    "seconds": round(update_seconds, 6),
                    "operationsPerSecond": round(update_operations / update_seconds, 2),
                    "totalIndexSizeBytes": total_index_size,
                }
            )
            collection.drop()

    for index_count in index_counts:
        insert_times = measurements[index_count]["insert_times"]
        update_times = measurements[index_count]["update_times"]
        index_sizes = measurements[index_count]["index_sizes"]
        insert_median = statistics.median(insert_times)
        update_median = statistics.median(update_times)
        configurations.append(
            {
                "indexCount": index_count,
                "insert": {
                    "rounds": rounds,
                    "operationsPerRound": documents_per_round,
                    "timesSeconds": [round(value, 6) for value in insert_times],
                    "medianSeconds": round(insert_median, 6),
                    "operationsPerSecond": round(documents_per_round / insert_median, 2),
                },
                "update": {
                    "rounds": rounds,
                    "operationsPerRound": update_operations,
                    "timesSeconds": [round(value, 6) for value in update_times],
                    "medianSeconds": round(update_median, 6),
                    "operationsPerSecond": round(update_operations / update_median, 2),
                },
                "totalIndexSizeBytes": int(statistics.median(index_sizes)),
            }
        )

    return {
        "roundsPerConfiguration": rounds,
        "evaluationOrders": evaluation_orders,
        "updatePayloadFields": UPDATE_PAYLOAD_FIELDS,
        "configurations": configurations,
        "rows": rows,
        "scope": "Local Docker throughput with bulk writes; useful for shape and comparison, not as production capacity planning.",
    }


def measured_at(path: Path) -> str:
    if path.exists():
        try:
            existing = json.loads(path.read_text(encoding="utf-8"))
            value = existing.get("measuredAt")
            if isinstance(value, str):
                return value
        except json.JSONDecodeError:
            pass
    return datetime.now(timezone.utc).date().isoformat()


def run_lab(
    write_benchmark_documents: int = 100_000,
    rounds: int = 5,
    include_ttl: bool = True,
    include_write_benchmark: bool = True,
) -> dict[str, Any]:
    OUTPUTS.mkdir(parents=True, exist_ok=True)
    log_lines: list[str] = []
    with MongoContainer() as container:
        client = container.client()
        db = client[DATABASE]
        server = client.server_info()
        docker_version = docker("version", "--format", "{{.Server.Version}}", check=False).stdout.strip() or "unknown"
        log_lines.append(f"container={container.name}")
        log_lines.append(f"mongoImage={container.image}")
        log_lines.append(f"mongoServer={server.get('version')}")
        log_lines.append(f"dockerServer={docker_version}")

        esr = run_esr_experiment(db)
        write_json("esr-explain.json", esr)
        log_lines.append(
            "esr="
            f"no_index_docs:{esr['configurations']['no_index']['executionStats']['totalDocsExamined']} "
            f"wrong_order_stages:{esr['configurations']['wrong_order']['stagePath']} "
            f"esr_stages:{esr['configurations']['esr']['stagePath']}"
        )

        covered = run_covered_query_experiment(db)
        write_json("covered-query.json", covered)
        log_lines.append(
            "covered="
            f"without_id_docs:{covered['withoutId']['executionStats']['totalDocsExamined']} "
            f"with_id_docs:{covered['withId']['executionStats']['totalDocsExamined']}"
        )

        partial = run_partial_index_experiment(db)
        write_json("partial-index.json", partial)
        log_lines.append(
            "partial="
            f"guaranteed:{partial['guaranteed']['stagePath']} "
            f"not_guaranteed:{partial['notGuaranteed']['stagePath']}"
        )

        multikey = run_multikey_experiment(db)
        write_json("multikey-index.json", multikey)
        log_lines.append(f"multikey_violation_code={multikey['compoundViolation']['errorCode']}")

        anatomy = run_index_size_anatomy_experiment(db)
        anatomy["seed"] = SEED
        anatomy["mongoServerVersion"] = server.get("version")
        anatomy["measuredAt"] = measured_at(OUTPUTS / "methodology.json")
        write_json("index-size-anatomy.json", anatomy)
        scaling_sizes = {entry["arrayLength"]: entry["indexSizeBytes"] for entry in anatomy["multikeyScaling"]["collections"]}
        log_lines.append(
            "index_size_bytes="
            f"multikey_len1:{scaling_sizes[1]} len5:{scaling_sizes[5]} len20:{scaling_sizes[20]} "
            f"wildcard:{anatomy['wildcardVsTargeted']['wildcardIndex']['sizeBytes']} "
            f"targeted:{anatomy['wildcardVsTargeted']['targetedCompoundIndex']['sizeBytes']}"
        )

        hidden = run_hide_index_experiment(db)
        write_json("hide-index.json", hidden)
        log_lines.append(f"hide_index={hidden['whileHidden']['stagePath']}")

        examples = validate_copyable_examples(container, client)
        write_json("example-validation.json", examples)
        log_lines.append(f"copyable_examples={len(examples['scripts'])}")

        ttl = None
        if include_ttl:
            ttl = run_ttl_experiment(db)
            ttl["seed"] = SEED
            ttl["mongoServerVersion"] = server.get("version")
            ttl["measuredAt"] = measured_at(OUTPUTS / "methodology.json")
            write_json("ttl-deletion.json", ttl)
            log_lines.append(
                "ttl_deletion_lag_seconds="
                f"median:{ttl['stats']['lagMedianSeconds']} max:{ttl['stats']['lagMaxSeconds']}"
            )

        if include_write_benchmark:
            write_cost = run_write_cost_experiment(db, documents_per_round=write_benchmark_documents, rounds=rounds)
            write_json("write-cost.json", write_cost)
            log_lines.append(
                "write_cost_ops_per_second="
                + ",".join(
                    f"{row['indexCount']}:{row['insert']['operationsPerSecond']}/{row['update']['operationsPerSecond']}"
                    for row in write_cost["configurations"]
                )
            )
        else:
            write_cost = json.loads((OUTPUTS / "write-cost.json").read_text(encoding="utf-8"))
            log_lines.append("write_cost=preserved existing canonical outputs (--skip-write-benchmark)")
        if not include_ttl:
            log_lines.append("ttl=preserved existing canonical outputs (--skip-ttl)")

        methodology = {
            "seed": SEED,
            "mongoImage": container.image,
            "mongoServerVersion": server.get("version"),
            "dockerServerVersion": docker_version,
            "measuredAt": measured_at(OUTPUTS / "methodology.json"),
            "database": DATABASE,
            "collections": {
                "lab_esr_orders": 80_000,
                "lab_covered_users": 30_000,
                "lab_partial_users": 30_000,
                "lab_multikey_products": 5_000,
                "lab_hide_users": 10_000,
                "lab_ttl_events": 24,
                "lab_size_multikey_1": 10_000,
                "lab_size_multikey_5": 10_000,
                "lab_size_multikey_20": 10_000,
                "lab_size_wildcard_products": 10_000,
            },
            "writeBenchmark": {
                "documentsPerRound": write_benchmark_documents,
                "updateOperationsPerRound": write_benchmark_documents // 2,
                "rounds": rounds,
                "batchSize": 500,
                "updatePayloadFields": write_cost["updatePayloadFields"],
                "configurationOrder": "deterministic shuffle per round",
                "evaluationOrders": write_cost["evaluationOrders"],
                "machineCaveat": "Single-node Docker container on one workstation; compare configurations within this run only.",
            },
        }
        write_json("methodology.json", methodology)

        with (OUTPUTS / "write-cost.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(
                handle,
                fieldnames=["indexCount", "round", "operation", "operations", "seconds", "operationsPerSecond", "totalIndexSizeBytes"],
            )
            writer.writeheader()
            writer.writerows(write_cost["rows"])

        (OUTPUTS / "run-log.txt").write_text("\n".join(log_lines) + "\n", encoding="utf-8")
        client.close()

    return {"log": log_lines}
