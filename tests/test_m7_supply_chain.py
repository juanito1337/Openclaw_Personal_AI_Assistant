from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from test_nextcloud_setup_container import _initialize_policy_fixture

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/m7_supply_chain.py"
DEPLOY_VERIFY = ROOT / "docker/scripts/verify-image-supply-chain.sh"
DEPLOY = ROOT / "docker/scripts/deploy.sh"


def load_module():
    spec = importlib.util.spec_from_file_location("m7_supply_chain", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def copy_supply_chain_fixture(root: Path) -> None:
    paths = (
        ".dockerignore",
        ".github/workflows/ci.yml",
        ".github/workflows/container.yml",
        "Dockerfile",
        "docker/supply-chain.lock.json",
        "docker/scripts/verify-image-supply-chain.sh",
        "docker/scripts/check-cross-spawn.mjs",
        "docker/openclaw-plugins/contract.json",
        "docker/openclaw-plugins/package.json",
        "docker/openclaw-plugins/package-lock.json",
        "docker/openclaw-security-overrides/package.json",
        "docker/openclaw-security-overrides/package-lock.json",
    )
    for name in paths:
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, target)


class M7SupplyChainTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.module = load_module()

    def test_lock_and_all_workflow_actions_are_immutable(self) -> None:
        report = self.module.verify_lock(ROOT)
        self.assertTrue(report["ok"])
        self.assertGreaterEqual(report["base_images"], 2)
        self.assertGreaterEqual(report["runtime_package_pins"], 1)
        self.assertEqual(report["runtime_security_overrides"], 3)
        self.assertEqual(report["immutable_openclaw_plugins"], 3)
        self.assertGreaterEqual(report["github_actions"], 8)

    def test_workflow_guard_covers_yaml_files_and_rejects_action_flow_maps(self) -> None:
        commit = "a" * 40
        for suffix in ("yaml", "flow-map"):
            with self.subTest(suffix=suffix), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                copy_supply_chain_fixture(root)
                ci = root / ".github/workflows/ci.yml"
                if suffix == "yaml":
                    ci = ci.rename(ci.with_suffix(".yaml"))
                    prefix = f"      - uses: outside/action@{commit}\n"
                    expected = r"unlocked GitHub Action: outside/action.*ci\.yaml"
                else:
                    prefix = f"      - {{uses: outside/action@{commit}}}\n"
                    expected = r"ci\.yml:.*unsupported.*uses"
                text = ci.read_text(encoding="utf-8").replace("    steps:\n", f"    steps:\n{prefix}", 1)
                ci.write_text(text, encoding="utf-8")
                with self.assertRaisesRegex(self.module.ContractError, expected):
                    self.module.verify_lock(root)

    def test_container_permission_profile_uses_the_exact_workflow_filename(self) -> None:
        for operation in ("rename", "copy"):
            with self.subTest(operation=operation), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                copy_supply_chain_fixture(root)
                workflow = root / ".github/workflows/container.yml"
                if operation == "rename":
                    workflow.rename(workflow.with_suffix(".yaml"))
                else:
                    shutil.copyfile(workflow, workflow.with_suffix(".yaml"))
                with self.assertRaisesRegex(self.module.ContractError, r"container\.yaml: job permissions"):
                    self.module.verify_lock(root)

    def test_external_runtime_plugins_are_exactly_locked(self) -> None:
        lock = self.module.load_lock()["immutable_openclaw_plugins"]
        package_lock_path = ROOT / "docker/openclaw-plugins/package-lock.json"
        self.assertEqual(
            self.module.sha256_file(package_lock_path),
            lock["package_lock_sha256"],
        )
        package_lock = json.loads(package_lock_path.read_text(encoding="utf-8"))
        for name, contract in lock["packages"].items():
            installed = package_lock["packages"][f"node_modules/{name}"]
            self.assertEqual(installed["version"], contract["version"])
            self.assertEqual(installed["integrity"], contract["integrity"])

        compose = (ROOT / "compose.yaml").read_text(encoding="utf-8")
        self.assertIn('OPENCLAW_NIX_MODE: "1"', compose)

    def test_runtime_security_overrides_are_exactly_locked(self) -> None:
        lock = self.module.load_lock()["runtime_security_overrides"]
        package_lock_path = ROOT / "docker/openclaw-security-overrides/package-lock.json"
        self.assertEqual(self.module.sha256_file(package_lock_path), lock["package_lock_sha256"])
        package_lock = json.loads(package_lock_path.read_text(encoding="utf-8"))
        proxy_addr = package_lock["packages"]["node_modules/proxy-addr"]
        self.assertEqual(proxy_addr["version"], "2.0.8")
        self.assertEqual(proxy_addr["integrity"], lock["packages"]["proxy-addr"]["integrity"])
        self.assertEqual(lock["packages"]["proxy-addr"]["reason"], "CVE-2026-90711")
        dompurify = package_lock["packages"]["node_modules/dompurify"]
        self.assertEqual(dompurify["version"], "3.4.17")
        self.assertEqual(dompurify["integrity"], lock["packages"]["dompurify"]["integrity"])
        self.assertEqual(lock["packages"]["dompurify"]["reason"], "GHSA-cg2g-xh64-v4q7")
        self.assertEqual(
            lock["packages"]["dompurify"]["shasum"], "074bbb24eaa419535ac19ffe7f663104b0e1543d"
        )
        self.assertEqual(
            dompurify["integrity"],
            "sha512-B/pSlYVHQ58kqISD/yDjuJ1yfzI34m1gF4lAod2bwSRhiN4K5Cl3H8Af7hqB2PmTL911tdEudnnXn5FnhRoz0w==",
        )
        self.assertEqual(
            package_lock["packages"][""]["dependencies"],
            {"cross-spawn": "7.1.1", "dompurify": "3.4.17", "proxy-addr": "2.0.8"},
        )

        dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
        self.assertIn("FROM ${NODE_BASE_IMAGE} AS openclaw-security-override-builder", dockerfile)
        self.assertIn("/app/node_modules/proxy-addr/package.json", dockerfile)
        self.assertIn("/app/node_modules/dompurify/package.json", dockerfile)
        self.assertIn(
            "COPY --from=openclaw-security-override-builder /overrides/node_modules/dompurify",
            dockerfile,
        )

    def test_runtime_security_override_version_and_integrity_drift_fail_closed(self) -> None:
        package_lock_path = ROOT / "docker/openclaw-security-overrides/package-lock.json"
        original_load = self.module.load_json
        for name in ("proxy-addr", "dompurify", "cross-spawn"):
            for field in ("version", "integrity"):
                with self.subTest(package=name, field=field):
                    def changed_metadata(path: Path, package: str = name, key: str = field) -> dict:
                        payload = original_load(path)
                        if path == package_lock_path:
                            payload["packages"][f"node_modules/{package}"][key] = "untrusted"
                        return payload

                    with (
                        mock.patch.object(self.module, "load_json", side_effect=changed_metadata),
                        self.assertRaisesRegex(
                            self.module.ContractError,
                            f"runtime security override {field} mismatch: {name}",
                        ),
                    ):
                        self.module.verify_lock(ROOT)

    def test_runtime_security_override_lock_digest_drift_fails_closed(self) -> None:
        package_lock_path = ROOT / "docker/openclaw-security-overrides/package-lock.json"
        original_digest = self.module.sha256_file
        with (
            mock.patch.object(
                self.module,
                "sha256_file",
                side_effect=lambda path: "0" * 64 if path == package_lock_path else original_digest(path),
            ),
            self.assertRaisesRegex(
                self.module.ContractError,
                "runtime security override package-lock does not match the supply-chain lock",
            ),
        ):
            self.module.verify_lock(ROOT)

    def test_cross_spawn_gate_requires_build_context_and_final_image_scope(self) -> None:
        for fault in ("excluded-helper", "late-copy", "missing-agent-root"):
            with self.subTest(fault=fault), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                copy_supply_chain_fixture(root)
                dockerfile = root / "Dockerfile"
                text = dockerfile.read_text(encoding="utf-8")
                if fault == "excluded-helper":
                    ignore = root / ".dockerignore"
                    ignore.write_text(ignore.read_text(encoding="utf-8").replace(
                        "!/docker/scripts/check-cross-spawn.mjs\n", "",
                    ), encoding="utf-8")
                    expected = "cross-spawn build check is excluded from the Docker context"
                elif fault == "late-copy":
                    text = text.replace(
                        "ENV HOME=/home/node", "COPY docker/openclaw-personal-assistant-plugin "
                        "/opt/openclaw-plugins/late-copy\nENV HOME=/home/node", 1,
                    )
                    expected = "cross-spawn build check must follow all runtime COPY instructions"
                else:
                    text = text.replace(
                        "/opt/openclaw-plugins /opt/openclaw-agent /usr/local/lib/node_modules",
                        "/opt/openclaw-plugins /usr/local/lib/node_modules",
                    )
                    expected = "cross-spawn build check must cover all immutable installation roots"
                dockerfile.write_text(text, encoding="utf-8")
                with self.assertRaisesRegex(self.module.ContractError, expected):
                    self.module.verify_lock(root)

    def test_private_repository_uses_registry_native_attestations(self) -> None:
        workflow = (ROOT / ".github/workflows/container.yml").read_text(encoding="utf-8")
        self.assertNotIn("actions/attest-build-provenance", workflow)
        self.assertNotIn("actions/attest-sbom", workflow)
        self.assertNotIn("attestations: write", workflow)
        self.assertIn("./scripts/publish-image-attestations.sh", workflow)

        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            artifacts = base / "artifacts"
            binary = base / "bin"
            binary.mkdir()
            calls = base / "cosign-calls"
            fake_cosign = binary / "cosign"
            fake_cosign.write_text(
                f"#!/bin/sh\nprintf '%s\\n' \"$*\" >> {calls}\n",
                encoding="utf-8",
            )
            fake_cosign.chmod(0o755)
            for role in ("runtime", "proxy", "maintenance"):
                directory = artifacts / role
                directory.mkdir(parents=True)
                (directory / "provenance.json").write_text(
                    json.dumps({"predicate": {"role": role}}), encoding="utf-8"
                )
                (directory / "image.spdx.json").write_text(
                    json.dumps({"spdxVersion": "SPDX-2.3"}), encoding="utf-8"
                )
            digests = ["sha256:" + value * 64 for value in ("a", "b", "c")]
            environment = os.environ.copy()
            environment.update(
                {
                    "M7_ATTESTATION_ROOT": str(artifacts),
                    "M7_COSIGN": str(fake_cosign),
                }
            )
            result = subprocess.run(
                [
                    "bash",
                    str(ROOT / "scripts/publish-image-attestations.sh"),
                    "ghcr.io/example/openclaw",
                    *digests,
                ],
                cwd=ROOT,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            invocations = calls.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(invocations), 6)
            for index, role in enumerate(("runtime", "proxy", "maintenance")):
                provenance = invocations[index * 2]
                sbom = invocations[index * 2 + 1]
                self.assertIn("attest --yes --type slsaprovenance1", provenance)
                self.assertIn(f"{artifacts}/{role}/provenance.predicate.json", provenance)
                self.assertTrue(provenance.endswith("ghcr.io/example/openclaw@" + digests[index]))
                self.assertIn("attest --yes --type spdxjson", sbom)
                self.assertTrue(sbom.endswith("ghcr.io/example/openclaw@" + digests[index]))

    def test_mutable_image_reference_is_rejected(self) -> None:
        with self.assertRaises(self.module.ContractError):
            self.module.split_reference("python:3.11-slim-bookworm")

    def test_malformed_digest_is_rejected(self) -> None:
        with self.assertRaises(self.module.ContractError):
            self.module.split_reference("python:3.11@sha256:1234")

    def test_vulnerability_policy_has_no_exception(self) -> None:
        lock = self.module.load_lock()
        self.assertEqual(
            lock["vulnerability_policy"],
            {
                "fail_severities": ["CRITICAL"],
                "ignore_unfixed": False,
                "exceptions": [],
            },
        )

    def test_source_secret_scan_has_a_writable_bounded_scratch_space(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            binary = base / "bin"
            binary.mkdir()
            calls = base / "docker-calls"
            (binary / "docker").write_text(
                f"#!/bin/sh\nprintf '%s\\n' \"$*\" >> {calls}\nexit 0\n",
                encoding="utf-8",
            )
            fake_python = binary / "python"
            fake_python.write_text(
                "#!/bin/sh\n"
                'case "$1" in\n'
                "  *m7_supply_chain.py) printf '%s\\n' 'trivy:test' ;;\n"
                "esac\n"
                "exit 0\n",
                encoding="utf-8",
            )
            for path in binary.iterdir():
                path.chmod(0o755)
            environment = os.environ.copy()
            environment.update(
                {
                    "PATH": str(binary) + os.pathsep + environment["PATH"],
                    "M7_PYTHON": str(fake_python),
                }
            )
            result = subprocess.run(
                ["bash", str(ROOT / "scripts/check-source-secrets.sh")],
                cwd=ROOT,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            invocation = calls.read_text(encoding="utf-8")
            self.assertIn("--read-only", invocation)
            self.assertIn("--network none", invocation)
            self.assertIn(
                "--tmpfs /tmp:rw,nosuid,nodev,noexec,size=256m,mode=1777",
                invocation,
            )

    def test_clean_vulnerability_report_is_accepted(self) -> None:
        report = self.module.verify_vulnerability_payload(
            {"Results": [{"Vulnerabilities": []}]},
            {"fail_severities": ["CRITICAL"]},
        )
        self.assertTrue(report["ok"])
        self.assertEqual(report["rejected"], 0)

    def test_unapproved_critical_vulnerability_is_rejected(self) -> None:
        payload = {
            "Results": [
                {
                    "Vulnerabilities": [
                        {
                            "VulnerabilityID": "CVE-2099-0001",
                            "PkgName": "fixture",
                            "Severity": "CRITICAL",
                        }
                    ]
                }
            ]
        }
        with self.assertRaisesRegex(self.module.ContractError, "CVE-2099-0001:fixture"):
            self.module.verify_vulnerability_payload(payload, {"fail_severities": ["CRITICAL"]})

    def test_workflow_permission_parser_rejects_ambient_permissions(self) -> None:
        with self.assertRaises(self.module.ContractError):
            self.module.workflow_job_permissions(
                "name: unsafe\npermissions: write-all\njobs:\n  test:\n    runs-on: ubuntu\n"
            )

    def test_valid_spdx_sbom_is_accepted(self) -> None:
        self.module.verify_sbom_payload(
            {
                "spdxVersion": "SPDX-2.3",
                "creationInfo": {"created": "2026-08-06T00:00:00Z"},
                "packages": [{"name": "fixture"}],
            }
        )

    def test_empty_spdx_sbom_is_rejected(self) -> None:
        with self.assertRaises(self.module.ContractError):
            self.module.verify_sbom_payload(
                {
                    "spdxVersion": "SPDX-2.3",
                    "creationInfo": {"created": "2026-08-06T00:00:00Z"},
                    "packages": [],
                }
            )

    def provenance(self, digest: str = "a" * 64) -> dict[str, object]:
        return {
            "_type": "https://in-toto.io/Statement/v1",
            "subject": [{"name": "fixture", "digest": {"sha256": digest}}],
            "predicateType": "https://slsa.dev/provenance/v1",
            "predicate": {
                "buildDefinition": {
                    "externalParameters": {
                        "role": "runtime",
                        "revision": "b" * 40,
                        "release": "3.4.0-r28",
                        "sbom_sha256": "c" * 64,
                    },
                    "resolvedDependencies": [{}, {}, {}],
                }
            },
        }

    def test_matching_provenance_is_accepted(self) -> None:
        self.module.verify_provenance_payload(
            self.provenance(),
            image_id="sha256:" + "a" * 64,
            role="runtime",
            revision="b" * 40,
            version="3.4.0-r28",
            sbom_sha256="c" * 64,
        )

    def test_provenance_for_other_digest_is_rejected(self) -> None:
        with self.assertRaises(self.module.ContractError):
            self.module.verify_provenance_payload(
                self.provenance("d" * 64),
                image_id="sha256:" + "a" * 64,
                role="runtime",
                revision="b" * 40,
                version="3.4.0-r28",
                sbom_sha256="c" * 64,
            )

    def test_provenance_for_other_revision_is_rejected(self) -> None:
        with self.assertRaises(self.module.ContractError):
            self.module.verify_provenance_payload(
                self.provenance(),
                image_id="sha256:" + "a" * 64,
                role="runtime",
                revision="e" * 40,
                version="3.4.0-r28",
                sbom_sha256="c" * 64,
            )

    def fake_tools(self, folder: Path) -> Path:
        binary = folder / "bin"
        binary.mkdir()
        (binary / "docker").write_text(
            "#!/bin/sh\n"
            'if [ "$1" = run ]; then\n'
            '  printf \'%s\\n\' "$*" >> "${FAKE_DOCKER_CALLS}"\n'
            '  [ "${FAKE_COSIGN_FAIL:-0}" = 0 ] || exit 1\n'
            "  exit 0\n"
            "fi\n"
            'if [ "$1" = pull ]; then exit 0; fi\n'
            "if [ \"$1 $2\" = 'image inspect' ]; then\n"
            '  case "$4" in\n'
            "    *revision*) printf '%s\\n' \"${FAKE_REVISION}\";;\n"
            "    *version*) printf '%s\\n' \"${FAKE_RELEASE}\";;\n"
            "    *openclaw.role*) printf '%s\\n' \"${FAKE_ROLE}\";;\n"
            "  esac\n"
            "  exit 0\n"
            "fi\n"
            "exit 2\n",
            encoding="utf-8",
        )
        for path in binary.iterdir():
            path.chmod(0o755)
        return binary

    def run_deploy_verifier(self, *, cosign_fail: bool = False, revision: str | None = None):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        binary = self.fake_tools(Path(temporary.name))
        calls = Path(temporary.name) / "docker-calls"
        self.docker_calls = calls
        expected = "b" * 40
        environment = os.environ.copy()
        environment.update(
            {
                "PATH": str(binary) + os.pathsep + environment["PATH"],
                "FAKE_COSIGN_FAIL": "1" if cosign_fail else "0",
                "FAKE_DOCKER_CALLS": str(calls),
                "FAKE_REVISION": revision or expected,
                "FAKE_RELEASE": "3.4.0-r28",
                "FAKE_ROLE": "runtime",
                "OPENCLAW_EXPECTED_RELEASE": "3.4.0-r28",
            }
        )
        image = "registry.example/openclaw@sha256:" + "a" * 64
        return subprocess.run(
            ["bash", str(DEPLOY_VERIFY), image, expected, "runtime"],
            env=environment,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_signed_matching_image_passes_deployment_gate(self) -> None:
        result = self.run_deploy_verifier()
        self.assertEqual(result.returncode, 0, result.stderr)
        invocations = self.docker_calls.read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(invocations), 3)
        self.assertTrue(all("run --rm --read-only" in call for call in invocations))
        self.assertTrue(all("--cap-drop ALL" in call for call in invocations))
        self.assertTrue(all("--security-opt no-new-privileges:true" in call for call in invocations))
        self.assertTrue(all("ghcr.io/sigstore/cosign/cosign:v3.1.3@sha256:" in call for call in invocations))
        self.assertIn(" verify --certificate-identity-regexp ", invocations[0])
        self.assertIn(" verify-attestation --type slsaprovenance1 ", invocations[1])
        self.assertIn(" verify-attestation --type spdxjson ", invocations[2])

    def test_unsigned_image_fails_deployment_gate(self) -> None:
        result = self.run_deploy_verifier(cosign_fail=True)
        self.assertNotEqual(result.returncode, 0)

    def test_revision_mismatch_fails_deployment_gate(self) -> None:
        result = self.run_deploy_verifier(revision="d" * 40)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Revision stimmt nicht", result.stderr)

    def test_mutable_tag_fails_before_signature_check(self) -> None:
        result = subprocess.run(
            ["bash", str(DEPLOY_VERIFY), "registry.example/openclaw:latest", "b" * 40, "runtime"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("SHA-256-Digest", result.stderr)

    def test_unsigned_release_is_rejected_before_any_stack_stop(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            binary = base / "bin"
            binary.mkdir()
            calls = base / "docker-calls"
            (binary / "docker").write_text(
                f'#!/bin/sh\nprintf \'%s\\n\' "$*" >> {calls}\n[ "$1" = info ] && exit 0\nexit 0\n',
                encoding="utf-8",
            )
            (binary / "cosign").write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
            for path in binary.iterdir():
                path.chmod(0o755)
            environment_file = base / "deployment.env"
            environment_file.write_text(
                "OPENCLAW_IMAGE=registry.example/old@sha256:" + "f" * 64 + "\n"
                "OPENCLAW_WRITE_TEST_ENABLED=false\n"
                "OPENCLAW_EXPECTED_SOURCE_REVISION=" + "b" * 40 + "\n",
                encoding="utf-8",
            )
            environment = os.environ.copy()
            environment.update(
                {
                    "PATH": str(binary) + os.pathsep + environment["PATH"],
                    "OPENCLAW_DEPLOY_ENV": str(environment_file),
                    "OPENCLAW_COMPOSE_FILE": str(ROOT / "compose.yaml"),
                }
            )
            digest = "registry.example/openclaw@sha256:" + "a" * 64
            result = subprocess.run(
                ["bash", str(DEPLOY), digest, digest, digest],
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(result.returncode, 0)
            observed_calls = calls.read_text(encoding="utf-8")
            self.assertIn("info", observed_calls)
            self.assertNotIn("compose stop", observed_calls)

    def test_requested_deployment_revision_survives_persisted_defaults(self) -> None:
        persisted = "b" * 40
        candidate = "fixture.invalid/candidate@sha256:" + "a" * 64
        for requested in (None, "c" * 40, "", "invalid"):
            with self.subTest(requested=requested), tempfile.TemporaryDirectory() as temporary:
                base = Path(temporary)
                scripts = base / "scripts"
                scripts.mkdir()
                for name in ("deploy.sh", "common.sh"):
                    shutil.copy2(ROOT / "docker/scripts" / name, scripts / name)
                verifier = scripts / "verify-image-supply-chain.sh"
                verifier.write_text(
                    '#!/bin/sh\nprintf "%s\\n" "$2" >> "$REVISION_PROBE"\nexit 0\n',
                    encoding="utf-8",
                )
                verifier.chmod(0o755)
                maintenance = scripts / "check-maintenance-runtime.sh"
                maintenance.write_text("#!/bin/sh\nexit 47\n", encoding="utf-8")
                maintenance.chmod(0o755)
                binary = base / "bin"
                binary.mkdir()
                installed = base / "openclaw"
                (installed / "state").mkdir(parents=True)
                (installed / "secrets").mkdir()
                _initialize_policy_fixture(installed)
                feature = '{{index .Config.Labels "org.opencontainers.image.openclaw.nextcloud-access"}}'
                for name, body in {
                    "docker": (
                        'printf "%s\\n" "$*" >> "$DOCKER_PROBE"\n'
                        'case "$*" in\n'
                        '  info) exit 0 ;;\n'
                        f"  'image inspect --format {feature} {candidate}') echo 1 ;;\n"
                        "  'container ls --all --filter name=^/openclaw-talk-proxy$ "
                        "--format {{.State}}') exit 0 ;;\n"
                        "  *) exit 1 ;;\nesac\n"
                    ),
                    "systemctl": "exit 1\n",
                }.items():
                    stub = binary / name
                    stub.write_text("#!/bin/sh\n" + body, encoding="utf-8")
                    stub.chmod(0o755)
                environment_file = base / "deployment.env"
                environment_file.write_text(
                    "OPENCLAW_IMAGE=fixture.invalid/previous:runtime\n"
                    "OPENCLAW_CURRENT_RUNTIME=docker\n"
                    "OPENCLAW_TALK_PROXY_ENABLED=false\n"
                    "OPENCLAW_WRITE_TEST_ENABLED=false\n"
                    f"OPENCLAW_EXPECTED_SOURCE_REVISION={persisted}\n",
                    encoding="utf-8",
                )
                environment = {
                    "PATH": f"{binary}:{os.defpath}",
                    "HOME": str(base),
                    "OPENCLAW_ROOT": str(installed),
                    "OPENCLAW_DEPLOY_ENV": str(environment_file),
                    "REVISION_PROBE": str(base / "revision"),
                    "DOCKER_PROBE": str(base / "docker-calls"),
                }
                if requested is not None:
                    environment["OPENCLAW_EXPECTED_SOURCE_REVISION"] = requested
                result = subprocess.run(
                    [str(scripts / "deploy.sh"), candidate, candidate, candidate],
                    env=environment, capture_output=True, text=True, check=False,
                )
                if requested in ("", "invalid"):
                    self.assertEqual(result.returncode, 2, result.stderr)
                    self.assertFalse((base / "revision").exists())
                else:
                    self.assertEqual(result.returncode, 47, result.stderr)
                    self.assertEqual(
                        (base / "revision").read_text().splitlines(), [requested or persisted] * 3,
                    )
                self.assertNotIn("stop", (base / "docker-calls").read_text())

    def test_compose_assigns_minimal_role_images(self) -> None:
        result = subprocess.run(
            [
                "docker",
                "compose",
                "--env-file",
                "docker/deployment.env.example",
                "-f",
                "compose.yaml",
                "--profile",
                "maintenance",
                "config",
                "--format",
                "json",
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        services = json.loads(result.stdout)["services"]
        self.assertTrue(services["ollama-proxy"]["image"].endswith("-proxy"))
        self.assertTrue(services["clamav-update"]["image"].endswith("-maintenance"))
        self.assertEqual(services["gateway"]["image"], services["mail-worker"]["image"])

    def test_image_label_contract_rejects_wrong_role(self) -> None:
        labels = {
            "org.opencontainers.image.version": "3.4.0-r28",
            "org.opencontainers.image.revision": "b" * 40,
            "org.opencontainers.image.openclaw.role": "proxy",
            "org.opencontainers.image.created": "2026-08-06T00:00:00Z",
            "org.opencontainers.image.source": "https://example.invalid/repo",
            "org.opencontainers.image.base.name": "python:3.11",
            "org.opencontainers.image.base.digest": "sha256:" + "a" * 64,
        }
        with self.assertRaises(self.module.ContractError):
            self.module.verify_labels(labels, role="runtime", revision="b" * 40, version="3.4.0-r28")


class LocalTufDeploymentTests(unittest.TestCase):
    def run_verifier(self, mode="ok", *, invalid_source=False, revision=None):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        base = Path(temporary.name)
        repository = base / "repository"
        repository.mkdir(mode=0o700)
        for name in ("timestamp.json", "1.root.json", "1.snapshot.json", "1.targets.json"):
            (repository / name).write_text("{}")
        binary = base / "bin"
        binary.mkdir()
        docker = binary / "docker"
        docker.write_text(
            "#!/usr/bin/env python3\n"
            "import json, os, pathlib, sys\n"
            "args = sys.argv[1:]\n"
            "with open(os.environ['CALLS'], 'a') as stream: stream.write(json.dumps(args)+'\\n')\n"
            "mode = os.environ['MODE']\n"
            "if args[0] == 'run':\n"
            "    if 'initialize' in args:\n"
            "        if mode == 'init-failure': sys.exit(17)\n"
            "        mounts = [args[i+1] for i, arg in enumerate(args) if arg == '--volume']\n"
            "        cache = pathlib.Path(next(m.split(':')[0] for m in mounts if ':/cache:' in m))\n"
            "        if 'TUF_ROOT=/cache/tuf' not in args: sys.exit(21)\n"
            "        cache = cache/'tuf'\n"
            "        cache.mkdir()\n"
            "        if mode != 'missing-target':\n"
            "            (cache/'targets').mkdir()\n"
            "            (cache/'targets/trusted_root.json').write_text('{}')\n"
            "        expiry = '01 Jan 20 00:00 UTC' if mode == 'expired' else '01 Jan 36 00:00 UTC'\n"
            "        metadata = {role+'.json': {'version': 1, 'len': 2, 'expiration': expiry}\n"
            "                    for role in ('root', 'timestamp', 'snapshot', 'targets')}\n"
            "        if mode == 'partial-status': del metadata['timestamp.json']\n"
            "        print('Root status: \\n'+json.dumps({'local': str(cache), 'remote': 'file:///repository',\n"
            "              'metadata': metadata, 'targets': ['trusted_root.json']}))\n"
            "    elif mode == 'signature-failure' and 'verify' in args: sys.exit(18)\n"
            "    elif mode == 'provenance-failure' and 'slsaprovenance1' in args: sys.exit(19)\n"
            "    elif mode == 'sbom-failure' and 'spdxjson' in args: sys.exit(20)\n"
            "elif args[:2] == ['image', 'inspect']:\n"
            "    label = args[3]\n"
            "    print(os.environ['REVISION'] if 'revision' in label else\n"
            "          'runtime' if 'openclaw.role' in label else '3.4.0-r28')\n"
        )
        docker.chmod(0o700)
        environment = dict(os.environ, PATH=str(binary) + os.pathsep + os.environ["PATH"],
                           CALLS=str(base / "calls"), MODE=mode, REVISION=revision or "b" * 40,
                           OPENCLAW_EXPECTED_RELEASE="3.4.0-r28",
                           OPENCLAW_SIGSTORE_TUF_REPOSITORY="relative" if invalid_source else str(repository))
        result = subprocess.run(
            ["bash", str(DEPLOY_VERIFY), "registry.example/openclaw@sha256:" + "a" * 64,
             "b" * 40, "runtime"], env=environment, capture_output=True, text=True, check=False,
        )
        calls = base / "calls"
        self.calls = [json.loads(line) for line in calls.read_text().splitlines()] if calls.exists() else []
        return result

    def test_local_transport_initializes_from_embedded_root_and_keeps_all_checks(self):
        result = self.run_verifier()
        self.assertEqual(result.returncode, 0, result.stderr)
        runs = [call for call in self.calls if call[0] == "run"]
        self.assertEqual(len(runs), 4)
        initialize = runs[0]
        self.assertIn("initialize", initialize)
        self.assertIn("file:///repository", initialize)
        self.assertEqual(initialize[initialize.index("--network") + 1], "none")
        self.assertNotIn("--root", initialize)
        for call in runs:
            self.assertIn("--read-only", call)
            self.assertIn("no-new-privileges:true", call)
            self.assertIn("ALL", call)
            self.assertTrue(any(
                item.startswith("ghcr.io/sigstore/cosign/cosign:v3.1.3@sha256:") for item in call
            ))
        for call in runs[1:]:
            self.assertIn("--trusted-root", call)
            self.assertIn("--certificate-identity-regexp", call)
            self.assertIn("https://token.actions.githubusercontent.com", call)
            mount = next(item for item in call if item.endswith(":/verified/trusted_root.json:ro"))
            self.assertFalse(Path(mount.split(":")[0]).exists(), "private cache must be removed")
        self.assertIn("slsaprovenance1", runs[2])
        self.assertIn("spdxjson", runs[3])
        self.assertTrue(any(call[0] == "pull" for call in self.calls))

    def test_invalid_local_source_fails_before_docker(self):
        result = self.run_verifier(invalid_source=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.calls, [])

    def test_failed_initialization_or_incomplete_evidence_never_verifies_or_pulls(self):
        for mode in ("init-failure", "missing-target", "expired", "partial-status"):
            with self.subTest(mode=mode):
                result = self.run_verifier(mode)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(len(self.calls), 1)
                self.assertIn("initialize", self.calls[0])

    def test_each_failed_signature_check_stops_before_pull(self):
        for mode in ("signature-failure", "provenance-failure", "sbom-failure"):
            with self.subTest(mode=mode):
                result = self.run_verifier(mode)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(any(call[0] == "pull" for call in self.calls))

    def test_local_transport_preserves_revision_guard(self):
        result = self.run_verifier(revision="d" * 40)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Revision stimmt nicht", result.stderr)


if __name__ == "__main__":
    unittest.main()
