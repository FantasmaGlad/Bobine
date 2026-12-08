from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PLAY = (ROOT / ".github/workflows/play-aab.yml").read_text(encoding="utf-8")
CI = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
RESOLVE = (ROOT / "scripts/ci/resolve-release.py").read_text(encoding="utf-8")


class TagTriggerTests(unittest.TestCase):
    def test_ci_n_ecoute_que_les_tags_que_resolve_release_accepte(self):
        stable = re.search(r're\.fullmatch\(r"(V\\d\+\\\.\\d\+\\\.\\d\+)", stable_tag\)', RESOLVE)
        self.assertIsNotNone(stable, "motif des tags Stable introuvable dans resolve-release.py")
        match = re.search(r"^    tags: \[(.*)\]$", CI, flags=re.M)
        self.assertIsNotNone(match)
        self.assertEqual(match.group(1).replace('"', "'"), "'V*'")


class TagCheckoutTests(unittest.TestCase):
    def test_chaque_checkout_du_depot_construit_le_tag_demande(self):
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
    def test_droits_du_jeton_reduits_au_niveau_du_workflow(self):
        self.assertRegex(CI, r"(?m)^permissions:\n  contents: read\n")

    def test_chaque_job_a_un_delai_maximal(self):
        for name, body in jobs(CI).items():
            self.assertRegex(body, r"(?m)^    timeout-minutes: \d+$", f"job {name} sans timeout-minutes")


class PipefailTests(unittest.TestCase):
    def test_git_log_n_est_jamais_tronque_par_un_tube(self):
        for path in sorted((ROOT / ".github").rglob("*.yml")):
            text = path.read_text(encoding="utf-8")
            self.assertNotRegex(text, r"git log[^\n|]*\|\s*head\b", f"{path.name} : git log | head meurt en SIGPIPE sous pipefail, utiliser git log -n")


class PlayBundlesTests(unittest.TestCase):
    def test_les_bundles_play_ne_sont_jamais_publies_sur_la_release(self):
        for interdit in ("attach_to_release", "gh release", "contents: write"):
            self.assertNotIn(interdit, PLAY)
        self.assertRegex(PLAY, r"(?m)^permissions:\n  contents: read\n")
        self.assertRegex(PLAY, r"(?m)^    timeout-minutes: \d+$")

    def test_les_fichiers_publies_ne_dependent_d_aucun_cache(self):
        parts = jobs(CI)
        publies = {name: parts[name] for name in (
            "android-build", "windows-build", "windows-build-arm64", "linux-deb", "macos-build",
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

    def test_chaque_job_qui_appelle_cargo_installe_la_toolchain_avant(self):
        parts = jobs(CI)
        self.assertIn("rustup toolchain install", parts["linux-deb"])
        for name in self.JOBS_RUST:
            body = parts[name]
            install = body.find("rustup toolchain install")
            self.assertGreaterEqual(install, 0, f"job {name} sans rustup toolchain install")
            appel = re.search(r"(?m)^[^#\n]*(\bcargo (build|clippy|test|fmt)\b|build-media-android\.sh)", body)
            self.assertIsNotNone(appel, f"job {name} sans appel à cargo : liste obsolète")
            self.assertLess(install, appel.start(), f"job {name} : cargo avant l'installation de la toolchain")


class DocumentationSeuleTests(unittest.TestCase):

    PORTEES = {
        "workflow-checks": "workflows", "frontend": "frontend", "firefox-smoke": "code", "backend": "code", "backend-android-compat": "code",
        "install-script": "install", "devices-sidecar": "devices", "media-component": "media",
        "android-build": "android", "android-startup": "android", "windows-build": "packaging",
        "windows-build-arm64": "packaging", "linux-deb": "packaging", "macos-build": "packaging",
    }

    def test_chaque_job_de_construction_depend_de_la_portee(self):
        parts = jobs(CI)
        for name, portee in self.PORTEES.items():
            self.assertIn(f"    if: needs.version.outputs.{portee} == 'true'", parts[name], name)

    def test_une_pull_request_ne_construit_aucun_paquet_sans_raison(self):
        version = jobs(CI)["version"]
        self.assertIn('if [ "$GITHUB_EVENT_NAME" != pull_request ]; then\n            portee true; exit 0', version)
        for cle in ("frontend", "install", "packaging", "android", "media", "devices", "workflows"):
            self.assertIn(f'echo "{cle}=$(touche ', version)

    def test_chaque_artefact_a_une_retention_courte(self):
        for texte, duree in ((CI, "1"), (PLAY, "3")):
            envois = re.findall(
                r"uses: actions/upload-artifact@[^\n]*\n(?:[^\n]*\n){0,2}? +with:\n +retention-days: " + duree + r"\n",
                texte,
            )
            self.assertEqual(len(envois), texte.count("actions/upload-artifact@"))

    def test_une_execution_reussie_supprime_ses_artefacts(self):
        prune = jobs(CI)["prune-artifacts"]
        needs = re.search(r"needs: \[(.*)\]", prune).group(1).split(", ")
        terminal = {"ci-ok", "linux-package-signing", "release-stable", "release-gitlab", "release-beta", "release-canary", "publish-linux-packages"}
        self.assertEqual(set(needs), terminal)
        self.assertIn("!contains(needs.*.result, 'failure')", prune)
        self.assertIn("actions/runs/$GITHUB_RUN_ID/artifacts", prune)
        self.assertIn("gh api -X DELETE \"repos/$GITHUB_REPOSITORY/actions/artifacts/$id\"", prune)
        self.assertIn("      actions: write\n", prune)

    def test_une_pull_request_fermee_supprime_ses_caches(self):
        caches = (ROOT / ".github/workflows/pr-caches.yml").read_text(encoding="utf-8")
        self.assertIn("    types: [closed]\n", caches)
        self.assertIn("refs/pull/${{ github.event.pull_request.number }}/merge", caches)
        self.assertIn("gh api -X DELETE \"repos/$GITHUB_REPOSITORY/actions/caches/$id\"", caches)

    def test_codeql_n_analyse_que_les_langages_touches(self):
        parts = jobs(CI)
        self.assertIn("    if: needs.version.outputs.codeql != '[]'\n", parts["codeql"])
        self.assertIn("        language: ${{ fromJSON(needs.version.outputs.codeql) }}\n", parts["codeql"])
        self.assertIn("          CODEQL: ${{ needs.version.outputs.codeql != '[]' }}\n", parts["ci-ok"])
        self.assertIn('controle codeql "${{ needs.codeql.result }}" "$CODEQL"', parts["ci-ok"])
        for langue in ("actions", "python", "javascript-typescript", "rust", "java-kotlin"):
            self.assertIn(f"langues+=('\"{langue}\"')", parts["version"])
            self.assertIn(f'"{langue}"', parts["version"].split("portee() {", 1)[1].split("\n          }\n", 1)[0])

    def test_tag_et_declenchement_manuel_construisent_tout(self):
        version = jobs(CI)["version"]
        self.assertIn('[ "$GITHUB_EVENT_NAME" = workflow_dispatch ] || [[ "$GITHUB_REF" == refs/tags/* ]]', version)

    def test_ci_ok_n_accepte_un_job_ignore_que_hors_de_sa_portee(self):
        ci_ok = jobs(CI)["ci-ok"]
        self.assertIn('{ [ "$3" = false ] && [ "$2" = skipped ]; }', ci_ok)
        for name, portee in self.PORTEES.items():
            self.assertIn(f'controle {name} "${{{{ needs.{name}.result }}}}" "${portee.upper()}"', ci_ok)


class MacosArchitecturesTests(unittest.TestCase):
    def test_chaque_architecture_macos_publie_le_dmg_que_la_release_attend(self):
        job = jobs(CI)["macos-build"]
        entries = re.findall(
            r"- arch: (\S+)\n +runner: (\S+)\n +dmg_prefix: (\S+)\n +artifact: (\S+)\n", job)
        self.assertEqual([entry[0] for entry in entries], ["arm64", "x86_64"])
        self.assertEqual(len({entry[1] for entry in entries}), 2, "une architecture, un runner natif")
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
