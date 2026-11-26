from __future__ import annotations

import pytest
from starlette.requests import Request

from app import auth


def make_request(session: dict) -> Request:
    return Request({"type": "http", "method": "GET", "path": "/", "headers": [], "session": session})


def test_hash_and_verify_roundtrip():
    encoded = auth.hash_password("correct horse battery")
    assert encoded.startswith("scrypt$")
    assert auth.verify_password("correct horse battery", encoded)


def test_verify_rejects_wrong_password():
    encoded = auth.hash_password("correct horse battery")
    assert not auth.verify_password("correct horse batterY", encoded)


def test_verify_rejects_malformed_hash():
    assert not auth.verify_password("anything", "not-a-hash")
    assert not auth.verify_password("anything", "bcrypt$1$2$3$aa$bb")


def test_hash_is_salted():
    assert auth.hash_password("same") != auth.hash_password("same")


def test_empty_password_is_refused():
    with pytest.raises(ValueError):
        auth.hash_password("")


def test_csrf_token_is_stable_and_verified():
    session: dict = {}
    request = make_request(session)
    token = auth.csrf_token(request)
    assert auth.csrf_token(request) == token
    assert auth.verify_csrf(request, token)
    assert not auth.verify_csrf(request, token + "x")
    assert not auth.verify_csrf(request, None)


def test_csrf_requires_existing_session_token():
    request = make_request({})
    assert not auth.verify_csrf(request, "guessed")


def test_sign_in_then_sign_out_clears_session():
    session: dict = {}
    request = make_request(session)
    auth.sign_in(request)
    assert auth.is_authenticated(request)
    assert auth.verify_csrf(request, auth.csrf_token(request))
    auth.sign_out(request)
    assert not auth.is_authenticated(request)
