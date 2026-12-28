## Decisions
- No third-party scanner binary: the images list their own packages and OSV is queried by name and version.
- An incomplete answer (fewer results, or a paged result) stops the run instead of reporting fewer findings.
- Not a CI gate: new advisories would fail unrelated changes, and severity triage is still manual.
- Go modules of the OpenBao binary are not reported: OSV versions of that module do not order against release tags.
