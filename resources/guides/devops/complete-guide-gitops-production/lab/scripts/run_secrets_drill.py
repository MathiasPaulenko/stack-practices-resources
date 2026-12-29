"""Secrets drill: Flux SOPS end-to-end decryption vs Argo CD plaintext cache.

Part A (Flux): generate a post-quantum hybrid age key pair (the age-keygen
v1.4+ default), encrypt a canary secret with SOPS, commit the encrypted file,
and verify Flux decrypts it inside the cluster. The key is mounted with the
documented .agekey suffix.

Part B (Argo CD): commit a plaintext secret, then inspect the argocd-redis
cache and check whether the canary value is retrievable there. This measures
cache persistence/rehydration for plaintext already present in git; it is a
weaker case than plugin-injected secrets, which Argo CD documents as the more
dangerous version of the same cache exposure.

Writes results/secrets-evidence.json plus transcripts. Run after run_drills.py
(it commits to the same state repo).
"""
import base64
import json
import subprocess
import sys
import time
import zlib
from datetime import datetime, timezone

from lab_common import (
    LAB_ROOT, RESULTS, WORK, commit_all, jsonpath, kubectl, push, run,
    wait_until,
)

FLUX_CANARY = "canary-flux-sops-lab-value"
ARGO_CANARY = "canary-argocd-plaintext-lab-value"
TOOLS_IMAGE = "gitops-sops-tools:1.0.0"


def log(msg):
    print(msg, flush=True)


def build_tools_image():
    run(["docker", "build", "-q", "-t", TOOLS_IMAGE, str(LAB_ROOT / "sops-tools")])


def generate_age_key():
    proc = subprocess.run(
        ["docker", "run", "--rm", "-i", TOOLS_IMAGE, "-c",
         "age-keygen -o /tmp/key.txt 2>/dev/null; cat /tmp/key.txt"],
        capture_output=True, text=True, check=True,
    )
    secret = public = ""
    for line in proc.stdout.splitlines():
        if line.startswith("AGE-SECRET-KEY-"):
            secret = line.strip()
        elif line.startswith("# public key:"):
            public = line.split(":", 1)[1].strip()
    if not secret or not public:
        raise RuntimeError(f"could not parse age key output: {proc.stdout!r}")
    return secret, public


def docker_sh(script, mount=None, env=None):
    cmd = ["docker", "run", "--rm", "-i"]
    if mount:
        cmd += ["-v", f"{mount}:/work", "-w", "/work"]
    for key, value in (env or {}).items():
        cmd += ["-e", f"{key}={value}"]
    cmd += [TOOLS_IMAGE, "-c", script]
    return subprocess.run(cmd, capture_output=True, text=True, check=True)


def main():
    RESULTS.mkdir(exist_ok=True)
    transcripts = RESULTS / "transcripts"
    transcripts.mkdir(exist_ok=True)
    work_repo = WORK / "state-work"
    bare = WORK / "state-repo.git"
    evidence = {}

    log("building sops tools image")
    build_tools_image()

    log("generating age key pair")
    age_secret, age_public = generate_age_key()
    versions = subprocess.run(
        ["docker", "run", "--rm", "-i", TOOLS_IMAGE, "-c",
         "printf 'age='; age-keygen --version 2>/dev/null; printf 'sops='; sops --version 2>/dev/null | head -1"],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    evidence["sops_tools_versions"] = versions
    evidence["age_public_key"] = age_public
    evidence["age_key_is_post_quantum_hybrid"] = age_public.startswith("age1pq")
    evidence["redis_test_scope"] = (
        "plaintext canary was committed in git; redis inspection proves cache persistence/rehydration, "
        "not the separate plugin-injection path"
    )

    proc = kubectl("create", "secret", "generic", "sops-age-keys",
                   f"--from-literal=age.agekey={age_secret}",
                   "-n", "flux-system", "--dry-run=client", "-o", "yaml")
    apply = subprocess.run(
        ["kubectl", "--context", "kind-gitops-production-lab", "apply", "-f", "-"],
        input=proc.stdout, capture_output=True, text=True, check=True,
    )

    log("encrypting canary secret with sops")
    secret_yaml = f"""apiVersion: v1
kind: Secret
metadata:
  name: api-canary
  namespace: gitops-flux
stringData:
  token: "{FLUX_CANARY}"
  note: "encrypted at rest in git, decrypted by the kustomize-controller"
  drillNonce: "{datetime.now(timezone.utc).isoformat()}"
"""
    target = work_repo / "apps" / "flux" / "secret.sops.yaml"
    target.write_text(secret_yaml, encoding="utf-8")
    kust = work_repo / "apps" / "flux" / "kustomization.yaml"
    text = kust.read_text(encoding="utf-8")
    if "secret.sops.yaml" not in text:
        text = text.replace("resources:\n", "resources:\n  - secret.sops.yaml\n")
        kust.write_text(text, encoding="utf-8")

    docker_sh(
        f"sops --encrypt --age {age_public} "
        "--encrypted-regex '^(data|stringData)$' --in-place apps/flux/secret.sops.yaml",
        mount=work_repo,
    )
    encrypted = target.read_text(encoding="utf-8")
    transcripts.joinpath("flux-secret-encrypted.yaml").write_text(encrypted, encoding="utf-8")
    evidence["encrypted_file_contains_canary"] = FLUX_CANARY in encrypted

    log("patching flux kustomization with sops decryption")
    kubectl("patch", "kustomization", "gitops-demo", "-n", "flux-system",
            "--type", "merge", "-p",
            '{"spec":{"decryption":{"provider":"sops","secretRef":{"name":"sops-age-keys"}}}}')

    sha = commit_all(work_repo, "add sops-encrypted canary secret (flux side)")
    push(work_repo, bare)

    def flux_secret_decrypted():
        proc = kubectl("get", "secret", "api-canary", "-n", "gitops-flux",
                       "-o", "jsonpath={.data.token}", check=False)
        if proc.returncode != 0 or not proc.stdout.strip():
            return False
        return base64.b64decode(proc.stdout.strip()).decode() == FLUX_CANARY

    wait_until(flux_secret_decrypted, 120, poll=2,
               description="flux-decrypted canary secret")
    evidence["flux_sops_decrypts_in_cluster"] = True
    evidence["flux_commit_sha"] = sha
    log("flux: encrypted in git, decrypted in cluster - verified")

    log("committing plaintext canary secret for argocd side")
    plain_yaml = f"""apiVersion: v1
kind: Secret
metadata:
  name: api-canary
  namespace: gitops-argo
stringData:
  token: "{ARGO_CANARY}"
  note: "plaintext in git - the anti-pattern, committed on purpose"
  drillNonce: "{datetime.now(timezone.utc).isoformat()}"
"""
    plain_target = work_repo / "apps" / "argocd" / "secret-plaintext.yaml"
    plain_target.write_text(plain_yaml, encoding="utf-8")
    kust_a = work_repo / "apps" / "argocd" / "kustomization.yaml"
    text = kust_a.read_text(encoding="utf-8")
    if "secret-plaintext.yaml" not in text:
        text = text.replace("resources:\n", "resources:\n  - secret-plaintext.yaml\n")
        kust_a.write_text(text, encoding="utf-8")
    sha2 = commit_all(work_repo, "add plaintext canary secret (argocd side)")
    push(work_repo, bare)

    def argo_secret_applied():
        proc = kubectl("get", "secret", "api-canary", "-n", "gitops-argo",
                       "-o", "jsonpath={.data.token}", check=False)
        return proc.returncode == 0 and bool(proc.stdout.strip())

    wait_until(argo_secret_applied, 120, poll=2, description="argocd secret applied")

    log("inspecting argocd-redis cache for the plaintext canary")
    scan = kubectl("exec", "deploy/argocd-redis", "-n", "argocd", "--",
                   "sh", "-c", 'redis-cli -a "$REDIS_PASSWORD" --scan 2>/dev/null')
    keys = [k for k in scan.stdout.splitlines() if k.strip()]
    hits = []
    for key in keys:
        b64 = kubectl("exec", "deploy/argocd-redis", "-n", "argocd", "--",
                      "sh", "-c",
                      f'redis-cli -a "$REDIS_PASSWORD" get "{key}" 2>/dev/null | base64 | tr -d "\\n"',
                      check=False)
        if b64.returncode != 0 or not b64.stdout.strip():
            continue
        try:
            raw = base64.b64decode(b64.stdout.strip())
        except Exception:
            continue
        forms = []
        if ARGO_CANARY.encode() in raw:
            forms.append("plaintext")
        if raw[:2] == b"\x1f\x8b":
            try:
                inflated = zlib.decompress(raw, 16 + zlib.MAX_WBITS)
                if ARGO_CANARY.encode() in inflated:
                    forms.append("gzip-compressed")
            except Exception:
                pass
        if forms:
            hits.append({"key": key, "forms": forms, "size_bytes": len(raw)})
    evidence["redis_keys_scanned"] = len(keys)
    evidence["redis_canary_hits"] = hits
    evidence["argocd_commit_sha"] = sha2
    log(f"redis: scanned {len(keys)} keys, canary found in {len(hits)} entries")

    (RESULTS / "secrets-evidence.json").write_text(
        json.dumps(evidence, indent=2), encoding="utf-8")
    log("secrets drill finished")


if __name__ == "__main__":
    main()
