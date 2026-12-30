## ADDED Requirements

### Requirement: Reads are offered over MCP
The MCP server SHALL offer only the typed reads, under an existing task, and SHALL offer no tool that grants,
unlocks or returns a credential.

#### Scenario: Read under a task
- **WHEN** an agent calls a read tool with a granted task
- **THEN** the broker's typed reply is returned

#### Scenario: Anything else
- **WHEN** the tool or an argument is not declared
- **THEN** the call fails without reaching the instance
