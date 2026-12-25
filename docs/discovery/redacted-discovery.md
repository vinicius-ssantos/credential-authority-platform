# Redacted discovery (M10-01)

Counts leaked-secret findings in the history of the repositories you name and lists the environment
variable names their tracked files at HEAD reference. Values, paths and commit messages are not reported.
Needs Docker, Git and Python; no dependency is installed on the host.

```
python -B tools/discover.py --repo name=/path/to/repository [--repo other=/path/to/other]
```

The first run pulls the pinned scanner image. The scan itself runs in a throwaway container with no
network. Exit status is non-zero if any named repository was not scanned.

## Reading the report

- `findings`: per scanner rule, distinct file paths and commits. A finding can be a false positive: on
  this repository two `generic-api-key` findings are a sentence in the backlog. No finding locations are
  reported; run the scanner yourself on a repository to locate them.
- `variables`: names, how they are referenced and in how many files.
- `status` other than `scanned` means nothing was counted. It is not a clean result.
- `limitations`: what was not examined.

## Verification

`lab/discovery_test.py` seeds synthetic tokens (removed from history, hidden by repository
configuration, on a side ref, only in a merge resolution) and runs the real scanner. It does not measure
the scanner's detection quality on other token types. Only synthetic repositories and this repository
have been scanned: use on other projects is NOT_TESTED and needs the owner's authorization.
