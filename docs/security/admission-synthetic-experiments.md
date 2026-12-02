# M1-02 synthetic admission experiments

Scope: non-privileged, offline design experiments; **NO_GO** for independent admission. The test module lives in tests only, is restricted to a fixed fictional repository/context, and has no network, credential, signing, remote ref, enrollment or release interface. It returns MODEL_MATCH_ONLY or a mismatch category, never an authorization or qualification. Signature, check, role separation and recovery booleans are intentionally abstract observations; a real authority must independently establish them. A model match does not verify any actual external fact.

| GOV case | Local evidence | Operational qualification |
|---|---|---|
| 01 | Exact fixed-context positive model | NOT RUN |
| 02 | Wrong actor rejected in model; local direct write remains possible | NOT RUN |
| 03 | Each of 12 context fields independently mutated | NOT RUN |
| 04 | Policy/workflow/attempt mismatch and unverified review/check flags | NOT RUN |
| 05 | Issuer/context mismatch and abstract signature verification flag | NOT RUN |
| 06 | Replay/generation/validity/ref mismatch model; real disposable local Git update-ref rejects stale expected ref | NOT RUN |
| 07 | Shared privilege / developer-controlled boundary model rejection | NOT RUN |
| 08 | Unavailable authority, anchor, policy or ambiguous outcome model rejection | NOT RUN |
| 09 | Mirror drift model rejection | NOT RUN |
| 10 | Unreconciled recovery and stale generation model rejection | NOT RUN |
| 11 | Model permits consistent independent recovery observations despite CAP/Gateway outage; missing independent recovery rejects | NOT RUN |
| 12 | Separate fixed release-ref/artifact-digest mismatch model | NOT RUN |

The actual Git experiment initializes a temporary bare repository with empty trees and synthetic commits. It checks that a successful compare-and-swap update cannot be overwritten using a stale expected old ref. It also proves that the same local OS identity can write directly without that expected ref. Thus Git atomicity is observed, but enforcement, independence, signatures, monotonic anchor, actual mirror behavior, recovery and release authorization are unverified. No existing repository refs are touched. Tests run offline without provider credentials using Python standard library and Git; the temporary repo is cleaned up.

Reproduce: `py -3 -B -m unittest discover -s tests -p test_admission_model.py -v` (Windows) or `python -B -m unittest discover -s tests -p test_admission_model.py -v`. Report the actual test output against the exact PR head and CI; do not treat these results as GOV-01 through GOV-12 operational PASS. Issue #6 remains open; the qualification matrix in governance-qualification.md remains NOT RUN.
