"""KV v2 versioning and soft-delete/undelete, one pass with real output."""
import hvac

def main() -> None:
    out = []
    log = out.append
    client = hvac.Client(url="http://vault:8200", token="root")
    path = "app/demo"
    mount = "secret"

    log("== write v1, overwrite with v2 (fresh path per run: app/demo-kv) ==")
    path = "app/demo-kv"
    client.secrets.kv.v2.create_or_update_secret(path=path, secret={"api_key": "key-version-1"})
    client.secrets.kv.v2.create_or_update_secret(path=path, secret={"api_key": "key-version-2"})
    r = client.secrets.kv.v2.read_secret_version(path=path)
    v = r["data"]["metadata"]["version"]
    log(f"current read:    version={v}  value={r['data']['data']['api_key']}")
    r1 = client.secrets.kv.v2.read_secret_version(path=path, version=v - 1)
    log(f"pinned version {v-1}: {r1['data']['data']['api_key']}  (old versions stay readable)")

    log("")
    log("== soft delete latest, then read ==")
    client.secrets.kv.v2.delete_latest_version_of_secret(path=path)
    try:
        client.secrets.kv.v2.read_secret_version(path=path)
        log("read after delete: SUCCESS (unexpected)")
    except hvac.exceptions.InvalidPath:
        log("read after delete: hvac.exceptions.InvalidPath — even though v1 still exists,")
        log("  reading without version 404s because latest is soft-deleted")
    r1 = client.secrets.kv.v2.read_secret_version(path=path, version=v - 1)
    log(f"but pinned version {v-1} still reads fine: {r1['data']['data']['api_key']}")

    log("")
    log("== undelete latest ==")
    client.secrets.kv.v2.undelete_secret_versions(path=path, versions=[v])
    r = client.secrets.kv.v2.read_secret_version(path=path)
    log(f"read after undelete: version={r['data']['metadata']['version']}  value={r['data']['data']['api_key']}")

    print("\n".join(out))
    with open("/evidence/kv_versioning.txt", "w") as f:
        f.write("\n".join(out) + "\n")

if __name__ == "__main__":
    main()
