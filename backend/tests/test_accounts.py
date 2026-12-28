"""The accounts API, tested against a real database."""

import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from uuid import UUID, uuid4

import jwt
import psycopg
import pytest
from alembic import command
from alembic.config import Config
from alembic.util import CommandError
from sqlalchemy import select, text

from app.accounts import service, sessions
from app.accounts.models import Profile, RefreshToken
from app.api.dependencies import ACCESS_COOKIE, REFRESH_COOKIE
from app.core import security
from app.infrastructure.database import anonymous_session, get_engine, owner_session

PASSWORD = "correct horse battery"


def register(browser, email="ada@example.com", name="Ada"):
    response = browser.post(
        "/api/v1/auth/register",
        json={"email": email, "password": PASSWORD, "display_name": name},
    )
    assert response.status_code == 201, response.text
    return response.json()


def log_in(browser, email="ada@example.com", password=PASSWORD):
    return browser.post("/api/v1/auth/login", json={"email": email, "password": password})


# --- Sign up and sign in


def test_register_signs_the_user_in(browser):
    created = register(browser, email="Ada@Example.com")

    assert created["email"] == "ada@example.com"
    assert created["proficiency"] is None
    assert created["external_ai_consent"] is False
    assert "password" not in str(created)
    assert browser.get("/api/v1/me").json() == created


def test_cookies_are_protected_from_javascript(browser):
    response = browser.post(
        "/api/v1/auth/register",
        json={"email": "ada@example.com", "password": PASSWORD, "display_name": "Ada"},
    )
    cookies = response.headers.get_list("set-cookie")
    assert len(cookies) == 2
    assert all("HttpOnly" in cookie and "SameSite=lax" in cookie for cookie in cookies)


def test_cookies_are_https_only_by_default(browser, monkeypatch):
    from app.core.config import get_auth_settings

    monkeypatch.delenv("COOKIE_SECURE")
    get_auth_settings.cache_clear()
    response = browser.post(
        "/api/v1/auth/register",
        json={"email": "ada@example.com", "password": PASSWORD, "display_name": "Ada"},
    )
    assert all("Secure" in cookie for cookie in response.headers.get_list("set-cookie"))


def test_email_can_be_used_only_once(browser, new_browser):
    register(browser)
    response = new_browser().post(
        "/api/v1/auth/register",
        json={"email": "ADA@example.com", "password": PASSWORD, "display_name": "Other"},
    )
    assert response.status_code == 409
    assert response.json()["code"] == "EMAIL_IN_USE"


@pytest.mark.parametrize(
    "change",
    [
        {"password": "short"},
        {"email": "not-an-email"},
        {"display_name": "   "},
        {"display_name": "bad\x00name"},
        {"owner_id": str(uuid4())},
    ],
)
def test_invalid_sign_up_is_rejected_without_repeating_the_input(browser, change):
    body = {"email": "ada@example.com", "password": PASSWORD, "display_name": "Ada"} | change
    response = browser.post("/api/v1/auth/register", json=body)

    assert response.status_code == 422
    assert response.json()["code"] == "INVALID_INPUT"
    assert response.json()["details"][0]["field"] == next(iter(change))
    assert body["password"] not in response.text


def test_wrong_password_and_unknown_email_look_the_same(browser, new_browser):
    register(browser)
    wrong_password = log_in(new_browser(), password="wrong password")
    unknown_email = log_in(new_browser(), email="nobody@example.com")

    assert wrong_password.status_code == unknown_email.status_code == 401
    for response in (wrong_password, unknown_email):
        assert response.json()["message"] == "Email or password is incorrect."


def test_repeated_failures_are_throttled_and_recover(browser, new_browser, owner_connection):
    register(browser)
    attacker = new_browser()
    for _ in range(service.MAX_LOGIN_ATTEMPTS):
        assert log_in(attacker, password="wrong password").status_code == 401

    blocked = log_in(attacker)  # Even the right password must wait now.
    assert blocked.status_code == 429
    assert 0 < int(blocked.headers["Retry-After"]) <= 15 * 60
    assert blocked.json()["retryable"] is True

    owner_connection.execute(
        "UPDATE login_attempts SET window_started_at = now() - interval '16 minutes'"
    )
    assert log_in(attacker).status_code == 200


def test_parallel_guesses_cannot_pass_the_limit(browser, new_browser):
    register(browser)
    with ThreadPoolExecutor(8) as pool:
        futures = [
            pool.submit(log_in, new_browser(), "ada@example.com", "wrong password")
            for _ in range(12)
        ]
        statuses = [future.result().status_code for future in futures]
    assert statuses.count(401) == service.MAX_LOGIN_ATTEMPTS
    assert statuses.count(429) == 12 - service.MAX_LOGIN_ATTEMPTS


def test_successful_sign_in_resets_the_counter(browser):
    register(browser)
    for _ in range(2):
        for _ in range(service.MAX_LOGIN_ATTEMPTS - 1):
            log_in(browser, password="wrong password")
        assert log_in(browser).status_code == 200


# --- Sessions


def test_signed_out_visitor_is_rejected(browser):
    response = browser.get("/api/v1/me")
    assert response.status_code == 401
    assert response.json()["request_id"] == response.headers["X-Request-ID"]


def test_sign_out_ends_the_session_even_for_a_copied_token(browser, new_browser):
    register(browser)
    access, refresh = browser.cookies[ACCESS_COOKIE], browser.cookies[REFRESH_COOKIE]

    assert browser.post("/api/v1/auth/logout").status_code == 204
    assert browser.get("/api/v1/me").status_code == 401

    thief = new_browser()
    thief.cookies.set(ACCESS_COOKIE, access)
    thief.cookies.set(REFRESH_COOKIE, refresh)
    assert thief.get("/api/v1/me").status_code == 401
    assert thief.post("/api/v1/auth/refresh").status_code == 401


def test_sign_out_leaves_other_devices_signed_in(browser, new_browser):
    register(browser)
    phone = new_browser()
    log_in(phone)
    browser.post("/api/v1/auth/logout")
    assert phone.get("/api/v1/me").status_code == 200


def test_refresh_replaces_the_token(browser):
    register(browser)
    old = browser.cookies[REFRESH_COOKIE]
    response = browser.post("/api/v1/auth/refresh")
    assert response.json() == {"expires_in": 900}
    assert browser.cookies[REFRESH_COOKIE] != old
    assert browser.get("/api/v1/me").status_code == 200


def test_reusing_an_old_refresh_token_ends_the_session(browser, new_browser, monkeypatch):
    monkeypatch.setattr(sessions, "REUSE_GRACE_PERIOD", timedelta(0))
    register(browser)
    stolen = browser.cookies[REFRESH_COOKIE]
    browser.post("/api/v1/auth/refresh")
    time.sleep(0.01)

    thief = new_browser()
    thief.cookies.set(REFRESH_COOKIE, stolen)
    assert thief.post("/api/v1/auth/refresh").status_code == 401
    assert browser.get("/api/v1/me").status_code == 401


def test_two_tabs_can_refresh_at_the_same_time(browser):
    register(browser)
    token = browser.cookies[REFRESH_COOKIE]
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(sessions.renew_session, [token] * 4))
    assert all(results)
    assert all(sessions.find_current_user(result.access_token) for result in results)


def test_expired_and_forged_tokens_are_rejected(browser, monkeypatch):
    user_id = UUID(register(browser)["id"])
    claims = jwt.decode(browser.cookies[ACCESS_COOKIE], options={"verify_signature": False})
    forged = jwt.encode(claims, "another-secret-that-is-long-enough", algorithm="HS256")
    unsigned = jwt.encode(claims, None, algorithm="none")
    monkeypatch.setattr(security, "ACCESS_TOKEN_LIFETIME", timedelta(seconds=-1))
    expired = security.create_access_token(user_id, UUID(claims["sid"]))

    for token in (forged, unsigned, expired, "garbage"):
        assert sessions.find_current_user(token) is None
    for token in (f"{user_id}.wrong", "garbage", ""):
        assert sessions.renew_session(token) is None


def test_expired_session_cannot_be_renewed(browser, owner_connection):
    register(browser)
    owner_connection.execute("UPDATE refresh_tokens SET expires_at = now() - interval '1 second'")
    assert browser.post("/api/v1/auth/refresh").status_code == 401
    assert browser.get("/api/v1/me").status_code == 401


@pytest.mark.parametrize("origin", [None, "https://evil.example", "null"])
def test_other_websites_cannot_change_data(browser, origin):
    profile = register(browser)
    del browser.headers["Origin"]
    headers = {"Origin": origin} if origin else {}
    response = browser.patch(
        "/api/v1/me",
        json={"expected_revision": profile["revision"], "display_name": "Hacked"},
        headers=headers,
    )
    assert response.status_code == 403
    assert browser.get("/api/v1/me").json()["display_name"] == "Ada"


# --- Profile and consent


def test_profile_changes_are_saved(browser, new_browser):
    revision = register(browser)["revision"]
    changes = {"display_name": "Ada L.", "proficiency": "advanced", "interests": ["NLP", "RAG"]}
    updated = browser.patch("/api/v1/me", json={"expected_revision": revision} | changes).json()

    assert updated["revision"] == revision + 1
    later = new_browser()
    log_in(later)
    assert later.get("/api/v1/me").json().items() >= changes.items()


def test_old_page_cannot_overwrite_newer_changes(browser):
    revision = register(browser)["revision"]
    body = {"expected_revision": revision, "proficiency": "advanced"}
    assert browser.patch("/api/v1/me", json=body).status_code == 200

    response = browser.patch("/api/v1/me", json=body | {"proficiency": "beginner"})
    assert response.status_code == 409
    assert response.json()["code"] == "VERSION_CONFLICT"
    assert browser.get("/api/v1/me").json()["proficiency"] == "advanced"


@pytest.mark.parametrize("change", [{"proficiency": "expert"}, {"display_name": None}])
def test_invalid_profile_changes_are_rejected(browser, change):
    revision = register(browser)["revision"]
    response = browser.patch("/api/v1/me", json={"expected_revision": revision} | change)
    assert response.status_code == 422


def test_consent_history_is_kept(browser, owner_connection):
    revision = register(browser)["revision"]
    for choice in (True, True, False):  # Repeating a choice adds nothing.
        response = browser.patch(
            "/api/v1/me", json={"expected_revision": revision, "external_ai_consent": choice}
        )
        assert response.json()["external_ai_consent"] is choice
        revision = response.json()["revision"]

    rows = owner_connection.execute("SELECT granted FROM consent_events ORDER BY id").fetchall()
    assert rows == [(True,), (False,)]


# --- Deleting an account


def test_delete_account_needs_the_password_and_removes_everything(
    browser, new_browser, owner_connection
):
    other = new_browser()
    register(other, email="grace@example.com", name="Grace")
    revision = register(browser)["revision"]
    browser.patch("/api/v1/me", json={"expected_revision": revision, "external_ai_consent": True})

    wrong = browser.request("DELETE", "/api/v1/me", json={"password": "wrong password"})
    assert wrong.status_code == 403
    assert wrong.json()["message"] == "Password is incorrect."
    assert browser.get("/api/v1/me").status_code == 200

    access = browser.cookies[ACCESS_COOKIE]
    right = browser.request("DELETE", "/api/v1/me", json={"password": PASSWORD})
    assert right.status_code == 204
    assert sessions.find_current_user(access) is None
    assert log_in(browser).status_code == 401

    for table, expected in (
        ("users", 1),
        ("profiles", 1),
        ("refresh_tokens", 1),
        ("consent_events", 0),
    ):
        count = owner_connection.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
        assert count == expected, table
    assert other.get("/api/v1/me").json()["display_name"] == "Grace"


# --- Database protection


def test_database_hides_other_users_rows(browser, new_browser):
    ada = UUID(register(browser)["id"])
    grace = UUID(register(new_browser(), email="grace@example.com")["id"])

    with owner_session(ada) as db:
        assert db.scalars(select(Profile.owner_id)).all() == [ada]
        assert db.scalars(select(RefreshToken.owner_id)).all() == [ada]
        changed = db.execute(
            text("UPDATE profiles SET display_name = 'x' WHERE owner_id != :me"), {"me": ada}
        )
        assert changed.rowcount == 0
        removed = db.execute(text("DELETE FROM users WHERE id = :id"), {"id": grace})
        assert removed.rowcount == 0
    with anonymous_session() as db:
        assert db.scalars(select(Profile.owner_id)).all() == []


@pytest.mark.parametrize(
    "statement",
    [
        "INSERT INTO consent_events (owner_id, consent_kind, granted, policy_version) "
        "VALUES (:other, 'external_ai', true, 'x')",
        "UPDATE consent_events SET granted = true",
        "DELETE FROM consent_events",
        "UPDATE users SET password_hash = 'x'",
        "ALTER TABLE profiles DISABLE ROW LEVEL SECURITY",
    ],
)
def test_api_database_user_cannot_do_dangerous_things(browser, new_browser, statement):
    ada = UUID(register(browser)["id"])
    grace = register(new_browser(), email="grace@example.com")["id"]
    params = {"other": grace} if ":other" in statement else {}
    with pytest.raises(Exception) as caught:
        with owner_session(ada) as db:
            db.execute(text(statement), params)
    assert isinstance(caught.value.orig, psycopg.errors.InsufficientPrivilege)


def test_reused_connection_forgets_the_previous_user(browser):
    ada = register(browser)["id"]
    with get_engine().connect() as connection:
        pid = connection.scalar(text("SELECT pg_backend_pid()"))
        # A mistake on purpose: "false" keeps the setting after the transaction.
        connection.execute(text("SELECT set_config('app.owner_id', :id, false)"), {"id": ada})
        connection.commit()
    with get_engine().connect() as connection:
        assert connection.scalar(text("SELECT pg_backend_pid()")) == pid
        assert connection.scalar(text("SELECT count(*) FROM profiles")) == 0


def test_migrations_match_the_models_and_can_be_undone(postgres, database, monkeypatch):
    monkeypatch.setenv("POSTGRES_USER", "owner")
    monkeypatch.setenv("POSTGRES_PASSWORD", postgres.password)
    from tests.conftest import clear_caches

    clear_caches()
    config = Config("alembic.ini")
    try:
        command.check(config)
    except CommandError as error:
        pytest.fail(str(error))
    command.downgrade(config, "base")
    command.upgrade(config, "head")
