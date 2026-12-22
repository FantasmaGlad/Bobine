from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[2]
CI = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
REFRESH = (ROOT / ".github/workflows/refresh-package-repositories.yml").read_text(encoding="utf-8")
ROLLING_ACTION = (ROOT / ".github/actions/publish-rolling-release/action.yml").read_text(encoding="utf-8")
ASSEMBLE_ACTION = (ROOT / ".github/actions/assemble-release-assets/action.yml").read_text(encoding="utf-8")


def job(name):
    match = re.search(rf"^  {re.escape(name)}:\n(.*?)(?=^  [a-z][a-z0-9-]*:\n|\Z)", CI, re.S | re.M)
    assert match, name
    return match.group(1)


class RollingReleaseTests(unittest.TestCase):
    def test_no_job_deletes_a_release(self):
        self.assertNotIn("gh release delete", CI)
        self.assertNotIn("gh release create", CI)

    def test_each_rolling_job_publishes_through_the_shared_action(self):
        for channel in ("canary", "beta"):
            text = job(f"release-{channel}")
            self.assertIn("uses: ./.github/actions/publish-rolling-release", text)
            self.assertIn(f"channel: {channel}", text)
            self.assertIn("uses: ./.github/actions/assemble-release-assets", text)
            self.assertIn(f"suffix: {channel}", text)
            self.assertLess(text.index("assemble-release-assets"), text.index("publish-rolling-release"))
            self.assertIn("published: ${{ steps.rolling.outputs.published }}", text)
            self.assertIn("fetch-depth: 0", text)

    def test_the_shared_action_publishes_in_place_behind_the_guard(self):
        text = ROLLING_ACTION
        guard, move, notes, publish = (text.index(marker) for marker in (
            "id: guard", "Force-move the mobile tag", "id: notes", "- name: Publish release"))
        self.assertLess(guard, move)
        self.assertLess(move, notes)
        self.assertLess(notes, publish)
        for step in ("Force-move the mobile tag", "id: notes", "- name: Publish release"):
            block = text[text.index(step):]
            self.assertIn("steps.guard.outputs.publish == 'true'", block[:block.index("run:")], step)
        self.assertIn("value: ${{ steps.guard.outputs.publish }}", text)
        self.assertIn('bash scripts/ci/publish-rolling-release.sh "$CHANNEL" release-assets', text)
        self.assertNotIn("gh release delete", text)
        self.assertNotIn("continue-on-error", text)

    def test_the_assembly_is_shared_and_strict(self):
        self.assertNotIn("continue-on-error", ASSEMBLE_ACTION)
        self.assertIn('scripts/ci/verify-release-assets.sh release-assets "$SUFFIX"', ASSEMBLE_ACTION)
        self.assertLess(ASSEMBLE_ACTION.index("Sign the checksum list"), ASSEMBLE_ACTION.index("Check that every asset is present"))
        self.assertIn("if: always()", ASSEMBLE_ACTION[ASSEMBLE_ACTION.index("Remove the private key"):])
        stable = job("release-stable")
        self.assertIn("suffix: ${{ needs.version.outputs.filename_version }}", stable)
        self.assertIn("winget-tag: ${{ needs.version.outputs.tag_name }}", stable)
        for channel in ("canary", "beta"):
            self.assertNotIn("winget-tag", job(f"release-{channel}"))

    def test_the_three_publications_no_longer_duplicate_the_assembly(self):
        self.assertEqual(CI.count("Download Windows installer"), 0)
        self.assertEqual(CI.count("uses: ./.github/actions/assemble-release-assets") + CI.count("uses: ./.workflow-tools/.github/actions/assemble-release-assets"), 3)
        self.assertNotIn("continue-on-error", CI)

    def test_each_channel_publishes_one_run_at_a_time(self):
        groups = []
        for channel in ("canary", "beta"):
            text = job(f"release-{channel}")
            group = re.search(r"concurrency:\n\s+group: (\S+)\n\s+cancel-in-progress: false", text)
            self.assertTrue(group, channel)
            groups.append(group.group(1))
        self.assertEqual(len(set(groups)), 2)

    def test_only_the_canary_must_be_the_tip_of_main_and_only_from_main(self):
        self.assertIn("require-tip: 'true'", job("release-canary"))
        self.assertIn("require-tip: 'false'", job("release-beta"))
        self.assertIn("--require-tip origin/main", ROLLING_ACTION)
        self.assertIn('[ "$GITHUB_REF" = refs/heads/main ]', ROLLING_ACTION)
        self.assertLess(ROLLING_ACTION.index('if [ "$REQUIRE_TIP" = true ]'), ROLLING_ACTION.index("--require-tip origin/main"))

    def test_the_stable_job_takes_its_actions_from_the_workflow_revision(self):
        stable = job("release-stable")
        self.assertIn("path: .workflow-tools", stable)
        self.assertIn("uses: ./.workflow-tools/.github/actions/assemble-release-assets", stable)

    def test_the_stable_title_is_the_version_and_its_build_day(self):
        stable = job("release-stable")
        self.assertIn('echo "day=$(date -u +%F)"', stable)
        self.assertIn("name: Bobine ${{ needs.version.outputs.filename_version }} (${{ steps.release-notes.outputs.day }})", stable)

    def test_rolling_notes_templates_exist_for_each_channel(self):
        for channel in ("canary", "beta"):
            template = (ROOT / f"scripts/ci/rolling-notes/{channel}.md").read_text(encoding="utf-8")
            self.assertIn("__COMMIT__", template)
            self.assertIn("__VERSION__", template)


class PackageRepositoryPublicationTests(unittest.TestCase):
    def test_repositories_are_published_only_for_a_release_the_guard_accepted(self):
        condition = re.search(r"  publish-linux-packages:.*?\n    if: \|\n(.*?)\n    runs-on", CI, re.S).group(1)
        self.assertIn("needs.release-canary.outputs.published == 'true'", condition)
        self.assertIn("needs.release-beta.outputs.published == 'true'", condition)

    def test_the_final_push_retries_with_a_rebase(self):
        text = job("publish-linux-packages")
        self.assertIn("bash scripts/ci/commit-package-repository.sh package-repo", text)
        self.assertNotIn("git push origin gh-pages", text)

    def test_the_repository_tests_have_the_tool_they_need(self):
        self.assertIn("apt-get $APT_OPTIONS install -y -qq --no-install-recommends reprepro", job("version"))


class GiteaReleaseTests(unittest.TestCase):
    def test_only_a_published_stable_release_is_copied_to_gitea(self):
        text = job("release-gitea")
        self.assertIn("needs: [version, stable-approval, release-stable]", text)
        self.assertIn("if: needs.version.outputs.channel == 'stable'", text)
        self.assertIn("uses: ./.github/actions/copy-release-to-gitea", text)
        self.assertRegex(text, r"(?m)^    environment:\n      name: gitea-release\n      deployment: false$")
        self.assertIn("name: stable-release-assets", job("release-stable"))
        self.assertIn("directory: ${{ runner.temp }}/stable-release-assets", text)
        for channel in ("canary", "beta"):
            self.assertNotIn("copy-release-to-gitea", job(f"release-{channel}"))


class ScheduledRefreshTests(unittest.TestCase):
    def test_it_runs_every_week_and_can_be_started_by_hand(self):
        self.assertRegex(REFRESH, r"schedule:\n\s+- cron: '\d+ \d+ \* \* \d'")
        self.assertIn("workflow_dispatch:", REFRESH)

    def test_a_manual_run_is_a_dry_run_unless_unchecked(self):
        self.assertRegex(REFRESH, r"dry_run:(?:.|\n)*?default: true")
        self.assertIn("DRY_RUN: ${{ github.event_name == 'workflow_dispatch' && inputs.dry_run }}", REFRESH)

    def test_it_never_writes_at_the_same_time_as_a_publication(self):
        self.assertRegex(REFRESH, r"concurrency:\n\s+group: publish-linux-packages\n\s+cancel-in-progress: false")
        self.assertIn("group: publish-linux-packages", job("publish-linux-packages"))

    def test_it_refreshes_then_verifies_then_publishes_with_the_shared_script(self):
        order = [REFRESH.index(marker) for marker in ("refresh-apt-release.sh package-repo", "verify-package-repository.py package-repo", "commit-package-repository.sh package-repo")]
        self.assertEqual(order, sorted(order))


class HealthProbeTests(unittest.TestCase):
    PROBE = (ROOT / ".github/workflows/probe-package-repositories.yml").read_text(encoding="utf-8")

    def test_it_runs_every_day_without_any_secret(self):
        self.assertRegex(self.PROBE, r"schedule:\n\s+- cron: '\d+ \d+ \* \* \*'")
        self.assertNotIn("secrets.", self.PROBE)
        self.assertIn("contents: read", self.PROBE)

    def test_it_compares_both_rolling_channels_with_their_release(self):
        for channel in ("canary", "beta"):
            self.assertIn(f'--release {channel}="$RUNNER_TEMP/{channel}.json"', self.PROBE)


class StableTagVerificationTests(unittest.TestCase):
    SIGNING_OR_PUBLISHING = ("linux-package-signing", "release-stable", "publish-linux-packages")

    def test_every_stable_signing_or_publishing_job_waits_for_the_tag_verification(self):
        for name in self.SIGNING_OR_PUBLISHING:
            needs = re.search(r"needs: \[(.*)\]", job(name)).group(1).split(", ")
            self.assertIn("release-tag", needs, name)
        self.assertIn("needs.release-tag.result == 'success'", job("publish-linux-packages"))

    def test_the_verification_holds_no_secret_and_reads_only(self):
        text = job("release-tag")
        self.assertNotIn("secrets.", text)
        self.assertIn("    permissions:\n      contents: read\n    steps:", text)
        self.assertNotIn("environment:", text)

    def test_the_verifier_and_the_key_come_from_the_workflow_revision_and_main(self):
        text = job("release-tag")
        self.assertIn("path: .workflow-tools", text)
        self.assertIn("fetch-depth: 0", text)
        self.assertIn('"+refs/tags/${RELEASE_TAG}:refs/tags/${RELEASE_TAG}" +refs/heads/main:refs/remotes/origin/main', text)
        self.assertIn("python3 scripts/ci/verify-release-tag.py", text)
        self.assertEqual(text.count("if: needs.version.outputs.channel == 'stable'"), 2)


class StableApprovalTests(unittest.TestCase):
    STABLE_KEY_USERS = ("android-signing", "linux-package-signing", "release-stable", "release-gitea", "publish-linux-packages")
    GATE = ("(needs.stable-approval.result == 'success' || "
            "(needs.version.outputs.channel != 'stable' && needs.stable-approval.result == 'skipped'))")

    def needs(self, name):
        return re.search(r"needs: \[(.*)\]", job(name)).group(1).split(", ")

    def test_the_approval_reads_no_code_and_no_secret_and_comes_first(self):
        text = job("stable-approval")
        self.assertEqual(self.needs("stable-approval"), ["version", "release-tag"])
        self.assertIn("    if: needs.version.outputs.channel == 'stable'\n", text)
        self.assertIn("    permissions: {}\n", text)
        self.assertRegex(text, r"(?m)^    environment:\n      name: stable-release\n      deployment: false$")
        self.assertNotIn("secrets.", text)
        self.assertNotIn("uses:", text)
        self.assertEqual(text.count("      - name:"), 1)

    def test_no_stable_key_is_used_before_the_approval(self):
        for name in self.STABLE_KEY_USERS:
            self.assertIn("stable-approval", self.needs(name), name)

    def test_a_skipped_approval_lets_canary_and_beta_sign(self):
        for name in ("android-signing", "linux-package-signing"):
            text = job(name)
            self.assertIn(self.GATE, text, name)
            self.assertIn("always() && !cancelled()", text, name)
            for need in self.needs(name):
                if need != "stable-approval":
                    self.assertIn(f"needs.{need}.result == 'success'", text, f"{name} ignores {need}")

    def test_a_skipped_approval_lets_canary_and_beta_publish_once_every_need_succeeded(self):
        for channel in ("canary", "beta"):
            condition = re.search(r"\n    if: (.*?)\n    runs-on", job(f"release-{channel}"), re.S).group(1)
            self.assertIn("always() && !cancelled()", condition, channel)
            self.assertIn(f"needs.version.outputs.channel == '{channel}'", condition, channel)
            self.assertNotIn("needs.*", condition, "needs.* also sees the skipped approval, an indirect need")
            for need in self.needs(f"release-{channel}"):
                self.assertIn(f"needs.{need}.result == 'success'", condition, f"release-{channel} ignores {need}")

    def test_a_refused_approval_stops_every_stable_publication(self):
        self.assertIn("(needs.release-stable.result == 'success' && needs.stable-approval.result == 'success')",
                      job("publish-linux-packages"))
        for name in ("release-stable", "release-gitea"):
            self.assertNotIn("always()", job(name), name)


if __name__ == "__main__":
    unittest.main()
