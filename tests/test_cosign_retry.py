import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("fail_until,expected_calls,success", [(0, 1, True), (2, 3, True), (99, 4, False)])
def test_signing_retries_are_bounded_and_keep_arguments(tmp_path, fail_until, expected_calls, success):
    binary = tmp_path / "bin"
    binary.mkdir()
    (binary / "cosign").write_text("""#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
p = Path(os.environ['CALLS'])
rows = json.loads(p.read_text()) if p.exists() else []
rows.append(sys.argv[1:]); p.write_text(json.dumps(rows))
sys.exit(17 if len(rows) <= int(os.environ['FAIL_UNTIL']) else 0)
""")
    (binary / "sleep").write_text("""#!/usr/bin/env python3
import os, sys
with open(os.environ['SLEEPS'], 'a') as f: f.write(sys.argv[1] + '\\n')
""")
    for path in binary.iterdir():
        path.chmod(0o755)
    env = {
        **os.environ,
        "PATH": str(binary) + ":" + os.environ["PATH"],
        "CALLS": str(tmp_path / "calls"),
        "SLEEPS": str(tmp_path / "sleeps"),
        "FAIL_UNTIL": str(fail_until),
    }
    args = ["attest", "--yes", "--predicate", "path with spaces.json", "repo@sha256:abc"]
    result = subprocess.run(
        ["bash", str(ROOT / "scripts/cosign-retry.sh"), *args], env=env, capture_output=True, timeout=10
    )
    assert (result.returncode == 0) is success
    if not success:
        assert result.returncode == 17
    import json

    calls = json.loads((tmp_path / "calls").read_text())
    assert calls == [args] * expected_calls
    pauses = (tmp_path / "sleeps").read_text().splitlines() if expected_calls > 1 else []
    assert pauses == ["15", "30", "60"][: expected_calls - 1]


def test_retry_wrapper_never_disables_transparency_checks():
    script = (ROOT / "scripts/cosign-retry.sh").read_text()
    assert "--tlog-upload=false" not in script
    assert "--insecure-ignore" not in script
    assert "eval " not in script
