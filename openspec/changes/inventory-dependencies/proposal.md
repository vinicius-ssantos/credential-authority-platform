## Why
M15-01 (#29) asks for an SBOM and scans. Images and lockfiles are pinned, but nothing lists what is inside them.
## What Changes
- `tools/sbom.py`: CycloneDX inventory of the three pinned images and both lockfiles, checked against OSV.
- OpenBao image moved from 2.7.2 to 2.7.4 after the first scan.
## Impact
No runtime permission change. Run by hand; not a CI gate.
