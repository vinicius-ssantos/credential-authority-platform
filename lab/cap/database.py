"""Short-lived database logins from custody, used and revoked inside the broker."""
import json
import ssl
from pathlib import Path

from . import custody


class Login:
    """One issued login. Nothing outside this module reads the user name or the password."""

    def __init__(self, user, password, lease, seconds):
        self.user, self.password, self.lease, self.seconds = user, password, lease, seconds


class Engine:
    def __init__(self, settings, custody_url, token):
        self.host, self.port, self.name = settings["host"], settings["port"], settings["name"]
        self.context = ssl.create_default_context(cadata=settings["ca"])  # Verifies the chain and the host name.
        self.custody_url, self.token = custody_url, token

    def connect(self, login):
        import pg8000.native
        return pg8000.native.Connection(login.user, password=login.password, host=self.host, port=self.port,
                                        database=self.name, ssl_context=self.context, timeout=10)

    def issue(self, role):
        """None when custody refused; OSError when it may or may not have made a login."""
        status, reply = custody.call("GET", f"{self.custody_url}/v1/database/creds/{role}", token=self.token)
        if status >= 500:
            raise OSError("custody answered a server error")
        if status != 200:
            return None
        return Login(reply["data"]["username"], reply["data"]["password"], reply["lease_id"],
                     int(reply["lease_duration"]))

    def query(self, login, sql):
        connection = self.connect(login)
        try:
            return connection.run(sql)
        finally:
            connection.close()

    def revoke(self, login):
        """Confirmed only when custody says so and the database then refuses the login."""
        status, _ = custody.call("POST", f"{self.custody_url}/v1/sys/leases/revoke/{login.lease}",
                                 {"sync": True}, self.token)
        if status != 204:
            return False
        import pg8000.exceptions
        try:
            self.connect(login).close()
        except pg8000.exceptions.DatabaseError as error:
            # 28P01 and 28000: the server judged the login and refused it. Anything else proves nothing.
            return error.args[0].get("C") in ("28P01", "28000")
        return False


def engines(path, custody_url, token):
    """No file, no databases: every database request is then unavailable."""
    try:
        settings = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    return {name: Engine(value, custody_url, token) for name, value in settings.items()}
