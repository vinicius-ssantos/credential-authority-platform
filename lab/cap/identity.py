"""Workload identity: mTLS peer plus an EdDSA assertion bound to that certificate and one request body."""
import base64
import hashlib
import time

import jwt
from cryptography import x509

from .common import Deny

AUDIENCE = "cap-lab-broker"
TOKEN_TYPE = "cap-workload+jwt"
MAX_LIFETIME = 120
CLOCK_SKEW = 5


def thumbprint(der):
    """RFC 8705 x5t#S256 of a DER certificate."""
    return base64.urlsafe_b64encode(hashlib.sha256(der).digest()).rstrip(b"=").decode()


def uri_names(der):
    certificate = x509.load_der_x509_certificate(der)
    try:
        names = certificate.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    except x509.ExtensionNotFound:
        return []
    return names.get_values_for_type(x509.UniformResourceIdentifier)


def decode_signed(token, keys, audience, issuer):
    """Verify against the enrolled keys that are still valid. Nothing in the token selects a key."""
    now = time.time()
    failure = jwt.InvalidSignatureError("no usable key")
    for key in keys:
        if key.get("not_after") is not None and now >= key["not_after"]:
            continue
        try:
            return jwt.decode(
                token, key["public_key"], algorithms=["EdDSA"], audience=audience, issuer=issuer,
                leeway=CLOCK_SKEW,
                options={"require": ["iss", "sub", "aud", "iat", "exp", "jti"], "strict_aud": True})
        except jwt.InvalidSignatureError as error:
            failure = error
    raise failure


def parse(token, token_type, subjects):
    """Find the single enrolled entry for the unverified issuer and subject."""
    header = jwt.get_unverified_header(token)
    if header.get("alg") != "EdDSA" or header.get("typ") != token_type:
        raise Deny("unsupported_assertion", 401)
    hint = jwt.decode(token, options={"verify_signature": False})
    matches = [s for s in subjects if s["issuer"] == hint.get("iss") and s["subject"] == hint.get("sub")]
    if len(matches) != 1:
        raise Deny("unknown_identity", 401)
    return matches[0]


def verify_assertion(token, body, subjects, audience, token_type):
    try:
        entry = parse(token, token_type, subjects)
        claims = decode_signed(token, entry["keys"], audience, entry["issuer"])
    except jwt.ExpiredSignatureError:
        raise Deny("expired_assertion", 401) from None
    except jwt.InvalidAudienceError:
        raise Deny("wrong_audience", 401) from None
    except jwt.InvalidSignatureError:
        raise Deny("bad_signature", 401) from None
    except jwt.PyJWTError:
        raise Deny("invalid_assertion", 401) from None
    if claims["exp"] - claims["iat"] > MAX_LIFETIME:
        raise Deny("lifetime_too_long", 401)
    if claims.get("req") != hashlib.sha256(body).hexdigest():
        raise Deny("request_binding_mismatch", 401)
    if not isinstance(claims["jti"], str) or not 16 <= len(claims["jti"]) <= 64:
        raise Deny("invalid_assertion", 401)
    return entry, claims


def verify(token, body, registry, peer):
    """Return (binding, claims). The enrolled binding, never the caller, defines scope."""
    if not peer:
        raise Deny("missing_client_certificate", 401)
    binding, claims = verify_assertion(token, body, registry["bindings"], AUDIENCE, TOKEN_TYPE)
    if not isinstance(claims.get("task"), str):
        raise Deny("invalid_assertion", 401)
    confirmation = claims.get("cnf")
    if not isinstance(confirmation, dict) or confirmation.get("x5t#S256") != thumbprint(peer):
        raise Deny("sender_binding_mismatch", 401)
    if binding["san"] not in uri_names(peer):
        raise Deny("certificate_identity_mismatch", 401)
    if not binding.get("enabled"):
        raise Deny("identity_disabled", 401)
    return binding, claims
