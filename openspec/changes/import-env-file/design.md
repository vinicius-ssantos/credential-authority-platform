## Decisions
- The manifest chooses what is stored; the rest of the file never leaves the host process that reads it.
- All or nothing: every name is read and checked before the first is written.
- Refuse what two readers could understand differently ($ expansion, multi-line values) instead of guessing.
- Reserved names and repeated names are compared without case, as Windows does.

## Risks
- Importing a real file is real use; the project rules still allow synthetic values only.
