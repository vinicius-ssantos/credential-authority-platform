# M0 discovery acceptance evidence

Date: 2026-12-02. Scope: discovery only; no production qualification, credentials or consumer modifications.

| Delivery | Reviewed exact PR head | Merge commit | PR validation | Post-merge validation |
|---|---|---|---|---|
| Foundation #1 | 699b241247fc3f0bf74ec9316146c1a831f40719 | ee76678e899c6d3696a4b69ed592d694e8ed51bd | [PASS](https://github.com/vinicius-ssantos/credential-authority-platform/actions/runs/46806328379) | [PASS](https://github.com/vinicius-ssantos/credential-authority-platform/actions/runs/46806621456) |
| Inventory #31 | a53a7209461441157ca33712a14700b5ff1e2959 | 9f52da5185b9ec326ceaa5fcf52d4578682f8c6d | [PASS](https://github.com/vinicius-ssantos/credential-authority-platform/actions/runs/46806691415) | [PASS](https://github.com/vinicius-ssantos/credential-authority-platform/actions/runs/46808306509) |
| Backend benchmark #32 | f7ecdbdfb34315a41b40f5e4147cea3061431c28 | aab4e828af9e3b73d1491d78c0be3b36416d25c0 | [PASS](https://github.com/vinicius-ssantos/credential-authority-platform/actions/runs/46806700298) | [PASS](https://github.com/vinicius-ssantos/credential-authority-platform/actions/runs/46808413961) |

All three listed heads have completed Codex code review with no remaining findings. Review receipts: [#1](https://github.com/vinicius-ssantos/credential-authority-platform/pull/1), [#31](https://github.com/vinicius-ssantos/credential-authority-platform/pull/31#issuecomment-7334481037), [#32](https://github.com/vinicius-ssantos/credential-authority-platform/pull/32#issuecomment-7334482267). This is automated code review evidence, not a dedicated security-review receipt.

## M0-01 disposition

Accept the redacted, commit-bound reference inventory and its scoped implementation. The 11 original commits were recomputed after the P2 correction with identical counts, schema validation passed, and the corrected inventory passed four unit tests. Neither counts nor zero values establish active credentials, permissions or provider state. The inventory change was archived and its requirements promoted in PR #34; #2 closed after post-merge CI 46809060417.

## M0-02 disposition

The combined inventory/benchmark tree was tested before merge and the resulting integrated commit aab4e828af9e3b73d1491d78c0be3b36416d25c0 was tested again: 8/8 unit tests, 3/3 strict OpenSpec changes, real OpenBao digest-pinned synthetic smoke 13/13 reported checks including cleanup, and post-merge CI PASS. See credential-backends.md for the accepted MVP decision CAP-M0-02-D1 and remaining limitations. PR #34 exact head 144e69c536f116ec2ef31f5231139921eed5729f passed CI run 46808686974 and [Codex code review](https://github.com/vinicius-ssantos/credential-authority-platform/pull/34#issuecomment-7334766925) without findings; merge 7efd46461e95c1f89741c4769642cea5cd8a60bd passed [post-merge CI](https://github.com/vinicius-ssantos/credential-authority-platform/actions/runs/46809060417). Accept the explicit native-first / OpenBao-only MVP candidate decision with Infisical untested and retained as a fallback candidate for reevaluation, not an operational fallback. The evaluation change was archived and its requirements promoted in PR #36, reviewed head cd682adb4fa4d1fc43520538603cd97f0854f387, merge 7ca61f33004feee373257f856afe517a12f1a7b6; #3 closed after post-merge CI 46874378430. No comparative runtime claim for Infisical.

## M0-03 disposition

Accept the isolated GitHub App sandbox plan (read-only permissions, independent key custody/recovery, 13 planned provider tests). Final head ac3bcbefbe6093ab9bb52b82ff199934c2b9f456 passed [CI](https://github.com/vinicius-ssantos/credential-authority-platform/actions/runs/46874673559) and [independent Codex code review](https://github.com/vinicius-ssantos/credential-authority-platform/pull/33#issuecomment-7344444433) without findings. Merge bf237626710b015082538ff78ce1fe73e48107fc passed [post-merge CI](https://github.com/vinicius-ssantos/credential-authority-platform/actions/runs/46874977876). Archive the scoped design change and promote its requirements; close #4 and M0 only after this acceptance record is integrated and verified. No App, sandbox repo, live key, grant or provider execution was created. All provider tests are NOT RUN; M4 and later recovery tests remain gated.

## Governance

Main remains unprotected on the private GitHub plan. CI and review are advisory evidence; this is not independently enforced admission. M1-02 remains responsible for qualifying the independent authority before privileged implementation. M0-03 planning is accepted; all live provider operations remain gated by their documented dependencies. No production keys, grants or migrations were authorized or exercised.
