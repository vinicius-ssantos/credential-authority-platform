"""Synthetic contract experiments only; never an admission or authorization service."""
from dataclasses import dataclass, replace
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


@dataclass(frozen=True)
class FixtureContext:
    repository: int = 1
    ref: str = "refs/heads/fixture"
    base: str = "a" * 40
    head: str = "b" * 40
    candidate: str = "c" * 40
    policy_digest: str = "d" * 64
    workflow_digest: str = "e" * 64
    attempt: int = 2
    issuer: str = "fixture-independent-issuer"
    evidence_digest: str = "f" * 64
    operation: str = "fixture-op-1"
    generation: int = 8


@dataclass(frozen=True)
class FixtureReceipt:
    context: FixtureContext
    issued: int = 100
    expires: int = 120
    # These are abstract observations, not signature or identity validation.
    signature_verified: bool = True
    review_verified: bool = True
    checks_verified: bool = True


@dataclass(frozen=True)
class FixtureObservation:
    now: int = 110
    actor: str = "fixture-integrator"
    authority_available: bool = True
    anchor_available: bool = True
    policy_available: bool = True
    independent_roles: bool = True
    developer_can_modify_boundary: bool = False
    recovery_reconciled: bool = True
    independent_recovery: bool = True
    used_operations: tuple = ()
    anchor_generation: int = 7
    current_ref: str = "a" * 40
    outcome_known: bool = True
    mirror_matches: bool = True
    cap_available: bool = True
    gateway_available: bool = True


def compare_fixture(expected, receipt, observation):
    """Classify synthetic observations; even MATCH is not an authorization."""
    if (type(expected) is not FixtureContext or type(receipt) is not FixtureReceipt
            or type(receipt.context) is not FixtureContext
            or type(observation) is not FixtureObservation):
        return "INVALID_FIXTURE"
    # Exact field types prevent boolean/int coercion (e.g. True == 1).
    for name in expected.__dataclass_fields__:
        a, b = getattr(expected, name), getattr(receipt.context, name)
        if type(a) is not type(b) or a != b:
            return "CONTEXT_MISMATCH"
    if expected != FixtureContext():
        return "OUTSIDE_FIXED_FIXTURE"
    for value in (receipt.issued, receipt.expires, observation.now,
                  observation.anchor_generation):
        if type(value) is not int:
            return "INVALID_FIXTURE"
    if not all(v is True for v in (
            observation.authority_available, observation.anchor_available,
            observation.policy_available, observation.recovery_reconciled,
            observation.independent_recovery, observation.outcome_known)):
        return "UNVERIFIED_STATE"
    if (observation.actor != "fixture-integrator" or
            observation.independent_roles is not True or
            observation.developer_can_modify_boundary is not False):
        return "ROLE_BOUNDARY_MISMATCH"
    if not all(v is True for v in (receipt.signature_verified,
                                   receipt.review_verified, receipt.checks_verified)):
        return "UNVERIFIED_EVIDENCE"
    if not receipt.issued <= observation.now < receipt.expires:
        return "INVALID_VALIDITY"
    if type(observation.used_operations) is not tuple:
        return "INVALID_FIXTURE"
    if (expected.operation in observation.used_operations or
            observation.anchor_generation != expected.generation - 1):
        return "REPLAY_OR_GENERATION_MISMATCH"
    if observation.current_ref != expected.base:
        return "STALE_REF"
    if observation.mirror_matches is not True:
        return "MIRROR_DRIFT"
    return "MODEL_MATCH_ONLY"


def compare_release_fixture(qualified_ref, observed_ref, expected_digest, observed_digest):
    """Separate release-binding fixture; no artifact verification or release action."""
    if (qualified_ref != "c" * 40 or expected_digest != "1" * 64 or
            observed_ref != qualified_ref or observed_digest != expected_digest):
        return "RELEASE_MISMATCH"
    return "MODEL_MATCH_ONLY"


class AdmissionFixtureTest(unittest.TestCase):
    def setUp(self):
        self.context = FixtureContext()
        self.receipt = FixtureReceipt(self.context)
        self.observation = FixtureObservation()

    def compare(self, receipt=None, observation=None):
        return compare_fixture(self.context,
                               self.receipt if receipt is None else receipt,
                               self.observation if observation is None else observation)

    def test_gov01_positive_context_is_model_match_only(self):
        self.assertEqual(self.compare(), "MODEL_MATCH_ONLY")

    def test_gov02_wrong_actor_model_denies(self):
        for actor in ("fixture-developer", "fixture-runner", "unknown"):
            with self.subTest(actor=actor):
                self.assertEqual(self.compare(observation=replace(
                    self.observation, actor=actor)), "ROLE_BOUNDARY_MISMATCH")

    def test_gov03_each_context_field_is_exact(self):
        for field in self.context.__dataclass_fields__:
            old = getattr(self.context, field)
            altered = old + 1 if type(old) is int else old + "-different"
            with self.subTest(field=field):
                self.assertEqual(self.compare(receipt=replace(self.receipt,
                    context=replace(self.context, **{field: altered}))), "CONTEXT_MISMATCH")

    def test_gov04_unverified_checks_and_review(self):
        for field in ("checks_verified", "review_verified"):
            with self.subTest(field=field):
                self.assertEqual(self.compare(receipt=replace(
                    self.receipt, **{field: False})), "UNVERIFIED_EVIDENCE")

    def test_gov05_signature_observation_not_verified(self):
        self.assertEqual(self.compare(receipt=replace(
            self.receipt, signature_verified=False)), "UNVERIFIED_EVIDENCE")

    def test_gov06_replay_generation_and_stale_ref(self):
        cases = (
            ({"used_operations": (self.context.operation,)}, "REPLAY_OR_GENERATION_MISMATCH"),
            ({"anchor_generation": 6}, "REPLAY_OR_GENERATION_MISMATCH"),
            ({"anchor_generation": 8}, "REPLAY_OR_GENERATION_MISMATCH"),
            ({"current_ref": "9" * 40}, "STALE_REF"),
        )
        for changes, result in cases:
            with self.subTest(changes=changes):
                self.assertEqual(self.compare(observation=replace(
                    self.observation, **changes)), result)

    def test_gov06_validity_interval(self):
        for now in (99, 120, 121):
            with self.subTest(now=now):
                self.assertEqual(self.compare(observation=replace(
                    self.observation, now=now)), "INVALID_VALIDITY")
        self.assertEqual(self.compare(observation=replace(
            self.observation, now=100)), "MODEL_MATCH_ONLY")
        self.assertEqual(self.compare(receipt=replace(
            self.receipt, issued=120)), "INVALID_VALIDITY")

    def test_gov07_shared_privilege_model_denies(self):
        for changes in ({"independent_roles": False}, {"developer_can_modify_boundary": True}):
            with self.subTest(changes=changes):
                self.assertEqual(self.compare(observation=replace(
                    self.observation, **changes)), "ROLE_BOUNDARY_MISMATCH")

    def test_gov08_unavailable_or_uncertain_state(self):
        for field in ("authority_available", "anchor_available", "policy_available",
                      "outcome_known"):
            with self.subTest(field=field):
                self.assertEqual(self.compare(observation=replace(
                    self.observation, **{field: False})), "UNVERIFIED_STATE")

    def test_gov09_mirror_drift_stops_model(self):
        self.assertEqual(self.compare(observation=replace(
            self.observation, mirror_matches=False)), "MIRROR_DRIFT")

    def test_gov10_unreconciled_restore(self):
        self.assertEqual(self.compare(observation=replace(
            self.observation, recovery_reconciled=False)), "UNVERIFIED_STATE")

    def test_gov11_recovery_dependency_model(self):
        outage = replace(self.observation, cap_available=False, gateway_available=False)
        self.assertEqual(self.compare(observation=outage), "MODEL_MATCH_ONLY")
        self.assertEqual(self.compare(observation=replace(
            outage, independent_recovery=False)), "UNVERIFIED_STATE")

    def test_gov12_separate_release_binding(self):
        for ref, digest in (("b" * 40, "1" * 64), ("c" * 40, "2" * 64)):
            with self.subTest(ref=ref, digest=digest):
                self.assertEqual(compare_release_fixture("c" * 40, ref, "1" * 64, digest),
                                 "RELEASE_MISMATCH")
        self.assertEqual(compare_release_fixture("c" * 40, "c" * 40, "1" * 64, "1" * 64),
                         "MODEL_MATCH_ONLY")

    def test_invalid_fixture_and_strict_flags(self):
        self.assertEqual(compare_fixture(self.context, {}, self.observation),
                         "INVALID_FIXTURE")
        self.assertEqual(self.compare(receipt=replace(self.receipt,
                         context=replace(self.context, repository=True))), "CONTEXT_MISMATCH")
        self.assertEqual(self.compare(observation=replace(self.observation, now=True)),
                         "INVALID_FIXTURE")
        self.assertEqual(self.compare(receipt=replace(self.receipt, checks_verified=1)),
                         "UNVERIFIED_EVIDENCE")
        self.assertEqual(self.compare(observation=replace(self.observation, anchor_available=None)),
                         "UNVERIFIED_STATE")
        other = replace(self.context, repository=999)
        self.assertEqual(compare_fixture(other, FixtureReceipt(other), self.observation),
                         "OUTSIDE_FIXED_FIXTURE")


class LocalGitCasTest(unittest.TestCase):
    def test_gov06_real_local_compare_and_swap_rejects_stale_base(self):
        # A disposable bare repo under the test identity, NOT an independent authority.
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
            env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
                       GIT_AUTHOR_NAME="Fixture", GIT_AUTHOR_EMAIL="fixture@example.invalid",
                       GIT_COMMITTER_NAME="Fixture", GIT_COMMITTER_EMAIL="fixture@example.invalid")
            def git(*args, data=None, check=True):
                return subprocess.run(["git", "-C", str(root), *args], input=data,
                                      text=True, capture_output=True, check=check, env=env,
                                      timeout=15)
            git("init", "--bare", "--template=")
            tree = git("mktree", data="").stdout.strip()
            base = git("commit-tree", tree, "-m", "fixture-base").stdout.strip()
            candidate = git("commit-tree", tree, "-p", base, "-m", "fixture-candidate").stdout.strip()
            other = git("commit-tree", tree, "-p", base, "-m", "fixture-other").stdout.strip()
            ref = "refs/heads/fixture"
            git("update-ref", ref, base)
            git("update-ref", ref, candidate, base)
            self.assertEqual(git("rev-parse", ref).stdout.strip(), candidate)
            stale = git("update-ref", ref, other, base, check=False)
            self.assertNotEqual(stale.returncode, 0)
            self.assertEqual(git("rev-parse", ref).stdout.strip(), candidate)
            # Prove the limitation: the local test identity can also directly write.
            git("update-ref", ref, other)
            self.assertEqual(git("rev-parse", ref).stdout.strip(), other)


if __name__ == "__main__":
    unittest.main()
