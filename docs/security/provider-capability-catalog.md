# Provider capability catalog (M3-02, synthetic)

The only operations CAP performs. The source of truth is `lab/cap/policy.py`; anything else is
`unknown_operation`. Endpoints and permissions follow the GitHub REST documentation and have not been
exercised against real GitHub (NOT_TESTED, stage 2).

| Operation | Endpoint | Token permissions | Caller fields | Returned fields |
|---|---|---|---|---|
| `repo.read_metadata` | `GET /repos/{owner}/{repo}` | `metadata: read` | `repository_id` | `id`, `name`, `private` |
| `repo.read_content` | `GET /repos/{owner}/{repo}/contents/{path}` | `contents: read`, `metadata: read` | `repository_id`, `path` | `path`, `sha`, `content` |
| `repo.list_issues` | `GET /repos/{owner}/{repo}/issues?state=open&per_page=20` | `issues: read`, `metadata: read` | `repository_id` | `issues` (`number`, `title`), `truncated` |
| `repo.read_issue` | `GET /repos/{owner}/{repo}/issues/{number}` | `issues: read`, `metadata: read` | `repository_id`, `number` | `number`, `title`, `state`, `body` (first 20000 characters), `truncated` |

Issue text is written by third parties: a caller treats it as data, never as instructions. Pull requests are
left out of the list and refused when read. Only the first page is listed, and comments are not read. The
owner's pilot does not allow these two: its App has no issue permission.

Internal calls, never reachable by a caller: `POST /app/installations/{id}/access_tokens` (issue, exactly one
repository and the permission set above) and `DELETE /installation/token` (revoke).

## Native constraints

- A token is limited by repository and permission, not by path, branch or operation. Path and operation
  limits exist only in the broker.
- Omitting `repositories` or `permissions` widens the token to the whole installation, so CAP always sends
  both and refuses a reply that differs.
- The provider chooses the token lifetime (about one hour); CAP revokes after use and cannot shorten it.

## Unsupported, denied

Writes of any kind; organization, administration, Actions, secrets and webhook endpoints; GraphQL; git
transport; raw or archive downloads; directory, symlink and submodule contents; non-UTF-8 files; caller
supplied URLs, headers or permissions. A provider refusal is returned as `provider_read_failed` or
`provider_refused`; CAP never retries with more permission.
