"""Real git pushes through the real hook, with real openssl signatures. Container checks are in lab/merge_gate.py."""
import io
import json
import os
import subprocess
import sys
import tarfile
import tempfile
import time
import unittest
from pathlib import Path

from tools import gate

ROOT = Path(__file__).resolve().parents[1]


def passes(repository, head, config):
    pass


def sh(*command, **kwargs):
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid", GIT_COMMITTER_NAME="t",
               GIT_COMMITTER_EMAIL="t@example.invalid", GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
    return subprocess.run(command, capture_output=True, text=True, env=env, **kwargs)


class Gate(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.bare, self.work, self.evidence = self.root / "bare.git", self.root / "work", self.root / "evidence"
        self.evidence.mkdir()
        self.key, self.public = self.make_key("qualifier")
        self.run_ok("git", "init", "-q", "--bare", "-b", "main", str(self.bare))
        self.run_ok("git", "clone", "-q", str(self.bare), str(self.work))
        self.base = self.commit("first")
        self.run_ok("git", "-C", str(self.work), "push", "-q", "origin", "HEAD:main")
        self.config = {"repository": "repo-1", "ref": "refs/heads/main", "public_key": str(self.public),
                       "evidence_dir": str(self.evidence), "image": "none", "check": ["true"]}
        path = self.root / "gate.json"
        path.write_text(json.dumps(self.config))
        # So that the hook, not git's own default, is what refuses a deletion.
        self.run_ok("git", "-C", str(self.bare), "config", "receive.denyDeleteCurrent", "ignore")
        hook = self.bare / "hooks" / "update"
        hook.write_text(f'#!/bin/sh\nexec "{sys.executable}" -B "{ROOT}/tools/gate.py" hook "{path}" "$@"\n')
        hook.chmod(0o755)

    def run_ok(self, *command):
        done = sh(*command)
        self.assertEqual(done.returncode, 0, done.stderr)
        return done.stdout.strip()

    def make_key(self, name):
        key, public = self.root / f"{name}.key", self.root / f"{name}.pub"
        self.run_ok("openssl", "genpkey", "-algorithm", "ed25519", "-out", str(key))
        self.run_ok("openssl", "pkey", "-in", str(key), "-pubout", "-out", str(public))
        return key, public

    def commit(self, text):
        (self.work / "file").write_text(text)
        self.run_ok("git", "-C", str(self.work), "add", "file")
        self.run_ok("git", "-C", str(self.work), "commit", "-qm", text)
        return self.run_ok("git", "-C", str(self.work), "rev-parse", "HEAD")

    def candidate(self, text):
        head = self.commit(text)
        self.run_ok("git", "-C", str(self.work), "push", "-qf", "origin", "HEAD:candidate")
        return head

    def push(self, *refspec):
        return sh("git", "-C", str(self.work), "push", "origin", *(refspec or ("HEAD:main",)))

    def main_is(self):
        return self.run_ok("git", "-C", str(self.bare), "rev-parse", "main")

    def refused(self, reason, *refspec):
        before = self.main_is()
        done = self.push(*refspec)
        self.assertNotEqual(done.returncode, 0)
        self.assertIn(f"gate refused: {reason}", done.stderr)
        self.assertEqual(self.main_is(), before)

    def write(self, head, **changes):
        value = dict(gate.statement(self.config, self.base, head, time.time()), **changes)
        (self.evidence / f"{head}.json").write_text(json.dumps(gate.sign(value, self.key)))

    def test_qualified_commit_merges_and_unqualified_does_not(self):
        head = self.candidate("second")
        self.refused("unqualified")
        gate.qualify(self.config, self.bare, head, self.key, check=passes)
        self.assertEqual(self.push().returncode, 0)
        self.assertEqual(self.main_is(), head)

    def test_mutated_sha_is_refused(self):
        head = self.candidate("second")
        gate.qualify(self.config, self.bare, head, self.key, check=passes)
        self.run_ok("git", "-C", str(self.work), "commit", "--amend", "-qm", "changed after qualification")
        self.refused("unqualified", "+HEAD:main")
        amended = self.run_ok("git", "-C", str(self.work), "rev-parse", "HEAD")
        (self.evidence / f"{amended}.json").write_bytes((self.evidence / f"{head}.json").read_bytes())
        self.refused("evidence_for_another_head", "+HEAD:main")

    def test_evidence_bound_to_every_field(self):
        head = self.candidate("second")
        for name, value in (("repository", "repo-2"), ("ref", "refs/heads/other"), ("base", "1" * 40),
                            ("image", "weaker"), ("check", ["false"]), ("kind", "human")):
            self.write(head, **{name: value})
            self.refused(f"evidence_for_another_{name}")

    def test_stale_future_and_over_long_evidence(self):
        head = self.candidate("second")
        now = int(time.time())
        for issued, expires in ((now - 7200, now - 3600), (now + 600, now + 900), (now, now + 86400)):
            self.write(head, issued_at=issued, expires_at=expires)
            self.refused("stale_evidence")

    def test_another_key_or_edited_payload(self):
        head = self.candidate("second")
        other, _ = self.make_key("author")
        value = gate.statement(self.config, self.base, head, time.time())
        (self.evidence / f"{head}.json").write_text(json.dumps(gate.sign(value, other)))
        self.refused("bad_signature")
        envelope = gate.sign(value, self.key)
        envelope["payload"] = envelope["payload"].replace("repo-1", "repo-2")
        (self.evidence / f"{head}.json").write_text(json.dumps(envelope))
        self.refused("bad_signature")

    def test_old_evidence_does_not_survive_a_moved_base(self):
        first = self.candidate("second")
        gate.qualify(self.config, self.bare, first, self.key, check=passes)
        self.run_ok("git", "-C", str(self.work), "reset", "-q", "--hard", self.base)
        other = self.candidate("sibling")
        gate.qualify(self.config, self.bare, other, self.key, check=passes)
        self.assertEqual(self.push().returncode, 0)
        self.refused("evidence_for_another_base", f"+{first}:main")

    def test_qualified_evidence_cannot_rewrite_history_delete_or_recreate(self):
        self.refused("branch_creation_or_deletion", ":main")
        self.run_ok("git", "-C", str(self.work), "checkout", "-q", "--orphan", "unrelated")
        head = self.candidate("unrelated")
        self.write(head)
        self.refused("not_fast_forward", f"+{head}:main")
        with self.assertRaisesRegex(gate.Refused, "not_fast_forward"):
            gate.qualify(self.config, self.bare, head, self.key, check=passes)

    def test_checked_tree_is_the_commit_whatever_its_attributes_say(self):
        (self.work / ".gitattributes").write_text("failing_test export-ignore\nfile export-subst\n")
        (self.work / "failing_test").write_text("must be seen")
        self.run_ok("git", "-C", str(self.work), "add", ".")
        head = self.candidate("$Format:%H$")
        with tarfile.open(fileobj=io.BytesIO(gate.snapshot(self.bare, head))) as archive:
            self.assertIn("failing_test", archive.getnames())
            self.assertEqual(archive.extractfile("file").read(), b"$Format:%H$")

    def test_a_replacement_ref_cannot_show_the_check_another_tree(self):
        bad = self.candidate("failing content")
        self.run_ok("git", "-C", str(self.work), "reset", "-q", "--hard", self.base)
        good = self.commit("passing content")
        self.run_ok("git", "-C", str(self.work), "push", "-q", "origin", f"{good}:refs/replace/{bad}")
        with tarfile.open(fileobj=io.BytesIO(gate.snapshot(self.bare, bad))) as archive:
            self.assertEqual(archive.extractfile("file").read(), b"failing content")

    def test_failed_check_signs_nothing(self):
        head = self.candidate("second")

        def fails(*_):
            raise gate.Refused("check_failed")

        with self.assertRaisesRegex(gate.Refused, "check_failed"):
            gate.qualify(self.config, self.bare, head, self.key, check=fails)
        self.assertEqual(list(self.evidence.iterdir()), [])
        self.refused("unqualified")


if __name__ == "__main__":
    unittest.main()
