## Context
Repository content is untrusted: it can carry scanner allowlists, suppression comments and attributes that hide files. Gitleaks 8.30.1 was observed to exit 0 with "no leaks found" when Git could not read the history.

## Goals / Non-Goals
Find leaked values in history and referenced variable names without letting a value leave the scanner. No drift detection (#23), no remediation, no provider calls, no automatic discovery of repositories.

## Decisions
- Scanner: gitleaks 8.30.1, pinned by image digest, in a throwaway container with no network, no capabilities, no host mount and a non-root user. Objects are copied in, so the source checkout is never mounted or written.
- A fresh bare repository holds a copy of the object store, so the source repository's configuration, attributes and ignore files are not consulted. CAP's own configuration is passed explicitly and `gitleaks:allow` comments are ignored.
- The report template emits only rule, commit and path. The tool keeps counts and drops paths and commits.
- Fail closed: any scanner error line, unexpected warning, unexpected exit code or missing completion line makes the repository `scan-error`, never zero findings.
- History covers every local ref and HEAD, including merge resolutions.
- Variable names come only from recognized reference syntax. Names without an underscore are dropped, so that an upper-case token cannot pass as a name. Values are never captured.

## Risks / Trade-offs
The scanner's rules and default path allowlist bound what is found. Commit messages, tag messages, binary files, unfetched refs, submodules and unreachable objects are not covered. A secret shaped like a variable name in a reference position would be printed as a name.

## Migration Plan
None. Additive local tool.

## Open Questions
Whether the operator needs finding locations (paths) in the report. Left out until asked.
