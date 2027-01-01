"""Baseline tree resolution for ironrule.

``--baseline`` and the ``diff`` positional accept either a directory or a
git revspec (``HEAD``, ``main``, ``v0.1.0``, ``HEAD~3``, a SHA). Refs are
materialized with ``git archive`` into a temporary directory — the repo's
``.git`` metadata is never touched (no worktree registration, no checkout).

Semantics: a ref resolves to the *committed* tree at that ref. For
``verify <path> --baseline <ref>`` the archive is sliced to the path's
prefix inside the repo, so the comparison is the same subtree at the ref —
not the whole repo against a subdirectory.
"""
from __future__ import annotations

import io
import shutil
import subprocess
import tarfile
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path


class RefResolutionError(Exception):
    """A baseline spec was neither a directory nor a resolvable git ref."""


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        check=False,
    )


def _repo_root(hint: Path) -> Path | None:
    if shutil.which("git") is None:
        return None
    proc = _git(hint, "rev-parse", "--show-toplevel")
    if proc.returncode != 0:
        return None
    return Path(proc.stdout.decode("utf-8", "replace").strip())


def _commit_sha(repo: Path, spec: str) -> str | None:
    proc = _git(repo, "rev-parse", "--verify", "--quiet", f"{spec}^{{commit}}")
    if proc.returncode != 0:
        return None
    return proc.stdout.decode("utf-8", "replace").strip() or None


def _extract_archive(repo: Path, sha: str, dest: Path) -> None:
    proc = _git(repo, "archive", "--format=tar", sha)
    if proc.returncode != 0:
        detail = proc.stderr.decode("utf-8", "replace").strip()
        raise RefResolutionError(
            f"git archive failed for {sha[:12]}: {detail or 'unknown error'}")
    with tarfile.open(fileobj=io.BytesIO(proc.stdout)) as tar:
        try:
            tar.extractall(dest, filter="data")
        except TypeError:  # python < 3.12 without the filter backport
            tar.extractall(dest)


def _slice(tree: Path, repo: Path, subpath: Path | None) -> Path:
    if subpath is None:
        return tree
    try:
        prefix = subpath.resolve().relative_to(repo.resolve())
    except ValueError:
        return tree
    return tree / prefix


@contextmanager
def materialize_tree(
    spec: str,
    *,
    cwd: Path,
    subpath: Path | None = None,
) -> Iterator[tuple[Path, str]]:
    """Yield ``(tree_path, description)`` for a dir-or-ref baseline spec.

    Directories pass through untouched. Refs are extracted to a temporary
    directory that is removed on exit; the description is the spec plus the
    resolved short SHA for audit logs (e.g. ``"HEAD (a1b2c3d)"``).
    """
    candidate = Path(spec)
    if candidate.is_dir():
        yield candidate, spec
        return
    repo = _repo_root(cwd)
    if repo is None:
        raise RefResolutionError(
            f"{spec} is not a directory, and {cwd} is not inside "
            "a git repository")
    sha = _commit_sha(repo, spec)
    if sha is None:
        raise RefResolutionError(
            f"{spec} is not a directory and does not resolve to a "
            f"commit in {repo}")
    with tempfile.TemporaryDirectory(prefix="ironrule-ref-") as tmp:
        tree = Path(tmp)
        _extract_archive(repo, sha, tree)
        sliced = _slice(tree, repo, subpath)
        if not sliced.is_dir():
            raise RefResolutionError(
                f"{subpath} does not exist at {spec} ({sha[:7]})")
        yield sliced, f"{spec} ({sha[:7]})"


def changed_files(
    cwd: Path,
    *,
    ref: str | None = None,
    staged: bool = False,
    subpath: Path | None = None,
) -> frozenset[str]:
    """Repo-relative paths changed in the working tree (or staged).

    ``staged`` scopes to ``git diff --cached`` (pre-commit gate); ``ref``
    scopes to ``git diff <ref>`` plus untracked files — the full pending
    delta a PR carries. Deleted paths are dropped (nothing to scan).
    Returned paths are relative to ``subpath`` when given, mirroring
    ``materialize_tree``'s slice semantics.
    """
    repo = _repo_root(cwd)
    if repo is None:
        raise RefResolutionError(
            f"{cwd} is not inside a git repository "
            "(--staged/--changed need one)")
    if staged:
        args = ("diff", "--cached", "--name-only", "--diff-filter=d")
    else:
        if ref is None:
            raise RefResolutionError("changed_files needs a ref or staged=True")
        if _commit_sha(repo, ref) is None:
            raise RefResolutionError(
                f"{ref} does not resolve to a commit in {repo}")
        args = ("diff", "--name-only", "--diff-filter=d", ref)
    proc = _git(repo, *args)
    if proc.returncode != 0:
        raise RefResolutionError(
            f"git {' '.join(args)} failed: "
            f"{proc.stderr.decode('utf-8', 'replace').strip()}")
    files = {line for line in
             proc.stdout.decode("utf-8", "replace").splitlines() if line}
    if not staged:
        others = _git(repo, "ls-files", "--others", "--exclude-standard")
        if others.returncode == 0:
            files.update(line for line in
                         others.stdout.decode("utf-8", "replace")
                         .splitlines() if line)
    if subpath is not None:
        try:
            prefix = subpath.resolve().relative_to(repo.resolve())
        except ValueError:
            return frozenset()
        base = "" if prefix.as_posix() == "." else prefix.as_posix()
        if base:
            files = {f[len(base) + 1:] for f in files
                     if f.startswith(base + "/")}
    return frozenset(files)
