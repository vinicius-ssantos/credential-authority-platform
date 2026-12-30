# Design

One namespace holds everything, so deleting it removes everything. Small resource limits because the cluster is
shared with running services. The agent's access is already administrative; this rule is what bounds it.
