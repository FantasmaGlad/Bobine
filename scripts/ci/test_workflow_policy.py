from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PLAY = (ROOT / ".github/workflows/play-aab.yml").read_text(encoding="utf-8")
CI = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
REFRESH = (ROOT / ".github/workflows/refresh-package-repositories.yml").read_text(encoding="utf-8")
RESOLVE = (ROOT / "scripts/ci/resolve-release.py").read_text(encoding="utf-8")


class TagTriggerTests(unittest.TestCase):
    def test_ci_listens_only_to_tags_resolve_release_accepts(self):
        stable = re.search(r're\.fullmatch\(r"(V\\d\+\\\.\\d\+\\\.\\d\+)", stable_tag\)', RESOLVE)
        self.assertIsNotNone(stable, "pattern of the Stable tags not found in resolve-release.py")
        match = re.search(r"^    tags: \[(.*)\]$", CI, flags=re.M)
        self.assertIsNotNone(match)
        self.assertEqual(match.group(1).replace('"', "'"), "'V*'")


class TagCheckoutTests(unittest.TestCase):
    def test_every_repository_checkout_builds_the_requested_tag(self):
        steps = re.findall(r"^      - uses: actions/checkout@[^\n]*\n((?:        [^\n]*\n|          [^\n]*\n)*)", CI, flags=re.M)
        self.assertGreater(len(steps), 20)
        for block in steps:
            if "repository:" in block:
                continue
            if "path: .workflow-tools" in block:
                continue
            self.assertIn("ref: ${{ inputs.tag }}", block, block)


def jobs(text: str) -> dict[str, str]:
    body = text.split("\njobs:\n", 1)[1]
    parts = re.split(r"^  ([a-z0-9-]+):$", body, flags=re.M)
    return dict(zip(parts[1::2], parts[2::2]))


class DroitsEtDelaisTests(unittest.TestCase):
    def test_token_permissions_are_reduced_at_workflow_level(self):
        self.assertRegex(CI, r"(?m)^permissions:\n  contents: read\n")

    def test_every_job_has_a_timeout(self):
        for name, body in jobs(CI).items():
            self.assertRegex(body, r"(?m)^    timeout-minutes: \d+$", f"job {name} without timeout-minutes")


class SigningEnvironmentTests(unittest.TestCase):
    def test_every_job_reading_a_signing_secret_runs_in_its_environment(self):
        environments = {"ANDROID_KEYSTORE_BASE64": "android-signing", "APT_GPG_PRIVATE_KEY": "package-signing", "PACKAGES_DEPLOY_KEY": "package-signing"}
        readers = 0
        for text in (CI, PLAY, REFRESH):
            for name, body in jobs(text).items():
                for secret, environment in environments.items():
                    if f"secrets.{secret}" not in body:
                        continue
                    readers += 1
                    self.assertRegex(body, rf"(?m)^    environment:\n      name: [^\n]*\b{environment}\b[^\n]*\n      deployment: false$", f"job {name} lit {secret} hors de {environment}")
        self.assertGreaterEqual(readers, 10)


class PipefailTests(unittest.TestCase):
    def test_git_log_is_never_truncated_by_a_pipe(self):
        for path in sorted((ROOT / ".github").rglob("*.yml")):
            text = path.read_text(encoding="utf-8")
            self.assertNotRegex(text, r"git log[^\n|]*\|\s*head\b", f"{path.name}: git log | head dies with SIGPIPE under pipefail, use git log -n")


class PlayBundlesTests(unittest.TestCase):
    def test_play_bundles_are_never_published_on_the_release(self):
        for interdit in ("attach_to_release", "gh release", "contents: write"):
            self.assertNotIn(interdit, PLAY)
        self.assertRegex(PLAY, r"(?m)^permissions:\n  contents: read\n")
        self.assertRegex(PLAY, r"(?m)^    timeout-minutes: \d+$")

    def test_published_files_depend_on_no_cache(self):
        parts = jobs(CI)
        publies = {name: parts[name] for name in (
            "android-build", "android-signing", "windows-build", "windows-build-arm64", "linux-deb", "macos-build",
            "linux-packages", "linux-package-signing", "release-stable",
        )}
        publies["play-aab"] = PLAY
        for name, body in publies.items():
            self.assertNotIn("actions/cache@", body, name)
            self.assertNotRegex(body, r"(?m)^ +cache: ", name)
        self.assertIn("package-manager-cache: false", PLAY)


class ToolchainRustTests(unittest.TestCase):
    JOBS_RUST = (
        "backend", "devices-sidecar", "media-component", "android-build", "android-startup",
        "windows-build", "windows-build-arm64", "macos-build",
    )

    def test_every_job_calling_cargo_installs_the_toolchain_first(self):
        parts = jobs(CI)
        self.assertIn("rustup toolchain install", parts["linux-deb"])
        for name in self.JOBS_RUST:
            body = parts[name]
            install = body.find("rustup toolchain install")
            self.assertGreaterEqual(install, 0, f"job {name} without rustup toolchain install")
            appel = re.search(r"(?m)^[^#\n]*(\bcargo (build|clippy|test|fmt)\b|build-media-android\.sh)", body)
            self.assertIsNotNone(appel, f"job {name} without a cargo call: stale list")
            self.assertLess(install, appel.start(), f"job {name}: cargo before the toolchain is installed")


class DocumentationSeuleTests(unittest.TestCase):

    PORTEES = {
        "workflow-checks": "workflows", "frontend": "frontend", "firefox-smoke": "code", "backend": "code", "backend-android-compat": "code",
        "install-script": "install", "devices-sidecar": "devices", "media-component": "media",
        "android-build": "android", "android-startup": "android", "windows-build": "packaging",
        "windows-build-arm64": "packaging", "linux-deb": "packaging", "macos-build": "packaging",
    }

    def test_every_build_job_depends_on_the_scope(self):
        parts = jobs(CI)
        for name, portee in self.PORTEES.items():
            self.assertIn(f"    if: needs.version.outputs.{portee} == 'true'", parts[name], name)

    def test_a_pull_request_builds_no_package_without_reason(self):
        version = jobs(CI)["version"]
        self.assertIn('if [ "$GITHUB_EVENT_NAME" != pull_request ]; then\n            portee true; exit 0', version)
        for cle in ("frontend", "install", "packaging", "android", "media", "devices", "workflows"):
            self.assertIn(f'echo "{cle}=$(touche ', version)

    def test_every_artifact_has_a_short_retention(self):
        for texte in (CI, PLAY):
            envois = re.findall(
                r"uses: actions/upload-artifact@[^\n]*\n(?:[^\n]*\n){0,2}? +with:\n +retention-days: (\d+)\n +name: ([^\n]+)\n",
                texte,
            )
            self.assertEqual(len(envois), texte.count("actions/upload-artifact@"))
            for duree, nom in envois:
                self.assertEqual(duree, "3" if texte is PLAY and nom.startswith("bobine-play-aab-") else "1", nom)
        self.assertIn("name: bobine-play-aab-", PLAY)

    def test_a_successful_run_deletes_its_artifacts(self):
        prune = jobs(CI)["prune-artifacts"]
        needs = re.search(r"needs: \[(.*)\]", prune).group(1).split(", ")
        terminal = {"ci-ok", "linux-package-signing", "release-stable", "release-gitlab", "release-beta", "release-canary", "publish-linux-packages"}
        self.assertEqual(set(needs), terminal)
        self.assertIn("!contains(needs.*.result, 'failure')", prune)
        self.assertIn("actions/runs/$GITHUB_RUN_ID/artifacts", prune)
        self.assertIn("gh api -X DELETE \"repos/$GITHUB_REPOSITORY/actions/artifacts/$id\"", prune)
        self.assertIn("      actions: write\n", prune)

    def test_a_closed_pull_request_deletes_its_caches(self):
        caches = (ROOT / ".github/workflows/pr-caches.yml").read_text(encoding="utf-8")
        self.assertIn("    types: [closed]\n", caches)
        self.assertIn("refs/pull/${{ github.event.pull_request.number }}/merge", caches)
        self.assertIn("gh api -X DELETE \"repos/$GITHUB_REPOSITORY/actions/caches/$id\"", caches)

    def test_codeql_analyses_only_the_touched_languages(self):
        parts = jobs(CI)
        self.assertIn("    if: needs.version.outputs.codeql != '[]'\n", parts["codeql"])
        self.assertIn("        language: ${{ fromJSON(needs.version.outputs.codeql) }}\n", parts["codeql"])
        self.assertIn("          CODEQL: ${{ needs.version.outputs.codeql != '[]' }}\n", parts["ci-ok"])
        self.assertIn('controle codeql "${{ needs.codeql.result }}" "$CODEQL"', parts["ci-ok"])
        for langue in ("actions", "python", "javascript-typescript", "rust", "java-kotlin"):
            self.assertIn(f"langues+=('\"{langue}\"')", parts["version"])
            self.assertIn(f'"{langue}"', parts["version"].split("portee() {", 1)[1].split("\n          }\n", 1)[0])

    def test_tag_and_manual_run_build_everything(self):
        version = jobs(CI)["version"]
        self.assertIn('[ "$GITHUB_EVENT_NAME" = workflow_dispatch ] || [[ "$GITHUB_REF" == refs/tags/* ]]', version)

    def test_ci_ok_accepts_a_skipped_job_only_outside_its_scope(self):
        ci_ok = jobs(CI)["ci-ok"]
        self.assertIn('{ [ "$3" = false ] && [ "$2" = skipped ]; }', ci_ok)
        for name, portee in self.PORTEES.items():
            self.assertIn(f'controle {name} "${{{{ needs.{name}.result }}}}" "${portee.upper()}"', ci_ok)


class AndroidSigningIsolationTests(unittest.TestCase):
    SIGN_ACTION = (ROOT / ".github/actions/sign-android-packages/action.yml").read_text(encoding="utf-8")
    BUILD_TOOLS = ("gradlew", "npm ", "cargo ", "pip install", "setup-node", "setup-java", "setup-python", "setup-android", "rustup")

    def builders_and_signers(self):
        ci, play = jobs(CI), jobs(PLAY)
        return ((ci["android-build"], ci["android-signing"]), (play["aab"], play["sign"]))

    def test_the_builds_run_without_any_secret_or_environment(self):
        for build, _sign in self.builders_and_signers():
            self.assertNotIn("secrets.", build)
            self.assertNotIn("environment:", build)
            self.assertIn("gradlew", build)

    def test_the_signing_jobs_run_no_build_tool_and_only_read(self):
        for _build, sign in self.builders_and_signers():
            self.assertRegex(sign, r"(?m)^    environment:\n      name: android-signing\n      deployment: false$")
            self.assertIn("    permissions:\n      contents: read\n", sign)
            for tool in self.BUILD_TOOLS:
                self.assertNotIn(tool, sign)
            self.assertIn("path: .workflow-tools", sign)
            self.assertIn("sparse-checkout: |", sign)
            self.assertIn("uses: ./.workflow-tools/.github/actions/sign-android-packages", sign)
            self.assertIn("verify-apk-cert.sh", sign)
            self.assertIn("verify-android-bundles.py", sign)
            self.assertLess(sign.index("sign-android-packages #"), sign.index("verify-apk-cert.sh"))

    def test_the_keystore_is_removed_even_when_signing_fails(self):
        removal = self.SIGN_ACTION[self.SIGN_ACTION.index("Remove the keystore"):]
        self.assertIn("if: always()", removal)
        self.assertIn('rm -f "$RUNNER_TEMP/bobine-release.keystore"', removal)
        self.assertIn("--v4-signing-enabled false", self.SIGN_ACTION)
        self.assertIn("--ks-pass env:ANDROID_KEYSTORE_PASSWORD", self.SIGN_ACTION)
        self.assertIn("-storepass:env ANDROID_KEYSTORE_PASSWORD", self.SIGN_ACTION)

    def test_every_release_publishes_the_signed_apks(self):
        parts = jobs(CI)
        for channel in ("stable", "canary", "beta"):
            needs = re.search(r"needs: \[(.*)\]", parts[f"release-{channel}"]).group(1).split(", ")
            self.assertIn("android-signing", needs, channel)
        self.assertIn("release-tag", re.search(r"needs: \[(.*)\]", parts["android-signing"]).group(1).split(", "))
        for name in ("bobine-android-apk", "bobine-android-tv-apk"):
            self.assertIn(f"name: {name}\n", parts["android-signing"])
            self.assertNotIn(f"name: {name}\n", parts["android-build"])

    def test_the_unsigned_play_bundles_are_dropped_by_the_run(self):
        drop = jobs(PLAY)["drop-unsigned"]
        self.assertIn("needs: [aab, sign]", drop)
        self.assertIn("      actions: write\n", drop)
        self.assertIn("NAME: bobine-play-unsigned-", drop)


def pins(path: Path) -> dict[str, str]:
    found = re.findall(r"(?m)^([A-Za-z0-9._-]+)(?:\[[^\]]*\])?==([^\s;\\]+)", path.read_text(encoding="utf-8"))
    return {re.sub(r"[-_.]+", "-", name).lower(): version for name, version in found}


class PipHashTests(unittest.TestCase):
    LOCAL_WHEEL = 'python -m pip install --no-deps --no-index "$RUNNER_TEMP"/pure-wheels/*.whl'

    def test_every_pip_install_of_the_ci_checks_hashes(self):
        installs = 0
        for path in sorted((ROOT / ".github").rglob("*.yml")):
            for line in path.read_text(encoding="utf-8").splitlines():
                if "pip install" not in line or line.strip() == self.LOCAL_WHEEL:
                    continue
                installs += 1
                self.assertIn("--require-hashes", line, f"{path.name}: {line.strip()}")
                self.assertRegex(line, r" -r \S+\.txt", f"{path.name}: {line.strip()}")
        self.assertGreaterEqual(installs, 15)

    def test_the_only_unhashed_install_is_the_pure_wheel_built_from_a_verified_source(self):
        macos = jobs(CI)["macos-build"]
        self.assertIn(self.LOCAL_WHEEL, macos)
        self.assertLess(macos.index("pure_wheel.py"), macos.index(self.LOCAL_WHEEL))
        self.assertLess(macos.index(self.LOCAL_WHEEL), macos.index("--require-hashes -r backend/requirements.txt"))
        self.assertNotIn("PIP_FIND_LINKS", CI)

    def test_every_locked_file_pins_each_package_with_a_hash(self):
        for name in ("backend/constraints-desktop.txt", "backend/requirements-build.txt", "backend/requirements-test.txt",
                     "backend/requirements-pip.txt", "android/app/requirements-ci-linux.txt", ".github/pip/pip-audit.txt",
                     ".github/pip/workflow-checks.txt"):
            text = (ROOT / name).read_text(encoding="utf-8")
            entries = re.split(r"(?m)^(?=[A-Za-z0-9])", text)
            for entry in filter(str.strip, entries):
                if entry.startswith("#"):
                    continue
                self.assertRegex(entry, r"^[A-Za-z0-9._\[\]-]+==\S+", f"{name}: {entry.splitlines()[0]}")
                self.assertRegex(entry, r"--hash=sha256:[0-9a-f]{64}", f"{name}: {entry.splitlines()[0]}")

    def test_pip_is_pinned_once_for_the_builds(self):
        self.assertEqual(pins(ROOT / "backend/requirements-pip.txt"), {"pip": pins(ROOT / ".github/pip/pip-audit.txt")["pip"]})
        for name in ("backend/requirements-build.txt", "backend/requirements-test.txt", "backend/constraints-desktop.txt"):
            self.assertNotIn("pip", pins(ROOT / name), name)

    def test_the_android_profile_on_linux_keeps_the_android_pins(self):
        android = pins(ROOT / "android/app/requirements.txt")
        linux = pins(ROOT / "android/app/requirements-ci-linux.txt")
        shared = set(android) & set(linux)
        self.assertGreaterEqual(shared, {"pydantic", "pydantic-core", "fastapi", "zeroconf", "sqlalchemy", "psutil"})
        for name in shared:
            self.assertEqual(linux[name], android[name], name)
        top = re.findall(r"(?m)^([A-Za-z][A-Za-z0-9._-]*)(?:\[[^\]]*\])?(?:==\S+)?\s*(?:;\s*(.*))?$",
                         (ROOT / "backend/requirements.txt").read_text(encoding="utf-8"))
        for name, marker in top:
            if marker and "linux" not in marker:
                continue
            self.assertIn(re.sub(r"[-_.]+", "-", name).lower(), linux, name)
        for name in pins(ROOT / "backend/requirements-test.txt"):
            self.assertIn(name, linux, name)


class InnoSetupTests(unittest.TestCase):
    SCRIPT = (ROOT / "scripts/ci/install-innosetup.ps1").read_text(encoding="utf-8")

    def test_both_architectures_build_with_the_pinned_inno_setup(self):
        for name in ("windows-build", "windows-build-arm64"):
            body = jobs(CI)[name]
            self.assertIn('scripts/ci/install-innosetup.ps1 -Destination "$env:RUNNER_TEMP\\innosetup"', body, name)
            self.assertIn("ISCC: ${{ steps.innosetup.outputs.iscc }}", body, name)
            self.assertIn("& $env:ISCC ", body, name)
            self.assertNotIn("ISCC.exe", body, name)
        self.assertNotIn("choco install", CI)

    def test_the_installer_is_pinned_by_version_size_and_sha256(self):
        version = re.search(r"\$Version = '(\d+\.\d+\.\d+)'", self.SCRIPT).group(1)
        url = re.search(r"\$Url = '([^']+)'", self.SCRIPT).group(1)
        self.assertEqual(url, f"https://github.com/jrsoftware/issrc/releases/download/is-{version.replace('.', '_')}/innosetup-{version}.exe")
        self.assertRegex(self.SCRIPT, r"\$Sha256 = '[0-9A-F]{64}'")
        self.assertRegex(self.SCRIPT, r"\$Size = [1-9]\d+")
        verified = self.SCRIPT.index("Get-FileHash -Algorithm SHA256")
        self.assertLess(verified, self.SCRIPT.index("Start-Process -FilePath $installer"))
        self.assertIn('"Setup version: Inno Setup version $Version"', self.SCRIPT)
        self.assertNotIn("VersionInfo", self.SCRIPT)


class MacosArchitecturesTests(unittest.TestCase):
    def test_every_macos_architecture_publishes_the_dmg_the_release_expects(self):
        job = jobs(CI)["macos-build"]
        entries = re.findall(
            r"- arch: (\S+)\n +runner: (\S+)\n +dmg_prefix: (\S+)\n +artifact: (\S+)\n", job)
        self.assertEqual([entry[0] for entry in entries], ["arm64", "x86_64"])
        self.assertEqual(len({entry[1] for entry in entries}), 2, "one architecture, one native runner")
        assemble = (ROOT / ".github/actions/assemble-release-assets/action.yml").read_text(encoding="utf-8")
        expected = (ROOT / "scripts/ci/verify-release-assets.sh").read_text(encoding="utf-8")
        for arch, _runner, prefix, artifact in entries:
            self.assertIn(f"        name: {artifact}\n", assemble, arch)
            self.assertIn(f'    "{prefix}-${{S}}.dmg"\n', expected, arch)
        self.assertEqual(expected.count('.dmg"'), len(entries))
        self.assertIn('test "$(uname -m)" = "${{ matrix.arch }}"', job)
        self.assertIn('smoke-macos-dmg.sh "dist-dmg/$DMG_NAME" "$RUNNER_TEMP/bobine-dmg" "${{ matrix.arch }}"', job)


if __name__ == "__main__":
    unittest.main()
