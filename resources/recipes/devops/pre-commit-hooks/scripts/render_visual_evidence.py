import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from lab_common import (
    SCRATCH,
    commit_all,
    git,
    init_git_repo,
    prepare_node_repo,
    remove_tree,
    run,
    write_lf,
)

VISUAL_TAPES = [
    "partial-staging.tape",
    "lint-fail-fix-pass.tape",
    "partial-staging-conflict.tape",
]
SIMPLE_TAPE = "simple-git-hooks-stale.tape"


def render_tape(tape, replacements):
    template = (ROOT / "visual" / tape).read_text(encoding="utf-8")
    rendered = template
    for token, value in replacements.items():
        rendered = rendered.replace(token, value)
    if "__" in rendered:
        raise RuntimeError(f"unreplaced template token in {tape}")
    rendered_path = SCRATCH / f"rendered-{tape}"
    write_lf(rendered_path, rendered)
    result = run(["vhs", str(rendered_path)], ROOT, timeout=240)
    if result["exitCode"] != 0:
        raise RuntimeError(f"vhs render failed for {tape}:\n{result['output']}")


def bash_path(path):
    posix = path.resolve().as_posix()
    if len(posix) > 2 and posix[1] == ":":
        return "/" + posix[0].lower() + posix[2:]
    return posix


def validate_visual_tape(tape, repo):
    if tape == "partial-staging.tape":
        committed = git(repo, "show", "HEAD:src/visual-partial.js")
        unstaged = git(repo, "diff", "--", "src/visual-partial.js")
        if "const value = 1;" not in committed["stdout"] or "local unstaged note" not in unstaged["stdout"]:
            raise RuntimeError("partial-staging tape did not produce the expected commit and working-tree state")
    elif tape == "lint-fail-fix-pass.tape":
        committed = git(repo, "show", "HEAD:src/visual-lint.js")
        if "console.log(used);" not in committed["stdout"]:
            raise RuntimeError("lint fail-fix-pass tape did not commit the fixed file")
    elif tape == "partial-staging-conflict.tape":
        subject = git(repo, "log", "-1", "--format=%s")["stdout"].strip()
        conflict = repo / "src" / "conflict.js"
        if subject == "test: partial staging conflict" or not conflict.exists() or "overlapping local edit" not in conflict.read_text(encoding="utf-8"):
            raise RuntimeError("partial-staging conflict tape did not leave the expected rejected-commit state")


def validate_simple_tape(repo):
    hook = (repo / ".git" / "hooks" / "pre-commit").read_text(encoding="utf-8")
    subject = git(repo, "log", "-1", "--format=%s")["stdout"].strip()
    if "echo updated-hook" not in hook or subject != "test: after cli rerun":
        raise RuntimeError("simple-git-hooks tape did not reinstall and run the updated hook")


def make_poster(png_path):
    poster = png_path.with_name(png_path.stem + "-poster.webp")
    result = run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            str(png_path),
            "-c:v",
            "libwebp",
            "-quality",
            "82",
            str(poster),
        ],
        ROOT,
        timeout=60,
    )
    if result["exitCode"] != 0 or not poster.exists():
        raise RuntimeError(f"poster render failed for {png_path.name}:\n{result['output']}")
    return poster


def optimize_video(video):
    optimized = video.with_name(video.stem + ".optimized.mp4")
    if optimized.exists():
        optimized.unlink()
    result = run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            str(video),
            "-c:v",
            "libx264",
            "-crf",
            "28",
            "-preset",
            "slow",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            "-an",
            str(optimized),
        ],
        ROOT,
        timeout=120,
    )
    if result["exitCode"] != 0 or not optimized.exists():
        raise RuntimeError(f"video optimization failed for {video.name}:\n{result['output']}")
    if optimized.stat().st_size < video.stat().st_size:
        optimized.replace(video)
    else:
        optimized.unlink()


def validate_video(video, poster):
    probe = run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height,pix_fmt:format=duration",
            "-of",
            "json",
            str(video),
        ],
        ROOT,
        timeout=30,
    )
    if probe["exitCode"] != 0:
        raise RuntimeError(f"ffprobe failed for {video.name}:\n{probe['output']}")
    payload = json.loads(probe["stdout"])
    stream = payload["streams"][0]
    duration = float(payload["format"]["duration"])
    if stream["width"] != 1200 or stream["height"] != 600 or stream["pix_fmt"] != "yuv420p":
        raise RuntimeError(f"unexpected video geometry or pixel format for {video.name}: {stream}")
    if duration < 5:
        raise RuntimeError(f"video too short for {video.name}: {duration}")
    if video.stat().st_size < 20_000 or poster.stat().st_size < 5_000:
        raise RuntimeError(f"suspiciously small visual output for {video.name}")


def prepare_simple_hooks_clone():
    source = SCRATCH / "visual-simple-hooks-source"
    clone = SCRATCH / "visual-simple-hooks-clone"
    for target in (source, clone):
        remove_tree(target)
    source.mkdir(parents=True)
    package = {
        "name": "simple-git-hooks-visual-probe",
        "version": "1.0.0",
        "private": True,
        "scripts": {"prepare": "simple-git-hooks"},
        "devDependencies": {
            "eslint": "10.17.0",
            "lint-staged": "17.7.1",
            "prettier": "3.10.3",
            "simple-git-hooks": "2.14.0",
        },
    }
    write_lf(source / "package.json", json.dumps(package, indent=2) + "\n")
    write_lf(source / ".simple-git-hooks.json", '{\n  "pre-commit": "npx lint-staged"\n}\n')
    for config_name in (".lintstagedrc.cjs", "eslint.config.cjs", ".prettierrc.json", ".gitattributes"):
        shutil.copy2(ROOT / config_name, source / config_name)
    write_lf(source / ".gitignore", "node_modules/\n")
    init_git_repo(source)
    install = run("npm install --no-audit --no-fund", source, timeout=180)
    if install["exitCode"] != 0:
        raise RuntimeError("simple visual source install failed:\n" + install["output"])
    baseline = commit_all(source, "chore: simple visual baseline")
    if baseline["exitCode"] != 0:
        raise RuntimeError("simple visual baseline failed:\n" + baseline["output"])

    clone_result = run(["git", "clone", str(source), str(clone)], SCRATCH, timeout=60)
    if clone_result["exitCode"] != 0:
        raise RuntimeError("simple visual clone failed:\n" + clone_result["output"])
    git(clone, "config", "user.email", "lab@example.com")
    git(clone, "config", "user.name", "Hook Lab")
    clone_install = run("npm ci --no-audit --no-fund", clone, timeout=180)
    if clone_install["exitCode"] != 0:
        raise RuntimeError("simple visual clone install failed:\n" + clone_install["output"])
    if not (clone / ".git" / "hooks" / "pre-commit").exists():
        raise RuntimeError("simple visual clone did not install its pre-commit hook")
    return clone


def main():
    if not shutil.which("vhs"):
        raise SystemExit("vhs is required to render terminal evidence")
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise SystemExit("ffmpeg and ffprobe are required to render video posters")
    repo = SCRATCH / "visual-node"
    prepare_node_repo(repo)
    commit_msg = repo / ".husky" / "commit-msg"
    if commit_msg.exists():
        commit_msg.unlink()
    baseline = commit_all(repo, "chore: visual baseline")
    if baseline["exitCode"] != 0:
        raise RuntimeError("visual baseline commit failed:\n" + baseline["output"])
    git(repo, "config", "core.hooksPath", ".husky/_")
    baseline_head = git(repo, "rev-parse", "HEAD")["stdout"].strip()

    simple_repo = prepare_simple_hooks_clone()
    outer_head_before = git(ROOT, "rev-parse", "HEAD")["stdout"].strip()
    rendered_tapes = []
    for tape in VISUAL_TAPES:
        git(repo, "reset", "--hard", baseline_head, check=True)
        git(repo, "clean", "-fd", check=True)
        render_tape(tape, {"__VISUAL_REPO_POSIX__": bash_path(repo)})
        validate_visual_tape(tape, repo)
        rendered_tapes.append(tape)
    render_tape(SIMPLE_TAPE, {"__SIMPLE_REPO_POSIX__": bash_path(simple_repo)})
    validate_simple_tape(simple_repo)
    rendered_tapes.append(SIMPLE_TAPE)

    for tape in rendered_tapes:
        stem = tape.removesuffix(".tape")
        if stem == "lint-fail-fix-pass":
            base = "pre-commit-hooks-lint-fail-fix-pass"
        elif stem == "partial-staging":
            base = "pre-commit-hooks-partial-staging"
        elif stem == "partial-staging-conflict":
            base = "pre-commit-hooks-partial-staging-conflict"
        else:
            base = "pre-commit-hooks-simple-git-hooks-stale"
        video = ROOT / "visual" / f"{base}.mp4"
        png = ROOT / "visual" / f"{base}.png"
        if not video.exists() or not png.exists():
            raise RuntimeError(f"missing video or screenshot for {tape}")
        optimize_video(video)
        poster = make_poster(png)
        validate_video(video, poster)

    outer_head_after = git(ROOT, "rev-parse", "HEAD")["stdout"].strip()
    if outer_head_after != outer_head_before:
        raise RuntimeError("VHS changed the outer repository HEAD; the tape escaped its disposable repo")
    print("visual=" + ",".join(rendered_tapes))
    return 0


if __name__ == "__main__":
    sys.exit(main())
