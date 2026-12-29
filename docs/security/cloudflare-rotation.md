# Cloudflare account token rotation

`python -B lab/cloudflare_rotation.py --token-file <file outside the repository>` qualifies rotation with an empty
test account. The file holds `CF_TEST_ACCOUNT_ID` and `CF_TEST_TOKEN`, an expiring account API token whose only
permission is Account API Tokens Edit. The script creates a child that can read token metadata for one hour, rolls
it, deletes it and prints scenario names and times only.

## Result

2026-12-29, commit `601d4ab470cc1160281b8b6d0eb1426f6f901e91`, real Cloudflare API, owner's machine: 11 scenarios
passed, none failed. A new token was usable after 0.4 s, the previous value was refused after 0.5 s, the rotated
value was usable after 0.4 s and the deleted token was refused after 0.4 s.

Each time is one request from one location in one run: it is not a propagation guarantee.

## Limits

- Rotation replaces the value in place and keeps the permissions: it does not narrow or shorten anything.
- The parent can create tokens in its account, so whoever holds it controls that account's token permissions.
- NOT_TESTED: a CAP broker path for Cloudflare, custody of the parent, user API tokens, other permissions,
  expiry enforcement, partial failure (rotated but the new value lost), behavior from other locations.
