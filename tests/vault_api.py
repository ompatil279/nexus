"""Dedicated test bucket only. The model and web app are not involved."""

from uuid import UUID

from dashboard import account

from nexus.vault import Storage, path

settings = Storage()
s3 = settings.client()
bucket = settings.vault_bucket
assert bucket.startswith("test-")
if not s3.bucket_exists(bucket):
    s3.make_bucket(bucket)
client = account()
wid = client.post("create", json={"name": "Evidence"}).json()["id"]
pid = client.post("new-project", json={"workspace_id": wid, "name": "Report"}).json()[
    "id"
]
scope = {"workspace_id": wid, "project_id": pid}


def put(data, name="test.txt", c=client):
    return c.post(
        "upload-source", params=scope, headers={"x-source-name": name}, content=data
    )


assert put(b"test", c=account()).status_code == 403
assert put(b"", "x.md").status_code == 422
assert put(b"x", "../x.md").status_code == 422
assert put(b"x" * (5 * 1024 * 1024 + 1)).status_code == 413
one = put(b"first").raise_for_status().json()
assert not one["duplicate"] and one["version"] == 1
assert put(b"first").json()["id"] == one["id"]
assert put(b"second").json()["version"] == 2
items = client.post("sources", json=scope).json()
assert len(items) == 2
for item in items:
    key = path(UUID(wid), UUID(pid), UUID(item["id"]))
    assert s3.stat_object(bucket, key).size == item["bytes"]
print("Storage scope, validation, duplicate, size and version passed")
