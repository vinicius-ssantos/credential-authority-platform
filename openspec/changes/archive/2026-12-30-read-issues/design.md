# Design

- Same path as the other reads: one token per request, one repository, revoked after use.
- A task for issues carries no `contents` permission, and a task for files cannot read issues.
- GitHub's issue endpoints also return pull requests. They are dropped from the list and refused when read,
  because no grant covers them.
- Only declared fields are returned. A page is 20 issues and a body 20000 characters, both flagged when cut, so
  a reply stays under the broker's response limit. A page that is larger still is refused.
- Issue text is untrusted third-party input. CAP does not filter it; the caller must not obey it.

## Not tested
Real GitHub. Comments, pagination and pull requests are not implemented.
