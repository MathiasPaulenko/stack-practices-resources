"""AppRole auth end to end: role_id + secret_id in, scoped token out."""
import hvac

def main() -> None:
    out = []
    log = out.append
    admin = hvac.Client(url="http://vault:8200", token="root")

    role_id = admin.read("auth/approle/role/app/role-id")["data"]["role_id"]
    secret_id = admin.write("auth/approle/role/app/secret-id")["data"]["secret_id"]
    log(f"role_id:   {role_id}")
    log(f"secret_id: {secret_id[:8]}... (rotated per deploy in production)")

    app = hvac.Client(url="http://vault:8200")
    resp = app.auth.approle.login(role_id=role_id, secret_id=secret_id)
    token = resp["auth"]["client_token"]
    log(f"token:     {token[:12]}...  policies={resp['auth']['token_policies']}  ttl={resp['auth']['lease_duration']}s")

    log("")
    log("== token can do what the policy allows ==")
    creds = app.read("database/creds/app-readonly")
    log(f"read database/creds/app-readonly: OK (username {creds['data']['username'][:30]}...)")
    kv = app.secrets.kv.v2.read_secret_version(path="app/payments")
    log(f"read secret/app/payments: OK (keys: {sorted(kv['data']['data'])})")

    log("")
    log("== and nothing else ==")
    try:
        app.sys.list_mounted_secrets_engines()
        log("list mounts: SUCCESS (unexpected — policy too broad)")
    except hvac.exceptions.Forbidden:
        log("list sys/mounts: 403 Forbidden — policy boundary enforced")
    try:
        app.secrets.kv.v2.create_or_update_secret(path="app/payments", secret={"x": "y"})
        log("write kv: SUCCESS (unexpected)")
    except hvac.exceptions.Forbidden:
        log("write secret/app/payments: 403 Forbidden — read-only as designed")

    print("\n".join(out))
    with open("/evidence/approle.txt", "w") as f:
        f.write("\n".join(out) + "\n")

if __name__ == "__main__":
    main()
