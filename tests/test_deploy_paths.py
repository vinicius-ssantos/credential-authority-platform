import contextlib
import io
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from deploy.cap import Instance, create_private, main, require_open
from lab.cap import pilot

ROOT = Path(__file__).resolve().parents[1]


class Paths(unittest.TestCase):
    def test_share_and_backup_inside_the_repository_are_refused_before_docker(self):
        for command in (["init", "--share-file", "share"], ["backup", str(ROOT / "deploy" / "b.tar")]):
            done = subprocess.run([sys.executable, "-B", str(ROOT / "deploy" / "cap.py"), *command], cwd=ROOT,
                                  capture_output=True, text=True, env={"PATH": ""})
            self.assertNotEqual(done.returncode, 0)
            self.assertIn("outside the repository", done.stderr)
            self.assertFalse((ROOT / "share").exists())

    def refused(self, *arguments):
        done = subprocess.run([sys.executable, "-B", str(ROOT / "deploy" / "cap.py"), *arguments], cwd=ROOT,
                              capture_output=True, text=True, env={"PATH": ""})
        self.assertNotEqual(done.returncode, 0)
        return done.stderr

    def test_the_pilot_limits_are_checked_before_anything_runs(self):
        app = ["init", "--share-file", "../x", "--github-app", "--app-id", "1", "--installation-id", "2",
               "--key-file", "../k"]
        self.assertIn("named pilot", self.refused(*app, "--repository", "1=a/b"))
        four = [a for i in range(1, 5) for a in ("--repository", f"{i}=a/r{i}")]
        self.assertIn("one to three", self.refused("--name", "pilot", *app, *four))

    def test_scope_outside_the_pilot_is_named(self):
        good = {"permissions": {"contents": "read", "metadata": "read"}, "repository_selection": "selected"}
        repositories = {1: "a/b"}
        self.assertIsNone(pilot.scope_problem(good, repositories, repositories))
        issues = dict(good, permissions=dict(good["permissions"], issues="read"))
        self.assertIsNone(pilot.scope_problem(issues, repositories, repositories))
        for installation, installed, configured in (
                (dict(good, permissions={"contents": "write"}), repositories, repositories),
                (dict(good, permissions={"secrets": "read"}), repositories, repositories),
                (dict(good, permissions={"issues": "write"}), repositories, repositories),
                (dict(good, repository_selection="all"), repositories, repositories),
                ({}, repositories, repositories),
                (good, {1: "a/b", 2: "a/c"}, repositories),
                (good, {1: "a/other"}, repositories),
                (good, {i: f"a/{i}" for i in range(4)}, {i: f"a/{i}" for i in range(4)})):
            self.assertIsNotNone(pilot.scope_problem(installation, installed, configured))

    def test_a_failed_init_leaves_no_instance_and_no_share_file(self):
        with tempfile.TemporaryDirectory() as directory:
            share = Path(directory) / "share"
            instance = Instance("main")
            with mock.patch.object(instance, "exists", return_value=False), \
                    mock.patch.object(instance, "build", side_effect=RuntimeError("no address pool")), \
                    mock.patch.object(instance, "destroy") as destroy:
                with self.assertRaises(RuntimeError):
                    instance.init(share)
            destroy.assert_called_once_with()
            self.assertFalse(share.exists())

    def test_a_command_on_a_missing_instance_says_so_before_using_its_image(self):
        for command in (["grant", "--repository-id", "1"], ["read", "--task", "t", "--repository-id", "1"],
                        ["start", "--share-file", "../s"], ["revoke", "t"], ["stop"], ["backup", "../b"]):
            with mock.patch.object(Instance, "parts", return_value=[]), \
                    mock.patch.object(Instance, "one_shot") as one_shot, \
                    mock.patch.object(Instance, "run") as run:
                with self.assertRaises(SystemExit) as raised:
                    main(command)
            self.assertIn("no instance named main", str(raised.exception))
            one_shot.assert_not_called()
            run.assert_not_called()

    def test_the_read_hint_asks_only_for_what_was_granted(self):
        for extra, hinted in (([], True), (["--metadata-only"], False)):
            with mock.patch.object(Instance, "require"), mock.patch.object(Instance, "grant", return_value="task-x"), \
                    contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
                main(["grant", "--repository-id", "1", *extra])
            self.assertEqual(out.getvalue(), "task-x\n")
            self.assertEqual("--path" in err.getvalue(), hinted)

    def test_a_real_provider_only_under_the_pilot_name(self):
        config = {"pilot": True, "api_url": pilot.GITHUB}
        Instance("pilot", config)
        with self.assertRaises(SystemExit):
            Instance("second", config)  # As restore would build it from a pilot backup.

    def test_the_pilot_ends_on_its_date(self):
        with mock.patch("time.time", return_value=pilot.END - 1):
            require_open({"pilot": True})
        with mock.patch("time.time", return_value=pilot.END):
            require_open({})
            with self.assertRaises(SystemExit):
                require_open({"pilot": True})

    def test_a_private_file_is_owner_only_and_never_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "share"
            previous = os.umask(0)
            try:
                with create_private(path) as stream:
                    self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
                    stream.write(b"x")
            finally:
                os.umask(previous)
            with self.assertRaises(SystemExit):
                create_private(path)
            self.assertEqual(path.read_bytes(), b"x")


if __name__ == "__main__":
    unittest.main()
