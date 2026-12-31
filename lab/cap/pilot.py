"""Limits of the owner's read-only pilot (docs/security/pilot-real-use.md). No dependencies."""
import datetime

GITHUB = "https://api.github.com"
# The pilot ends 2027-06-30, that day included.
END = int(datetime.datetime(2027, 7, 1, tzinfo=datetime.timezone.utc).timestamp())
MAX_REPOSITORIES = 3
ALLOWED = {"contents", "issues", "metadata"}


def scope_problem(installation, installed, configured):
    """Why the App as GitHub reports it is outside the pilot, or None.

    `installed` and `configured` map repository id to owner/name.
    """
    try:
        permissions = installation["permissions"]
        if set(permissions) - ALLOWED or any(level != "read" for level in permissions.values()):
            return "the App has permissions beyond read-only contents, issues and metadata"
        if installation["repository_selection"] != "selected":
            return ("the App is installed on all repositories; at GitHub, edit the installation and choose "
                    "Only select repositories")
    except (KeyError, TypeError, AttributeError):
        return "the installation could not be read"
    if not 0 < len(configured) <= MAX_REPOSITORIES:
        return "the pilot allows one to three repositories"
    if installed != configured:
        return "the App's installed repositories differ from the ones declared"
    return None
