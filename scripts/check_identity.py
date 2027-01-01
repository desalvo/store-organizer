"""Loopback integration tests using an LDAP directory and a signed OIDC test issuer."""
import os
import secrets
import subprocess
import sys
import threading
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import parse_qs, urlencode, urlsplit

from flask import Flask, request
from joserfc import jwt
from joserfc.jwk import RSAKey
from werkzeug.serving import make_server

from app import auth, create_app, db


def check_ldap(jar):
    password = secrets.token_hex(18)
    with subprocess.Popen(["java", "-cp", jar, str(Path(__file__).with_name("Directory.java"))],
                          env={**os.environ, "SO_CI_LDAP_PASSWORD": password},
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as server:
        try:
            port = int(server.stdout.readline())
            db.set_config("auth.ldap.enabled", "1")
            db.set_config("auth.ldap.server_uri", f"ldap://127.0.0.1:{port}")
            db.set_config("auth.ldap.user_base_dn", "dc=store,dc=test")
            assert auth.authenticate_ldap("reader", "incorrect") is None
            user = auth.authenticate_ldap("reader", password)
            assert user and user.role == "reader" and user.display_name == "Alice"
            dn = db.get_user_by_username("reader")["external_id"]
            assert dn == "uid=reader,dc=store,dc=test"
            db.upsert_user("reader", "Alice", "", "ldap", external_id=dn, is_active=False)
            assert auth.authenticate_ldap("reader", password) is None
            print("LDAP OK: loopback directory, search and bind, reader role, disabled user")
        finally:
            server.stdin.close()
            server.wait(timeout=10)


def check_oidc(app):
    provider = Flask("lab")
    key = RSAKey.generate_key(auto_kid=True)
    secret = secrets.token_hex(16)
    codes = {}
    server = make_server("127.0.0.1", 0, provider)
    issuer = f"http://127.0.0.1:{server.server_port}"

    @provider.get("/.well-known/openid-configuration")
    def discovery():
        return dict(issuer=issuer, authorization_endpoint=issuer + "/authorize", token_endpoint=issuer + "/token",
                    jwks_uri=issuer + "/keys", id_token_signing_alg_values_supported=["RS256"])

    @provider.get("/keys")
    def keys():
        return {"keys": [key.as_dict(private=False)]}

    @provider.post("/token")
    def token():
        credentials = request.authorization
        if not credentials or credentials.password != secret or credentials.username != "lab":
            return {"error": "invalid_client"}, 401
        code = request.form["code"]
        nonce, valid = codes.pop(code)
        now = int(time.time())
        claims = dict(iss=issuer, aud="lab", sub="s-42", preferred_username="sso-reader",
                      iat=now, exp=now + 90, nonce=nonce if valid else "different")
        signed = jwt.encode({"alg": "RS256", "kid": key.kid}, claims, key)
        return dict(access_token=secrets.token_urlsafe(), token_type="Bearer", id_token=signed)

    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        for field, value in dict(enabled="1", issuer=issuer, client_id="lab", client_secret=secret).items():
            db.set_config("auth.sso." + field, value)
        for valid in (False, True):
            client = app.test_client()
            login = client.get("/login/sso")
            assert login.location.startswith(issuer + "/authorize?")
            params = parse_qs(urlsplit(login.location).query)
            code = secrets.token_urlsafe()
            codes[code] = (params["nonce"][0], valid)
            callback = "/auth/sso/callback?" + urlencode(dict(code=code, state=params["state"][0]))
            response = client.get(callback)
            assert response.location == ("/" if valid else "/login")
            assert client.get("/api/articles").status_code == (403 if valid else 302)  # SSO identity awaits a warehouse grant
            assert client.get(callback).location == "/login"
        user = db.get_user_by_username("sso-reader")
        assert user["role"] == "reader" and user["external_id"] == issuer + "|s-42"
        db.set_config("auth.sso.client_secret", secrets.token_hex(16))
        client = app.test_client()
        params = parse_qs(urlsplit(client.get("/login/sso").location).query)
        response = client.get("/auth/sso/callback", query_string=dict(code="unused", state=params["state"][0]))
        assert response.location == "/login" and client.get("/api/articles").status_code == 302
        print("OIDC OK: discovery, HTTP token exchange, signed ID token, nonce, state and client changes")
    finally:
        server.shutdown()
        thread.join()
        server.server_close()


if __name__ == "__main__":
    with TemporaryDirectory() as work:
        for variable in ("SO_DATABASE_URL", "SO_POSTGRES_URL"):
            os.environ.pop(variable, None)
        os.environ.update(SO_DATABASE_BACKEND="sqlite", SO_DB_PATH=str(Path(work) / "test.db"),
                          SECRET_KEY=secrets.token_hex(32), ADMIN_INITIAL_PASSWORD=secrets.token_hex(16),
                          NO_PROXY="127.0.0.1,localhost", no_proxy="127.0.0.1,localhost")
        test_app = create_app()
        test_app.testing = True
        check_ldap(sys.argv[1])
        check_oidc(test_app)
