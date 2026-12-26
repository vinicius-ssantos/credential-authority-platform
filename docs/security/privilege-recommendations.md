# Privilege recommendations (M12-01)

```bash
python3 tools/recommend.py --admin-audit <administrator audit> --audit <broker audit>
```

It reads both hash chains and prints, per identity, permissions that were granted but never used and budgets
far above use. It changes nothing: a person applies a suggestion by granting narrower tasks.

- `suggestions`: at least 3 granting tasks over 30 days (`--min-tasks`, `--min-days`); for a budget, only
  tasks that carried that budget count.
- `insufficientEvidence`: unused, but below those thresholds.
- `usedOnce`: rare use, kept.

## Limitations

- Unused is not unneeded: yearly, incident and recovery work may fall outside the observed history.
- A workload that misused a permission shows it as used.
- A truncated audit hides use. Compare it with the operator checkpoint first; this tool does not.
- Denials do not record the operation asked for and never justify a suggestion.

NOT_TESTED: real usage over weeks or months. The thresholds are a starting choice, not a measured one.
