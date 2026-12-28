import json
import platform
import shutil
import sys
from pathlib import Path

from lab_common import (
    ROOT,
    SCRATCH,
    RESULTS,
    commit_all,
    docker_available,
    docker_path,
    download_gitleaks,
    ensure_dirs,
    git,
    init_git_repo,
    measured_at,
    node_versions,
    prepare_node_repo,
    remove_tree,
    reset_repo,
    run,
    transcript_sections,
    write_lf,
    baseline_node_repo,
    copy_node_template,
)
from precommit_semantics import run_precommit_semantics


def head(repo):
    return git(repo, "rev-parse", "HEAD")["stdout"].strip()


def add_and_commit(repo, filename, message):
    git(repo, "add", filename)
    return git(repo, "commit", "-m", message)


def scenario_record(name, transcript, checks):
    return {
        "name": name,
        "transcript": transcript,
        "checks": checks,
        "status": "passed" if all(checks.values()) else "failed",
    }


def main():
    ensure_dirs()
    repo = SCRATCH / "edge-node"
    install, baseline = baseline_node_repo(repo)
    setup_transcript = transcript_sections("node-setup", [install, baseline])
    scenarios = []

    # 1. A lint error blocks the commit.
    before = head(repo)
    write_lf(repo / "src/bad.js", 'const unused = 1;\nconsole.log("bad")\n')
    result = add_and_commit(repo, "src/bad.js", "test: lint failure")
    checks = {
        "commit rejected": result["exitCode"] != 0,
        "head unchanged": head(repo) == before,
        "eslint reported unused variable": "no-unused-vars" in result["output"],
    }
    scenarios.append(
        scenario_record(
            "lint-error-blocks-commit",
            transcript_sections("lint-error-blocks-commit", [result]),
            checks,
        )
    )
    reset_repo(repo)

    # 2. After the fix, the same hook passes and creates the commit.
    write_lf(repo / "src/fixed.js", "const used = 1;\nconsole.log(used);\n")
    result = add_and_commit(repo, "src/fixed.js", "test: lint fixed")
    checks = {
        "commit accepted": result["exitCode"] == 0,
        "head advanced": head(repo) != before,
        "lint-staged staged task fixes": "Staging changes from tasks" in result["output"],
    }
    scenarios.append(
        scenario_record(
            "fixed-file-commit-passes",
            transcript_sections("fixed-file-commit-passes", [result]),
            checks,
        )
    )

    # 3. Non-overlapping unstaged edits survive formatting of the staged snapshot.
    reset_repo(repo)
    write_lf(
        repo / "src/format-me.js",
        "const value=1\n\nexport function getValue() {\n  return value\n}\n",
    )
    git(repo, "add", "src/format-me.js")
    with open(repo / "src/format-me.js", "ab") as fh:
        fh.write(b"\n// local unstaged note\n")
    result = git(repo, "commit", "-m", "test: partial staging preserved")
    committed = git(repo, "show", "HEAD:src/format-me.js")
    unstaged_diff = git(repo, "diff", "--", "src/format-me.js")
    transcript = transcript_sections(
        "partial-staging-autofix-preserved",
        [
            result,
            committed,
            unstaged_diff,
        ],
    )
    checks = {
        "commit accepted": result["exitCode"] == 0,
        "unstaged changes hidden": "Hiding unstaged changes" in result["output"],
        "formatter output committed": "const value = 1;" in committed["stdout"],
        "unstaged note not committed": "local unstaged note" not in committed["stdout"],
        "unstaged note restored": "local unstaged note" in unstaged_diff["stdout"],
    }
    scenarios.append(scenario_record("partial-staging-autofix-preserved", transcript, checks))

    # 4. If the automatic rewrite overlaps the unstaged edit, lint-staged aborts instead of guessing.
    reset_repo(repo)
    before = head(repo)
    write_lf(repo / "src/conflict.js", "export function sum(a,b){return a+b}\n")
    git(repo, "add", "src/conflict.js")
    with open(repo / "src/conflict.js", "ab") as fh:
        fh.write(b"// overlapping local edit\n")
    result = git(repo, "commit", "-m", "test: partial staging conflict")
    transcript = transcript_sections("partial-staging-autofix-conflict", [result])
    checks = {
        "commit rejected": result["exitCode"] != 0,
        "restore failure shown": "Failed to restore unstaged changes" in result["output"],
        "head unchanged": head(repo) == before,
    }
    scenarios.append(scenario_record("partial-staging-autofix-conflict", transcript, checks))
    reset_repo(repo)

    # 5. Filenames with spaces are passed correctly.
    write_lf(repo / "src/file with spaces.js", "export const spaced=1\n")
    result = add_and_commit(repo, "src/file with spaces.js", "test: filename spaces")
    committed = git(repo, "show", "--name-only", "--format=%h", "HEAD")
    transcript = transcript_sections("filename-with-spaces", [result, committed])
    checks = {
        "commit accepted": result["exitCode"] == 0,
        "spaced filename committed": "src/file with spaces.js" in committed["stdout"],
    }
    scenarios.append(scenario_record("filename-with-spaces", transcript, checks))

    # 6. --no-verify bypasses the hook completely.
    write_lf(repo / "src/bypass.js", "const unusedAgain = 2;\n")
    git(repo, "add", "src/bypass.js")
    result = git(repo, "commit", "--no-verify", "-m", "test: bypass hook")
    transcript = transcript_sections("no-verify-bypass", [result])
    checks = {
        "commit accepted": result["exitCode"] == 0,
        "lint-staged did not run": "lint-staged" not in result["output"],
        "bad content committed": "unusedAgain" in git(repo, "show", "HEAD:src/bypass.js")["stdout"],
    }
    scenarios.append(scenario_record("no-verify-bypass", transcript, checks))
    reset_repo(repo)

    # 7. commitlint rejects a message that does not follow the configured convention.
    before = head(repo)
    write_lf(repo / "src/commitlint-check.js", "export const commitlintCheck = 1;\n")
    result = add_and_commit(repo, "src/commitlint-check.js", "bad message")
    transcript = transcript_sections("commitlint-blocks-message", [result])
    checks = {
        "commit rejected": result["exitCode"] != 0,
        "head unchanged": head(repo) == before,
        "commitlint type error": "type-empty" in result["output"] or "type may not be empty" in result["output"],
    }
    scenarios.append(scenario_record("commitlint-blocks-message", transcript, checks))
    reset_repo(repo)

    # 8. Production npm installs: prepare runs even when devDependencies are omitted.
    prod_results = []
    for label, extra_args, env in [
        ("plain", "", None),
        ("husky-zero", "", {"HUSKY": "0"}),
        ("ignore-scripts", "--ignore-scripts", None),
    ]:
        target = SCRATCH / f"prod-install-{label}"
        copy_node_template(target)
        init_git_repo(target)
        command = f"npm ci --omit=dev {extra_args} --no-audit --no-fund".replace("  ", " ")
        result = run(command, target, timeout=180, env=env)
        if env and env.get("HUSKY") == "0":
            result["command"] = "HUSKY=0 " + result["command"]
        prod_results.append((label, result))
    transcript = transcript_sections("production-install-prepare", [item[1] for item in prod_results])
    by_label = dict(prod_results)
    checks = {
        "plain production install fails": by_label["plain"]["exitCode"] != 0,
        "husky zero does not fix missing binary": by_label["husky-zero"]["exitCode"] != 0,
        "ignore scripts succeeds": by_label["ignore-scripts"]["exitCode"] == 0,
    }
    scenarios.append(scenario_record("production-install-prepare", transcript, checks))

    # 9. TypeScript 7 rejects the filename form when a tsconfig is present.
    trap = repo / "ts-trap"
    write_lf(
        trap / "tsconfig.json",
        '{\n  "compilerOptions": {\n    "strict": true,\n    "noEmit": true,\n    "target": "es2022",\n    "module": "nodenext"\n  },\n  "include": ["*.ts"]\n}\n',
    )
    write_lf(trap / "api.ts", "export function expectsText(value: string): string {\n  return value.trim();\n}\n")
    write_lf(trap / "caller.ts", "import { expectsText } from './api.js';\n\nexpectsText(null);\n")
    project = run("npx tsc --noEmit", trap, timeout=60)
    file_form = run("npx tsc --noEmit caller.ts", trap, timeout=60)
    transcript = transcript_sections("typescript-file-argument-trap", [project, file_form])
    checks = {
        "project run catches null": "TS2345" in project["output"],
        "filename form errors before checking": "TS5112" in file_form["output"],
        "filename form exit nonzero": file_form["exitCode"] != 0,
    }
    scenarios.append(scenario_record("typescript-file-argument-trap", transcript, checks))

    # 10. CRLF hook scripts fail on Linux; LF works.
    if docker_available():
        crlf_sections = []
        crlf_checks = {}
        for label, payload in [
            ("crlf", b"#!/bin/sh\r\necho hook ran\r\nexit 0\r\n"),
            ("lf", b"#!/bin/sh\necho hook ran\nexit 0\n"),
        ]:
            case_dir = SCRATCH / f"crlf-{label}"
            if case_dir.exists():
                remove_tree(case_dir)
            (case_dir / "hooks").mkdir(parents=True)
            (case_dir / "hooks/pre-commit").write_bytes(payload)
            command = [
                "docker", "run", "--rm",
                "-v", f"{docker_path(case_dir)}:/work",
                "node:20", "sh", "-lc",
                "cd /work && git init -q && git config user.email lab@example.com && git config user.name HookLab && chmod +x hooks/pre-commit && git config core.hooksPath hooks && echo x > a.txt && git add a.txt && git commit -m test",
            ]
            result = run(command, ROOT, timeout=60)
            crlf_sections.append(result)
            crlf_checks[label] = result
        transcript = transcript_sections("crlf-hook-linux", crlf_sections)
        checks = {
            "crlf hook fails": crlf_checks["crlf"]["exitCode"] != 0,
            "crlf failure is cannot run": "cannot run hooks/pre-commit" in crlf_checks["crlf"]["output"],
            "lf hook passes": crlf_checks["lf"]["exitCode"] == 0,
            "lf hook output visible": "hook ran" in crlf_checks["lf"]["output"],
        }
        scenarios.append(scenario_record("crlf-hook-linux", transcript, checks))
    else:
        scenarios.append({"name": "crlf-hook-linux", "status": "skipped", "reason": "docker unavailable"})

    try:
        gitleaks = download_gitleaks(SCRATCH / "tools" / "gitleaks")
        write_lf(
            repo / "src/fake-secret.js",
            "export const awsAccessKeyId = 'AKIAQ7M2N6B8V1CXZ4P9';\nexport const awsSecretAccessKey = 'a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8';\n",
        )
        git(repo, "add", "src/fake-secret.js")
        result = run([str(gitleaks), "git", "--staged", "--verbose", "."], repo, timeout=60)
        transcript = transcript_sections("gitleaks-staged-secret", [result])
        checks = {
            "scan exit nonzero": result["exitCode"] != 0,
            "leak reported": "leaks found: 1" in result["output"],
            "rule identified": "generic-api-key" in result["output"],
        }
        scenarios.append(scenario_record("gitleaks-staged-secret", transcript, checks))
        reset_repo(repo)
    except Exception as exc:
        scenarios.append({"name": "gitleaks-staged-secret", "status": "failed", "reason": str(exc)})

    # 12-13. The pre-commit framework has different autofix and tracked-file semantics.
    scenarios.extend(run_precommit_semantics())

    # 14-15. lefthook only rewrites the working tree by default; stage_fixed controls whether fixes enter the commit.
    try:
        install = run("npm install --no-save --no-audit --no-fund lefthook@2.3.3", repo, timeout=180)
        if install["exitCode"] != 0:
            raise RuntimeError("lefthook install dependency failed:\n" + install["output"])
        git(repo, "config", "--unset", "core.hooksPath")

        base_config = "pre-commit:\n  parallel: false\n  jobs:\n    - name: eslint\n      glob: \"*.{js,mjs,cjs}\"\n      run: npx eslint --fix {staged_files}\n    - name: prettier\n      glob: \"*.{js,mjs,cjs}\"\n      run: npx prettier --write {staged_files}\n"
        write_lf(repo / "lefthook.yml", base_config)
        run("npx lefthook install", repo, timeout=60)
        write_lf(repo / "src/lefthook-no-stage.js", "export const lefthookNoStage=1\n")
        git(repo, "add", "src/lefthook-no-stage.js")
        unstaged_commit = git(repo, "commit", "-m", "test: lefthook without stage fixed")
        unstaged_show = git(repo, "show", "HEAD:src/lefthook-no-stage.js")
        unstaged_diff = git(repo, "diff", "--", "src/lefthook-no-stage.js")
        unstaged_transcript = transcript_sections(
            "lefthook-autofix-not-staged",
            [unstaged_commit, unstaged_show, unstaged_diff],
        )
        unstaged_checks = {
            "commit accepted": unstaged_commit["exitCode"] == 0,
            "prettier ran": "prettier" in unstaged_commit["output"],
            "commit kept unformatted text": "lefthookNoStage=1" in unstaged_show["stdout"],
            "working tree has formatted fix": "lefthookNoStage = 1;" in unstaged_diff["stdout"],
        }
        scenarios.append(scenario_record("lefthook-autofix-not-staged", unstaged_transcript, unstaged_checks))
        reset_repo(repo)

        staged_config = base_config.replace(
            "run: npx eslint --fix {staged_files}",
            "run: npx eslint --fix {staged_files}\n      stage_fixed: true",
        ).replace(
            "run: npx prettier --write {staged_files}",
            "run: npx prettier --write {staged_files}\n      stage_fixed: true",
        )
        write_lf(repo / "lefthook.yml", staged_config)
        run("npx lefthook install", repo, timeout=60)
        write_lf(repo / "src/lefthook-stage.js", "export const lefthookStage=1\n")
        git(repo, "add", "src/lefthook-stage.js")
        staged_commit = git(repo, "commit", "-m", "test: lefthook with stage fixed")
        staged_show = git(repo, "show", "HEAD:src/lefthook-stage.js")
        staged_transcript = transcript_sections("lefthook-stage-fixed", [staged_commit, staged_show])
        staged_checks = {
            "commit accepted": staged_commit["exitCode"] == 0,
            "commit contains formatted fix": "export const lefthookStage = 1;" in staged_show["stdout"],
        }
        scenarios.append(scenario_record("lefthook-stage-fixed", staged_transcript, staged_checks))
        reset_repo(repo)
    except Exception as exc:
        scenarios.append({"name": "lefthook-stage-fixed-behavior", "status": "failed", "reason": str(exc)})

    manifest = {
        "methodology": {
            "measuredAt": measured_at(),
            "os": platform.platform(),
            "workspace": "Disposable Git repositories generated under the companion scratch/ directory. Outputs are raw command transcripts; no terminal output was typed by hand.",
            "gitleaks": "v8.30.1 pinned release binary; the AWS-looking key in the fixture is synthetic and never valid.",
        },
        "versions": node_versions(),
        "setupTranscript": setup_transcript,
        "scenarios": scenarios,
    }
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "edge-cases.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    failed = [item["name"] for item in scenarios if item.get("status") != "passed"]
    print(f"scenarios={len(scenarios)} failed={len(failed)}")
    if failed:
        print("failed=" + ",".join(failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
