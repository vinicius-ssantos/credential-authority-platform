## ADDED Requirements

### Requirement: The owner can store one value in one command
The owner's script SHALL store a value from the clipboard without putting it in arguments or files, SHALL clear the
clipboard, and SHALL refuse an empty, multi-word or share-shaped content.

#### Scenario: A copied command instead of a value
- **WHEN** the clipboard holds a command line
- **THEN** nothing is stored
