"""Tear down the GitOps production lab: kind cluster and git server container."""
from lab_common import CLUSTER, REPO_CONTAINER, binary, run


def main():
    run(["docker", "rm", "-f", REPO_CONTAINER], check=False)
    print(f"removed {REPO_CONTAINER} container")
    kind = binary("kind")
    clusters = run([kind, "get", "clusters"]).stdout.split()
    if CLUSTER in clusters:
        run([kind, "delete", "cluster", "--name", CLUSTER])
        print(f"deleted kind cluster {CLUSTER}")
    else:
        print(f"cluster {CLUSTER} not found")
    print("lab/.work still holds the state repo and binaries - delete it manually if you want a clean slate")


if __name__ == "__main__":
    main()
