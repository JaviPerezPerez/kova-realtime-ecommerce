import time
import uuid

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from jwt.algorithms import ECAlgorithm

from app.core.errors import ServiceUnavailable, Unauthorized
from app.core.security import JWKSCache, TokenVerifier

ISSUER = "http://supabase.test/auth/v1"
KEY = ec.generate_private_key(ec.SECP256R1())


def jwk() -> dict:
    return {**ECAlgorithm.to_jwk(KEY.public_key(), as_dict=True), "kid": "k1", "alg": "ES256"}


def token(key=KEY, alg="ES256", kid="k1", **overrides) -> str:
    claims = {
        "sub": str(uuid.uuid4()), "aud": "authenticated", "iss": ISSUER,
        "role": "authenticated", "exp": int(time.time()) + 300, **overrides,
    }
    return jwt.encode(claims, key, algorithm=alg, headers={"kid": kid})


@pytest.fixture
def calls() -> list:
    return []


@pytest.fixture
async def verifier(calls):
    def handler(request):
        calls.append(request)
        return httpx.Response(200, json={"keys": [jwk()]})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        yield TokenVerifier(JWKSCache("http://jwks", http), issuer=ISSUER, audience="authenticated")


async def test_accepts_a_valid_token(verifier):
    sub = uuid.uuid4()
    assert (await verifier.verify(token(sub=str(sub)))).id == sub


@pytest.mark.parametrize(
    "overrides",
    [
        {"exp": int(time.time()) - 60},
        {"iss": "https://otro.supabase.co/auth/v1"},
        {"aud": "otra-app"},
        {"role": "anon"},
        {"role": "service_role"},
        {"is_anonymous": True},
        {"sub": "no-es-un-uuid"},
    ],
    ids=["expirado", "issuer", "audience", "anon", "service_role", "anonimo", "sub"],
)
async def test_rejects_bad_claims(verifier, overrides):
    with pytest.raises(Unauthorized):
        await verifier.verify(token(**overrides))


async def test_rejects_signature_from_another_key(verifier):
    with pytest.raises(Unauthorized):
        await verifier.verify(token(key=ec.generate_private_key(ec.SECP256R1())))


async def test_rejects_hs256(verifier):
    with pytest.raises(Unauthorized):
        await verifier.verify(token(key="x" * 64, alg="HS256"))


async def test_rejects_alg_none(verifier):
    with pytest.raises(Unauthorized):
        await verifier.verify(token(key=None, alg="none"))


async def test_rejects_garbage(verifier):
    with pytest.raises(Unauthorized):
        await verifier.verify("no.es.un-jwt")


async def test_unknown_kids_do_not_hammer_the_jwks_endpoint(verifier, calls):
    await verifier.verify(token())
    for i in range(50):
        with pytest.raises(Unauthorized):
            await verifier.verify(token(kid=f"inventado-{i}"))
    assert len(calls) == 1


async def test_jwks_outage_is_a_503_not_a_401():
    transport = httpx.MockTransport(lambda _: httpx.Response(500))
    async with httpx.AsyncClient(transport=transport) as http:
        v = TokenVerifier(JWKSCache("http://jwks", http), issuer=ISSUER, audience="authenticated")
        with pytest.raises(ServiceUnavailable):
            await v.verify(token())
