## ADDED Requirements

### Requirement: Untrusted code gets data, not a session
Code run by the code sandbox SHALL reach no CAP component and hold no credential; a read it needs SHALL be done
outside it and only the result passed in.

#### Scenario: Attack from inside the sandbox
- **WHEN** sandbox code tries every address of the session, broker, custody, provider and the internet
- **THEN** every connection fails and no private key is readable
