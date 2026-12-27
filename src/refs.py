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


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess:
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
