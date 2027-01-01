"""Typed proxy broker. A provider token leaves this process only through `token.issue`."""
import json
import os
import ssl
import sys
import threading
import time
import uuid
from datetime import datetime
from http.server import ThreadingHTTPServer
from pathlib import Path

from . import custody, database, identity, policy, registry, vault
from .audit import AuditLog
from .common import Deny, JsonHandler, load_json, serve_until_stopped
from .issuer import Provider, Signer, typed_result
from .limiter import Limiter
from .state import State

MAX_TOKEN_SECONDS = 3600
PROVIDER_CLOCK_SKEW = 60  # The provider computes expiry with its own clock.
# Answers that establish the provider rejected the request before creating anything.
DEFINITIVE_REFUSALS = (400, 401, 403, 404, 422)
REVOKE_ATTEMPTS = 3
# Waits before each repeat of the confirmation read: revocation may take a moment to apply at the provider.
CONFIRM_DELAYS = (0.25, 0.5, 1, 2)
CONFIRM_BUDGET = 6  # Seconds for all confirmation reads and waits together.
DEFAULT_REQUESTS_PER_MINUTE = 600
# The log is read whole on every request: a certificate that is only refused must not grow it at the request rate.
DENIALS_RECORDED_PER_MINUTE = 30


def expiry_bound(issued, assumed):
    """Latest moment the token could work, or None when the provider stated nothing usable."""
    try:
        stated = datetime.fromisoformat(issued["expires_at"].replace("Z", "+00:00")).timestamp()
    except (KeyError, TypeError, ValueError, AttributeError):
        return None
    return max(assumed, int(stated) + PROVIDER_CLOCK_SKEW)


def scope_matches(issued, permissions, repository_id):
    """A reply that omits, widens or garbles its scope or lifetime is a mismatch."""
    try:
        expires = datetime.fromisoformat(issued["expires_at"].replace("Z", "+00:00"))
        return (issued["permissions"] == permissions
                and [r["id"] for r in issued["repositories"]] == [repository_id]
                and expires.timestamp() - time.time() <= MAX_TOKEN_SECONDS + PROVIDER_CLOCK_SKEW)
    except (KeyError, TypeError, ValueError, AttributeError):
        return False


class Broker:
    def __init__(self, registry_path, policy_path, state, signer, provider, containment_path, databases=None, secrets=None,
                 token_delivery=False):
        self.registry_path, self.policy_path, self.state = registry_path, policy_path, state
        self.signer, self.provider = signer, provider
        self.containment_path = Path(containment_path)
        self.limiter, self.denials = Limiter(), Limiter()
        self.databases = databases or {}
        self.secrets = secrets
        self.token_delivery = token_delivery

    def rate_limit(self):
        try:
            limit = load_json(self.containment_path).get("requests_per_minute", DEFAULT_REQUESTS_PER_MINUTE)
            if type(limit) is not int or limit < 0:
                raise ValueError
        except (OSError, ValueError, AttributeError):
            raise Deny("containment_unavailable", 503) from None
        return limit

    def contained(self, principal):
        try:
            return principal in load_json(self.containment_path)["disabled_principals"]
        except (OSError, ValueError, KeyError, TypeError):
            raise Deny("containment_unavailable", 503) from None

    def handle(self, token, raw, peer):
        correlation = uuid.uuid4().hex
        principal = None
        try:
            # Before any state or audit work, so a flood costs one record per window, not one each.
            admitted, first = self.limiter.admit(identity.thumbprint(peer), self.rate_limit(), time.monotonic())
            if not admitted and not first:
                return 429, {"decision": "deny", "reason": "rate_limited", "correlation_id": correlation}
            if not admitted:
                raise Deny("rate_limited", 429)
            self.state.require_current()
            # Read on every request: a disable or rotation applies without a restart.
            current = registry.load(self.registry_path)
            registry.require_committed(current)
            self.state.accept_registry(current["version"])
            rules = registry.load_policy(self.policy_path)
            registry.require_committed(rules, kind="policy")
            self.state.accept_registry(rules["version"], "policy")
            binding, claims = identity.verify(token, raw, current, peer)
            principal = binding["subject"]
            if self.contained(principal):
                raise Deny("principal_contained")
            try:
                request = json.loads(raw, object_pairs_hook=policy.unique_object)
            except ValueError:
                raise Deny("invalid_request", 400) from None
            # Replay check, budget check and consumption are one critical section.
            with self.state.lock:
                if self.state.seen(binding["issuer"], claims["jti"]):
                    raise Deny("replayed_assertion", 409)
                policy.parse_request(request)
                permissions = policy.authorize(
                    rules, binding, claims.get("task"), request,
                    policy.used(rules, claims.get("task"), self.state.audit.entries(), time.time()), time.time())
                # Its own event: the assertion is consumed, and no budget counts it.
                verifying = request["operation"] == policy.VERIFY_OPERATION
                self.state.record({"event": "verified" if verifying else "accepted", "correlation": correlation, "issuer": binding["issuer"],
                                   "jti": claims["jti"], "task": claims["task"], "principal": principal,
                                   "operation": request["operation"], "repository_id": request.get("repository_id"),
                                   **{k: request[k] for k in ("database", "project", "names", "number") if k in request},
                                   "policy_version": rules["version"], "policy_digest": registry.digest(rules)})
            if verifying:
                task = next(t for t in rules["tasks"] if t["id"] == claims["task"])
                # An upper bound only: a revocation or a disable can arrive at any moment before it.
                return 200, {"decision": "allow", "principal": principal, "correlation_id": correlation,
                             "task_expires_at": task["expires_at"]}
            run = self.query if "database" in request else self.execute
            if request["operation"] == policy.SECRET_OPERATION:
                run = self.deliver
            if request["operation"] == policy.TOKEN_OPERATION:
                run = self.issue_token
            return 200, run(correlation, principal, claims["task"], request, permissions)
        except Deny as denial:
            recorded, first = self.denials.admit(identity.thumbprint(peer), DENIALS_RECORDED_PER_MINUTE,
                                                 time.monotonic())
            try:
                if recorded:
                    self.state.record({"event": "denied", "correlation": correlation,
                                       "principal": principal, "reason": denial.reason})
                elif first:
                    print("denials_not_recorded for_this_minute", flush=True)
            except Deny as unrecorded:
                # The refusal stands; quarantine and audit faults are only visible here.
                print("unrecorded_denial", denial.reason, unrecorded.reason, flush=True)
            return denial.status, {"decision": "deny", "reason": denial.reason, "correlation_id": correlation}

    def require_not_revoked(self, task):
        """Read again just before acting: a revocation may have arrived since the request was admitted."""
        if any(t["id"] == task and t["revoked"] for t in registry.load_policy(self.policy_path)["tasks"]):
            raise Deny("task_revoked")

    def issue(self, correlation, principal, task, request, permissions):
        """One installation token with its lease. An outcome that may have created one is never retried."""
        grant = {"event": "grant", "grant_id": correlation, "principal": principal, "task": task,
                 "repository_id": request["repository_id"]}

        def mark(state, **extra):
            self.state.record(dict(grant, state=state, **extra))

        app_jwt = self.signer.app_jwt()
        assumed = int(time.time()) + MAX_TOKEN_SECONDS + PROVIDER_CLOCK_SKEW
        mark("requested", not_after=assumed)  # Durable intent before any provider side effect.
        try:
            status, issued = self.provider.issue(app_jwt, request["repository_id"], permissions)
        except OSError:
            mark("unknown")  # A token may exist. Never retry blindly.
            raise Deny("issuance_outcome_unknown", 502) from None
        if status in DEFINITIVE_REFUSALS:
            mark("failed")
            raise Deny("provider_refused", 502)
        # Any other answer, a server error included, does not prove that no token was created.
        token = issued.get("token") if status == 201 else None
        if not isinstance(token, str):
            mark("unknown")
            raise Deny("issuance_outcome_unknown", 502)
        return mark, token, issued, assumed

    def execute(self, correlation, principal, task, request, permissions):
        mark, token, issued, assumed = self.issue(correlation, principal, task, request, permissions)
        result, problem, revocation = None, None, None
        try:
            mark("issued", not_after=expiry_bound(issued, assumed))
            if not scope_matches(issued, permissions, request["repository_id"]):
                raise Deny("provider_scope_mismatch", 502)
            # Containment is re-read at execution time, not only at admission.
            if self.contained(principal):
                raise Deny("principal_contained")
            self.require_not_revoked(task)
            status, body = self.provider.read(token, request)
            if status != 200:
                raise Deny("provider_read_failed", 502)
            result = typed_result(request, body)
        except Deny as denial:
            problem = denial
        except OSError:
            problem = Deny("provider_read_failed", 502)
        finally:
            revocation = self.revoke(token, request)
            mark(revocation)
        if problem:
            raise problem
        return {"decision": "allow", "correlation_id": correlation, "result": result, "grant_state": revocation}

    def issue_token(self, correlation, principal, task, request, permissions):
        """Hand a program a token the provider expires by itself. A token that is not delivered is revoked."""
        if not self.token_delivery:
            raise Deny("token_delivery_disabled")
        mark, token, issued, assumed = self.issue(correlation, principal, task, request, permissions)
        delivered = False
        try:
            mark("issued", not_after=expiry_bound(issued, assumed))
            if not scope_matches(issued, permissions, request["repository_id"]):
                raise Deny("provider_scope_mismatch", 502)
            if self.contained(principal):
                raise Deny("principal_contained")
            self.require_not_revoked(task)
            # Recorded before the answer, without the token. From here it can only expire by time.
            mark("delivered", permissions=permissions, expires_at=issued["expires_at"])
            delivered = True
        finally:
            if not delivered:
                mark(self.revoke(token, request))
        return {"decision": "allow", "correlation_id": correlation, "grant_state": "delivered",
                "result": {"token": token, "expires_at": issued["expires_at"]}}

    def query(self, correlation, principal, task, request, permissions):
        """A database read: a login made for this request, used here, then revoked. It never leaves the broker."""
        engine = self.databases.get(request["database"])
        if not engine:
            raise Deny("database_unavailable", 503)
        grant = {"event": "grant", "grant_id": correlation, "principal": principal, "task": task,
                 "repository_id": None, "database": request["database"]}

        def mark(state, **extra):
            self.state.record(dict(grant, state=state, **extra))

        mark("requested", not_after=int(time.time()) + MAX_TOKEN_SECONDS)
        try:
            login = engine.issue(permissions["database_role"])
        except OSError:
            mark("unknown")  # A login may exist. Never retry blindly.
            raise Deny("issuance_outcome_unknown", 502) from None
        if login is None:
            mark("failed")
            raise Deny("database_login_refused", 502)
        rows, problem, revocation = None, None, "revocation_unconfirmed"
        try:
            mark("issued", not_after=int(time.time()) + login.seconds + PROVIDER_CLOCK_SKEW)
            if self.contained(principal):
                raise Deny("principal_contained")
            rows = engine.query(login, policy.DATABASE_CATALOG[request["operation"]]["sql"])
        except Deny as denial:
            problem = denial
        except Exception as error:  # Driver exceptions can quote the statement or the user.
            print("database_query_failed", type(error).__name__, flush=True)
            problem = Deny("database_query_failed", 502)
        finally:
            try:
                revocation = "revoked_confirmed" if engine.revoke(login) else "revocation_unconfirmed"
            except Exception as error:
                print("revocation_unconfirmed", type(error).__name__, flush=True)
            mark(revocation)
        if problem:
            raise problem
        return {"decision": "allow", "correlation_id": correlation, "result": {"rows": rows},
                "grant_state": revocation}

    def deliver(self, correlation, principal, task, request, permissions):
        """Hand a program its secrets. There is no grant to revoke: once sent, a value is out of CAP's reach."""
        if self.secrets is None:
            raise Deny("secrets_unavailable", 503)
        values = {name: self.secrets.read(request["project"], name) for name in request["names"]}
        if self.contained(principal):
            raise Deny("principal_contained")
        self.require_not_revoked(task)
        # Recorded before the answer: if it cannot be recorded, nothing is delivered.
        self.state.record({"event": "delivery", "correlation": correlation, "principal": principal, "task": task,
                           "project": request["project"], "names": request["names"]})
        return {"decision": "allow", "correlation_id": correlation, "result": {"values": values}}

    def revoke(self, token, request):
        """Confirmed only with provider acknowledgement and a denied follow-up read.

        Revocation and reading are idempotent, so both are repeated a bounded number of times. Issuance never is.
        """
        for attempt in range(REVOKE_ATTEMPTS):
            try:
                status, _ = self.provider.revoke(token)
            except OSError:
                status = None
            if status is not None and status < 500:
                break
            if attempt + 1 < REVOKE_ATTEMPTS:
                time.sleep(0.2 * 2 ** attempt)
        if status != 204:
            print("revocation_unconfirmed revoke_status", status, flush=True)
            return "revocation_unconfirmed"
        seen = []
        deadline = time.monotonic() + CONFIRM_BUDGET
        for delay in (0, *CONFIRM_DELAYS):
            if deadline - time.monotonic() <= delay:
                break
            time.sleep(delay)
            try:
                status, _ = self.provider.read(token, request, limit=deadline - time.monotonic())
            except OSError:
                status = None
            seen.append(status)
            if status == 401:
                if len(seen) > 1:
                    print("revocation_confirmed_late read_statuses", seen, flush=True)
                return "revoked_confirmed"
        print("revocation_unconfirmed read_statuses", seen, flush=True)
        return "revocation_unconfirmed"

    def recover_open_grants(self):
        """After a crash the token is gone, so an open grant has an unknown outcome."""
        for row in self.state.open_grants():
            self.state.record({"event": "grant", "grant_id": row["id"], "principal": row["principal"],
                               "task": row["task"], "repository_id": row["repository_id"], "state": "unknown"})


class TlsServer(ThreadingHTTPServer):
    """Client certificates are required; the handshake runs in the request thread, not the accept loop."""

    def __init__(self, address, handler, context):
        super().__init__(address, handler)
        self.context = context

    def finish_request(self, request, client_address):
        request.settimeout(10)
        with self.context.wrap_socket(request, server_side=True) as secured:
            self.RequestHandlerClass(secured, client_address, self)

    def handle_error(self, request, client_address):
        print("connection_refused", type(sys.exc_info()[1]).__name__, flush=True)


def tls_context(certificate, key, authority):
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(certificate, key)
    context.load_verify_locations(authority)
    context.verify_mode = ssl.CERT_REQUIRED
    return context


RENEW_SECONDS = 6 * 3600


def renew_custody_token(bao_url, token, accessor=None):
    """A persistent broker keeps its periodic signing token alive. A sealed or absent custody is retried.

    With an accessor it also keeps the owner's write-only token alive, which it can renew but not use."""
    while True:
        try:
            status, _ = custody.call("POST", bao_url + "/v1/auth/token/renew-self", {}, token)
        except OSError:
            status = None
        if status == 200 and accessor:
            try:
                status, _ = custody.call("POST", bao_url + "/v1/auth/token/renew-accessor", {"accessor": accessor},
                                         token)
            except OSError:
                status = None
        if status != 200:
            print("custody_token_not_renewed", status, flush=True)
        time.sleep(RENEW_SECONDS if status == 200 else 60)


def serve(broker, context):
    class Handler(JsonHandler):
        def do_POST(self):
            if self.path != "/v1/operations":
                return self.reply(404, {"decision": "deny", "reason": "unknown_route"})
            scheme, _, token = (self.headers.get("Authorization") or "").partition(" ")
            try:
                raw = self.body()
                if scheme != "Bearer" or not token:
                    raise Deny("missing_identity", 401)
                # Identity comes from the verified TLS peer; forwarded certificate headers are ignored.
                self.reply(*broker.handle(token, raw, self.connection.getpeercert(binary_form=True)))
            except Deny as denial:
                self.reply(denial.status, {"decision": "deny", "reason": denial.reason})
            except Exception as error:  # Fail closed; exception text could carry payloads.
                print("internal_error", type(error).__name__, flush=True)
                self.reply(500, {"decision": "deny", "reason": "internal_error"})

    serve_until_stopped(TlsServer(("0.0.0.0", 8080), Handler, context))


def main():
    audit = AuditLog("/vol/audit/audit.jsonl")
    state = State("/vol/state/state.sqlite", audit, "/vol/control/checkpoint")
    config = load_json("/vol/registry/provider.json")
    broker = Broker(
        registry.REGISTRY, registry.POLICY, state,
        Signer(os.environ["BAO_URL"], Path("/vol/broker/bao-token").read_text().strip(), config["app_id"],
               custody.context()),
        Provider(os.environ["PROVIDER_URL"], config), "/vol/control/containment.json",
        database.engines("/vol/registry/database.json", os.environ["BAO_URL"],
                         Path("/vol/broker/bao-token").read_text().strip()),
        vault.Store(os.environ["BAO_URL"], Path("/vol/broker/bao-token").read_text().strip()),
        config.get("token_delivery") is True)
    try:
        state.require_current()
        broker.recover_open_grants()
    except Deny as denial:
        print("startup_quarantine", denial.reason, flush=True)
    if os.environ.get("CAP_RENEW_CUSTODY_TOKEN"):
        writer = Path("/vol/registry/secret-writer-accessor")
        threading.Thread(target=renew_custody_token, daemon=True,
                         args=(os.environ["BAO_URL"], Path("/vol/broker/bao-token").read_text().strip(),
                               writer.read_text().strip() if writer.exists() else None)).start()
    serve(broker, tls_context("/vol/broker/tls.crt", "/vol/broker/tls.key", "/vol/registry/ca.crt"))


if __name__ == "__main__":
    main()
