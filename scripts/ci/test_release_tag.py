import importlib.util
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

SPEC = importlib.util.spec_from_file_location("verify_release_tag", Path(__file__).with_name("verify-release-tag.py"))
tags = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(tags)

TRUSTED = "23CAD324C507FB0F97E6AECA6E4C020EF8BDFEB2"
OTHER = "B77D96D72F84F36ACAA3F8729CBF497D829EE15A"
SIGNED = "object 95c781e6\ntype commit\ntag V7.2.0\ntagger fixture\n\nBobine 7.2.0\n-----BEGIN PGP SIGNATURE-----\n"
UNSIGNED = "object 95c781e6\ntype commit\ntag V7.2.0\ntagger fixture\n\nBobine 7.2.0\n"


def status(primary, keyword="GOODSIG"):
    return (f"[GNUPG:] NEWSIG\n[GNUPG:] {keyword} 6E4C020EF8BDFEB2 Fixture\n"
            f"[GNUPG:] VALIDSIG {primary} 2026-12-17 1797500000 0 4 0 22 10 00 {primary}\n")


class DecisionTests(unittest.TestCase):
    def refusals(self, tag="V7.2.0", object_type="tag", tag_object=SIGNED, signed_by=TRUSTED, on_main=True, version="7.2.0"):
        return tags.refusals(tag, object_type, tag_object, signed_by, TRUSTED, on_main, version)

    def test_signed_annotated_tag_of_main_equal_to_version_is_accepted(self):
        self.assertEqual(self.refusals(), [])

    def test_lightweight_tag_is_refused(self):
        reasons = self.refusals(object_type="commit", tag_object="", signed_by=None)
        self.assertEqual(len(reasons), 1)
        self.assertIn("lightweight", reasons[0])

    def test_annotated_unsigned_tag_is_refused(self):
        reasons = self.refusals(tag_object=UNSIGNED, signed_by=None)
        self.assertEqual(len(reasons), 1)
        self.assertIn("not signed", reasons[0])

    def test_tag_signed_by_another_key_is_refused(self):
        for signed_by in (OTHER, None):
            with self.subTest(signed_by=signed_by):
                self.assertEqual(len(self.refusals(signed_by=signed_by)), 1)

    def test_commit_outside_main_is_refused(self):
        reasons = self.refusals(on_main=False)
        self.assertEqual(len(reasons), 1)
        self.assertIn("not on main", reasons[0])

    def test_tag_different_from_version_is_refused(self):
        for tag, version in (("V7.2.0", "7.1.0"), ("V7.2.0", "7.2.0\n"), ("V7.2.0-rc.1", "7.2.0")):
            with self.subTest(tag=tag, version=version):
                self.assertTrue(self.refusals(tag=tag, tag_object=SIGNED.replace("V7.2.0", tag), version=version))

    def test_signed_tag_object_reused_under_another_name_is_refused(self):
        self.assertTrue(self.refusals(tag_object=SIGNED.replace("tag V7.2.0", "tag V7.1.0")))


class StatusTests(unittest.TestCase):
    def test_good_signature_names_the_primary_key(self):
        self.assertEqual(tags.signer(status(TRUSTED.lower())), TRUSTED)

    def test_bad_expired_or_unknown_signatures_name_no_signer(self):
        for text in (status(TRUSTED, "BADSIG"), status(TRUSTED, "EXPKEYSIG"), status(TRUSTED, "REVKEYSIG"),
                     "[GNUPG:] ERRSIG 9CBF497D829EE15A 1 10 00 1797500000 9\n[GNUPG:] NO_PUBKEY 9CBF497D829EE15A\n", ""):
            with self.subTest(text=text):
                self.assertIsNone(tags.signer(text))

    def test_key_file_must_hold_one_primary_key(self):
        colons = f"pub:-:255:22:6E4C020EF8BDFEB2:1:::-:::scESC:\nfpr:::::::::{TRUSTED}:\nsub:-:255:18:8B13:1:::::e:\nfpr:::::::::A7BB2B188299A4BEC87B57308B13246889AE3368:\n"
        self.assertEqual(tags.primary_fingerprints(colons), [TRUSTED])


@unittest.skipUnless(all(os.access(tool, os.X_OK) for tool in (tags.GIT, tags.GPG, tags.GPGCONF)), "git and GnuPG required")
class RepositoryTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory(prefix="bobine-release-tag-")
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.repository = self.root / "repository"
        self.signers = {}
        for name in ("trusted", "other"):
            home = self.root / name
            home.mkdir(mode=0o700)
            self.addCleanup(subprocess.run, [tags.GPGCONF, "--kill", "all"], env={**os.environ, "GNUPGHOME": str(home)}, check=True)
            self.gpg(home, "--quick-gen-key", f"{name} <{name}@example.invalid>", "ed25519", "sign", "never")
            self.signers[name] = home
        self.git("init", "-q", "-b", "main", str(self.repository), cwd=self.root)
        key = self.gpg(self.signers["trusted"], "--armor", "--export").stdout
        (self.repository / tags.KEY_FILE).parent.mkdir(parents=True)
        (self.repository / tags.KEY_FILE).write_text(key, encoding="utf-8")
        (self.repository / "VERSION").write_text("7.2.0\n", encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-q", "-m", "release")
        self.git("update-ref", tags.MAIN, "HEAD")

    def gpg(self, home, *args):
        return subprocess.run([tags.GPG, "--batch", "--passphrase", "", "--pinentry-mode", "loopback", *args],
                              env={**os.environ, "GNUPGHOME": str(home)}, capture_output=True, text=True, check=True, timeout=120)

    def git(self, *args, cwd=None, home=None):
        environment = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
                       "GIT_AUTHOR_NAME": "fixture", "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
                       "GIT_COMMITTER_NAME": "fixture", "GIT_COMMITTER_EMAIL": "fixture@example.invalid"}
        if home is not None:
            environment["GNUPGHOME"] = str(home)
        return subprocess.run([tags.GIT, *args], cwd=cwd or self.repository, env=environment, capture_output=True,
                              text=True, check=True, timeout=120)

    def sign(self, signer):
        home = self.signers[signer]
        fingerprint = tags.primary_fingerprints(self.gpg(home, "--with-colons", "--list-secret-keys").stdout.replace("sec:", "pub:"))[0]
        self.git("-c", f"user.signingkey={fingerprint}", "tag", "-s", "-m", "Bobine 7.2.0", "V7.2.0", home=home)

    def test_tag_signed_by_the_key_of_main_is_accepted(self):
        self.sign("trusted")
        self.assertEqual(tags.verify("V7.2.0", self.repository), [])

    def test_tag_signed_by_another_key_is_refused(self):
        self.sign("other")
        reasons = tags.verify("V7.2.0", self.repository)
        self.assertEqual(len(reasons), 1)
        self.assertIn("does not verify", reasons[0])

    def test_lightweight_tag_is_refused(self):
        self.git("tag", "V7.2.0")
        self.assertIn("lightweight", tags.verify("V7.2.0", self.repository)[0])


if __name__ == "__main__":
    unittest.main()
