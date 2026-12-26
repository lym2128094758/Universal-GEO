"""Test, inspect, project and verify Universal GEO's private GitHub main."""

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from xml.etree import ElementTree

if __package__:
    from .geo_sync_audit import NEUTRAL_EMAIL, git, inspect_history
else:
    from geo_sync_audit import NEUTRAL_EMAIL, git, inspect_history

ROOT = Path(__file__).resolve().parents[1]
SLUG = "lym2128094758/Universal-GEO"
REMOTE_URL = f"https://github.com/{SLUG}.git"
REPOSITORY_ID = 1512139008
BRANCH = "refs/heads/main"
MIRROR = ROOT.with_name("universal-geo-github-sync.git")
PRIVATE_CASE = Path("E:/RAG/真实文章测试/GEO-CASE-001/03_原始文章.md")
REVIEW_FILES = (
    "MASTER_REPORT.md",
    "DEVELOPMENT_PROGRESS.md",
    "EXPERIMENT_STATUS.md",
    "STRATEGY_STATUS.md",
)
IDENTITY = re.compile(rb"^(author|committer|tagger) .* (\d+ [+-]\d+)\n$")


def shell(args, *, repo=ROOT, data=None, env=None):
    return subprocess.run(
        args,
        cwd=repo,
        input=data,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        check=True,
    ).stdout


def auth_environment():
    env = os.environ | {"GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"}
    if not (env.get("GH_TOKEN") or env.get("GITHUB_TOKEN")):
        request = f"protocol=https\nhost=github.com\npath={SLUG}.git\n\n".encode()
        try:
            output = shell(["git", "credential", "fill"], data=request, env=env)
        except subprocess.CalledProcessError as error:
            raise ValueError("当前环境没有 GitHub 登录凭据") from error
        fields = dict(
            line.split(b"=", 1) for line in output.splitlines() if b"=" in line
        )
        password = fields.get(b"password")
        if not password:
            raise ValueError("当前环境没有 GitHub 登录凭据")
        env["GH_TOKEN"] = password.decode()
    return env


def verify_target(env):
    remote = json.loads(shell(["gh", "api", f"repos/{SLUG}"], env=env))
    if not (
        remote["id"] == REPOSITORY_ID
        and remote["full_name"] == SLUG
        and remote["owner"]["login"] == SLUG.split("/")[0]
        and remote["clone_url"] == REMOTE_URL
        and remote["private"] is True
        and remote["visibility"] == "private"
        and remote["default_branch"] == "main"
        and remote["archived"] is False
        and remote["permissions"]["push"] is True
    ):
        raise ValueError("无法确认指定私有仓库与 main 推送权限")
    return {"full_name": SLUG, "private": True, "id": REPOSITORY_ID}


def write_json(path, value):
    staging = path.with_suffix(".tmp")
    staging.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
    staging.replace(path)


def current_sha(repo):
    return git(repo, "rev-parse", BRANCH).decode().strip()


def stream_projection(reader, writer):
    """Stream Git data records without rewriting author-like strings inside blobs."""
    while line := reader.readline():
        if line.startswith(b"data "):
            writer.write(line)
            left = int(line.split()[1])
            while left:
                chunk = reader.read(min(1024 * 1024, left))
                if not chunk:
                    raise ValueError("Git 导出流已截断")
                writer.write(chunk)
                left -= len(chunk)
        elif identity := IDENTITY.fullmatch(line):
            role, original_time = identity.groups()
            writer.write(
                role
                + f" Universal GEO <{NEUTRAL_EMAIL}> ".encode()
                + original_time
                + b"\n"
            )
        else:
            writer.write(line)


def ancestry(repo, ref):
    commits = [
        line.split()
        for line in git(repo, "rev-list", "--topo-order", "--parents", ref).splitlines()
    ]
    position = {row[0]: i for i, row in enumerate(commits)}
    return [tuple(position[parent] for parent in row[1:]) for row in commits]


def project_history(source, target, revision):
    if source.resolve() == target.resolve() or target.resolve().is_relative_to(
        source.resolve()
    ):
        raise ValueError("脱敏 Git 仓库必须位于独立目录")
    if target.exists():
        if not (target / "geo-sync-repository.json").is_file():
            raise ValueError("已存在的同步目录缺少项目标识")
        marker = json.loads(
            (target / "geo-sync-repository.json").read_text(encoding="utf8")
        )
        if marker != {"remote": REMOTE_URL, "local": str(source.resolve())}:
            raise ValueError("同步目录归属不一致")
    else:
        shell(
            ["git", "init", "--bare", "--initial-branch=main", str(target)], repo=source
        )
        write_json(
            target / "geo-sync-repository.json",
            {"remote": REMOTE_URL, "local": str(source.resolve())},
        )
    with (
        subprocess.Popen(
            [
                "git",
                "-C",
                str(source),
                "fast-export",
                "--use-done-feature",
                "--signed-tags=strip",
                "--signed-commits=strip",
                BRANCH,
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        ) as export,
        subprocess.Popen(
            ["git", "-C", str(target), "fast-import", "--quiet"],
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        ) as import_,
    ):
        stream_projection(export.stdout, import_.stdin)
        import_.stdin.close()
        if export.wait() or import_.wait():
            raise ValueError("脱敏 Git 历史重建失败")
    projected = current_sha(target)
    format_ = "--format=%T%x00%at%x00%ct%x00%B%x00"
    if (
        git(source, "log", "--topo-order", format_, revision)
        != git(target, "log", "--topo-order", format_, projected)
        or ancestry(source, revision) != ancestry(target, projected)
        or current_sha(source) != revision
    ):
        raise ValueError("脱敏提交的内容树、消息、时间或父链不一致")
    return projected


def remote_head(repo, env):
    output = (
        shell(["git", "ls-remote", "--refs", REMOTE_URL, BRANCH], repo=repo, env=env)
        .decode()
        .strip()
    )
    if not output:
        return None
    sha, ref = output.split()
    if ref != BRANCH or not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise ValueError("意外的远程引用")
    return sha


def install_original_guard(repo):
    hooks_override = subprocess.run(
        ["git", "config", "--get", "core.hooksPath"],
        cwd=repo,
        check=False,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    ).stdout.strip()
    if hooks_override:
        raise ValueError("原仓库已有自定义 Git 钩子目录，需先核对推送保护")
    metadata = Path(git(repo, "rev-parse", "--absolute-git-dir").decode().strip())
    gate = metadata / "hooks" / "pre-push"
    content = (
        repo / "scripts" / "git-hooks" / "protect-original-pre-push"
    ).read_bytes()
    if gate.exists() and gate.read_bytes() != content:
        raise ValueError("原仓库已有不同的推送钩子，保留原钩子")
    if not gate.exists():
        with gate.open("xb") as file:
            file.write(content)
        gate.chmod(0o755)


def test_exact_tree(paths, repo):
    if not paths:
        raise ValueError("提交前请指定对应任务的测试")
    for path in paths:
        relative = Path(path)
        if (
            ".." in relative.parts
            or not relative.parts
            or relative.parts[0] != "tests"
            or not (repo / relative).exists()
        ):
            raise ValueError("测试参数必须是本仓库 tests 下的路径")
    with tempfile.TemporaryDirectory(prefix="geo-sync-check-") as tmp:
        report = Path(tmp) / "pytest.xml"
        subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "--junitxml", str(report), *paths],
            cwd=repo,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=True,
        )
        suits = ElementTree.parse(report).findall("testsuite")
        count = {
            key: sum(int(s.get(key, "0")) for s in suits)
            for key in ("tests", "skipped", "failures", "errors")
        }
        if (
            count["tests"] - count["skipped"] <= 0
            or count["failures"]
            or count["errors"]
        ):
            raise ValueError("关联测试没有实际通过的用例")
        return count


def private_files(additional):
    paths = ([PRIVATE_CASE] if PRIVATE_CASE.is_file() else []) + list(additional)
    return tuple(dict.fromkeys(paths))


def audit(repo, ref, confidential):
    result = inspect_history(repo, ref, private_files=confidential)
    if result["findings"]:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        raise ValueError("待同步历史存在未处置的文件或凭据告警")
    return result


def publish(args):
    original = args.checkout.resolve()
    status = Path(git(original, "rev-parse", "--absolute-git-dir").decode().strip())
    local = current_sha(original)
    statefile = status / "geo-github-sync.json"
    receipt = {
        "repo": SLUG,
        "local_sha": local,
        "checked_at": datetime.now(UTC).isoformat(),
        "status": "PENDING",
    }
    try:
        if git(original, "symbolic-ref", "HEAD").decode().strip() != BRANCH or git(
            original, "status", "--porcelain"
        ):
            raise ValueError("请完成本次本地提交，并在干净的 main 上同步")
        if any(not (original / file).is_file() for file in REVIEW_FILES):
            raise ValueError("缺少研发总报告、进度、实验或策略状态")
        env = auth_environment()
        receipt["repo_check"] = verify_target(env)
        receipt["tests"] = test_exact_tree(args.tests, original)
        shell(
            [sys.executable, "-m", "ruff", "check", "src", "tests", "scripts"],
            repo=original,
        )
        if git(original, "status", "--porcelain") or current_sha(original) != local:
            raise ValueError("测试期间源工作区发生变化")
        confidential = private_files(args.private_source)
        receipt["local_audit"] = audit(original, local, confidential)
        install_original_guard(original)
        if b"origin" not in git(original, "remote").splitlines():
            git(original, "remote", "add", "origin", REMOTE_URL)
        if git(
            original, "remote", "get-url", "--all", "origin"
        ).decode().splitlines() != [REMOTE_URL]:
            raise ValueError("本地 origin 不匹配，保留现有远程配置")
        if git(
            original, "remote", "get-url", "--push", "--all", "origin"
        ).decode().splitlines() != [REMOTE_URL]:
            raise ValueError("本地 origin 推送 URL 不匹配")
        mirror = args.mirror.resolve()
        planned = project_history(original, mirror, local)
        receipt["projected_audit"] = audit(mirror, planned, confidential)
        if receipt["projected_audit"]["identity_projection_required"]:
            raise ValueError("同步版本仍包含原 Git 身份信息")
        verify_target(env)
        previous = remote_head(mirror, env)
        if previous and previous != planned:
            shell(
                ["git", "fetch", "--no-tags", REMOTE_URL, BRANCH], repo=mirror, env=env
            )
            shell(
                ["git", "merge-base", "--is-ancestor", previous, planned], repo=mirror
            )
        if current_sha(original) != local or git(original, "status", "--porcelain"):
            raise ValueError("预检完成后源工作区发生变化")
        if previous != planned:
            shell(
                ["git", "push", REMOTE_URL, f"{planned}:{BRANCH}"], repo=mirror, env=env
            )
        if remote_head(mirror, env) != planned:
            raise ValueError("远程 main 回读与审核版本不一致")
        verify_target(env)
        receipt.update(
            status="VERIFIED",
            remote_sha=planned,
            files=len(
                git(mirror, "ls-tree", "-r", "-z", "--name-only", planned).split(b"\0")
            )
            - 1,
        )
    except (OSError, subprocess.CalledProcessError, ValueError) as error:
        receipt["failure_type"] = type(error).__name__
        receipt["stage_failure"] = (
            str(error) if isinstance(error, ValueError) else "执行步骤失败"
        )
        write_json(statefile, receipt)
        raise
    write_json(statefile, receipt)
    print(json.dumps(receipt, ensure_ascii=False, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path, default=ROOT)
    parser.add_argument("--mirror", type=Path, default=MIRROR)
    parser.add_argument("--private-source", type=Path, action="append", default=[])
    parser.add_argument("mode", choices=("audit", "publish", "status"))
    parser.add_argument("tests", nargs="*")
    args = parser.parse_args()
    try:
        if args.mode == "audit":
            result = audit(
                args.checkout,
                current_sha(args.checkout),
                private_files(args.private_source),
            )
            print(json.dumps(result, ensure_ascii=False, indent=2))
        elif args.mode == "status":
            env = auth_environment()
            target = verify_target(env)
            target["remote_sha"] = remote_head(args.checkout, env)
            print(json.dumps(target, ensure_ascii=False, indent=2))
        else:
            publish(args)
    except (OSError, subprocess.CalledProcessError, ValueError) as error:
        print(
            str(error)
            if isinstance(error, ValueError)
            else "同步步骤失败；待同步信息已保存在本地。",
            file=sys.stderr,
        )
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
