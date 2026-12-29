## Decisions
- Account API tokens, not user tokens: they stay inside the test account.
- The child only reads token metadata and expires in one hour, so a failed cleanup leaves little.
- Standalone script, no broker adapter: the contract is qualified first, as for PostgreSQL.

## Risks
- The parent token can create tokens in the test account. That account holds nothing and the token expires.
