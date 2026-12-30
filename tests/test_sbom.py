import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import sbom


class SbomTest(unittest.TestCase):
    def test_apk_uses_the_origin_package(self):
        database = "P:libssl3\nV:3.5.9-r0\no:openssl\n\nP:zlib\nV:1.3.2-r1\n"
        self.assertEqual(sbom.apk_packages(database), [("openssl", "3.5.9-r0"), ("zlib", "1.3.2-r1")])

    def test_every_pinned_image_is_listed_by_digest(self):
        found = sbom.images()
        self.assertEqual(len(found), 3)
        self.assertTrue(all("@sha256:" in image and len(image.split(":")[-1]) == 64 for image in found))

    def test_our_images_are_inventoried_with_their_fixes(self):
        for name in ("Dockerfile", "Dockerfile.postgres"):
            built = sbom.package_fixes(name)
            self.assertTrue(built.startswith("FROM "))
            self.assertIn("busybox>=", built)
            self.assertNotIn("COPY", built)

    def test_lockfiles_are_read(self):
        ecosystems = {(e, n) for e, n, _ in sbom.lock_packages()}
        self.assertIn(("PyPI", "PyJWT"), ecosystems)
        self.assertIn(("npm", "@fission-ai/openspec"), ecosystems)

    def test_fixed_versions_match_the_package_and_ecosystem(self):
        record = {"affected": [
            {"package": {"name": "zlib", "ecosystem": "Alpine:v3.24"}, "ranges": [{"events": [{"fixed": "2"}]}]},
            {"package": {"name": "zlib", "ecosystem": "Alpine:v3.25"}, "ranges": [{"events": [{"fixed": "3"}]}]}]}
        self.assertEqual(sbom.fixed_versions(record, "Alpine:v3.25", "zlib"), ["3"])

    def test_a_partial_answer_stops_the_run(self):
        components = [("s", "PyPI", "a", "1"), ("s", "PyPI", "b", "1")]
        for answer in ([{}], [{}, {"next_page_token": "x"}]):
            with mock.patch.object(sbom, "request", return_value={"results": answer}), self.assertRaises(SystemExit):
                sbom.scan(components)


if __name__ == "__main__":
    unittest.main()
