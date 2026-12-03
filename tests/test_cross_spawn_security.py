from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CHECK = ROOT / "docker/scripts/check-cross-spawn.mjs"


def package(path, name, version, **metadata):
    path.mkdir(parents=True, exist_ok=True)
    (path / "package.json").write_text(json.dumps({
        "name": name, "version": version, **metadata,
    }), encoding="utf-8")
    if name == "cross-spawn":
        (path / "index.js").write_text(
            "const cp = require('node:child_process'); "
            "module.exports = Object.assign(cp.spawn, {sync: cp.spawnSync});\n",
            encoding="utf-8",
        )


def check(root):
    return subprocess.run(
        ["node", str(CHECK), "7.1.1", str(root)],
        capture_output=True, text=True, timeout=30, check=False,
    )


def test_runtime_check_covers_nested_copies_and_consumer_resolution(tmp_path):
    package(tmp_path / "node_modules/cross-spawn", "cross-spawn", "7.1.1")
    package(tmp_path, "application", "1.0.0", dependencies={"cross-spawn": "^7.0.0"})
    package(tmp_path / "node_modules/consumer", "consumer", "1.0.0", dependencies={"cross-spawn": "^7.0.0"})
    package(tmp_path / "node_modules/consumer/node_modules/cross-spawn", "cross-spawn", "7.1.1")
    package(tmp_path / "build-recipes", "security-overlay-builder", "1.0.0",
            dependencies={"cross-spawn": "7.1.1"})
    (tmp_path / "node_modules/missing-optional-bin").symlink_to(tmp_path / "absent")
    result = check(tmp_path)
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["copies"] == 2
    assert payload["consumers"] == 2
    assert payload["spawn_smoke"] is True


@pytest.mark.parametrize("version", ["7.0.6", "7.1.0", "6.0.7"])
def test_runtime_check_rejects_remaining_vulnerable_nested_copy(tmp_path, version):
    package(tmp_path / "node_modules/cross-spawn", "cross-spawn", "7.1.1")
    package(tmp_path / "node_modules/consumer/node_modules/cross-spawn", "cross-spawn", version)
    result = check(tmp_path)
    assert result.returncode != 0
    assert "cross-spawn version mismatch" in result.stderr


def test_runtime_check_rejects_missing_dependency(tmp_path):
    package(tmp_path, "application", "1.0.0", dependencies={"cross-spawn": "^7.0.0"})
    result = check(tmp_path)
    assert result.returncode != 0
    assert "no cross-spawn installation" in result.stderr


def test_runtime_check_rejects_resolution_outside_scanned_roots(tmp_path):
    root = tmp_path / "app"
    package(root / "node_modules/unrelated/node_modules/cross-spawn", "cross-spawn", "7.1.1")
    package(root, "application", "1.0.0", dependencies={"cross-spawn": "^7.0.0"})
    package(tmp_path / "node_modules/cross-spawn", "cross-spawn", "7.1.1")
    result = check(root)
    assert result.returncode != 0
    assert "outside scanned installations" in result.stderr


def test_runtime_check_rejects_broken_spawn_compatibility(tmp_path):
    path = tmp_path / "node_modules/cross-spawn"
    package(path, "cross-spawn", "7.1.1")
    (path / "index.js").write_text(
        "module.exports = {sync: () => ({status: 0, stdout: 'corrupted arguments'})};\n",
        encoding="utf-8",
    )
    result = check(tmp_path)
    assert result.returncode != 0
    assert "spawnSync argument preservation failed" in result.stderr
