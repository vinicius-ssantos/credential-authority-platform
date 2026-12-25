## 1. Slice (issues #7, #8, #9, #10, #11, #12, #13: exploratory, none accepted)
- [x] 1.1 Implement identity, policy, audit, state and broker; verify with `python -B -m unittest discover -s tests`.
- [x] 1.2 Add OpenBao signing custody, provider emulator, enrollment and operator recovery.
- [x] 1.3 Add positive, negative, fault, crash, rollback and leak scenarios; verify with `python -B lab/run.py`.
- [x] 1.4 Add the CI job.

## 2. Evidence and review
- [ ] 2.1 Record the CI result for the exact head commit.
- [ ] 2.2 Obtain review of the exact head and disposition its findings. No human second reviewer exists; automated review is labeled as such.
- [ ] 2.3 Verify post-merge CI. Archive only after 2.1 to 2.3.
