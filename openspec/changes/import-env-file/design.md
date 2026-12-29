## Decisions
- The manifest chooses what is stored; the rest of the file never leaves the host process that reads it.
- All or nothing: every name is read and checked before the first is written.
- Refuse what two readers could understand differently instead of guessing. Emulating each reader's quoting was
  tried and kept failing review, so the whole file must be blank lines, comments and one-line NAME=value; a listed
  value with `$` outside single quotes is refused.
- Reserved names and repeated names are compared without case, as Windows does.

## Risks
- Importing a real file is real use; the project rules still allow synthetic values only.
