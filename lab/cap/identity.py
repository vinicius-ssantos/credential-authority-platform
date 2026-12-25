"""Workload identity: EdDSA assertions bound to an enrolled key and one request body."""
import hashlib

import jwt

from .common import Deny

AUDIENCE = "cap-lab-broker"
TOKEN_TYPE = "cap-workload+jwt"
MAX_LIFETIME = 120
CLOCK_SKEW = 5


def verify(token, body, registry):
    """Return (binding, claims). The enrolled binding, never the caller, defines scope."""
    try:
        header = jwt.get_unverified_header(token)
        if header.get("alg") != "EdDSA" or header.get("typ") != TOKEN_TYPE:
            raise Deny("unsupported_assertion", 401)
        hint = jwt.decode(token, options={"verify_signature": False})
        matches = [b for b in registry["bindings"]
                   if b["issuer"] == hint.get("iss") and b["subject"] == hint.get("sub")]
        if len(matches) != 1:
            raise Deny("unknown_identity", 401)
        binding = matches[0]
        claims = jwt.decode(
            token, binding["public_key"], algorithms=["EdDSA"], audience=AUDIENCE,
            issuer=binding["issuer"], leeway=CLOCK_SKEW,
            options={"require": ["iss", "sub", "aud", "iat", "exp", "jti"], "strict_aud": True})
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
    if not isinstance(claims.get("task"), str):
        raise Deny("invalid_assertion", 401)
    if not binding.get("enabled"):
        raise Deny("identity_disabled", 401)
    return binding, claims
