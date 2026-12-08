import json
import stat
import sys
import uuid
from types import SimpleNamespace

import pytest

from scripts.security import provision_s03_gui_user as gui


ISSUER = "https://identity.example/auth/realms/TrustNews"


def managed_user(*, enabled=False):
    return {"id": "subject-a", "username": "synthetic_user", "enabled": enabled,
            "attributes": {gui.PROVISIONER_ATTRIBUTE: [gui.PROVISIONER_VALUE]}}


def test_plan_is_stable_for_new_user_and_never_switches_client(capsys):
    args = dict(context="k3s", issuer=ISSUER, username="synthetic_user",
                email=None, user=None, memberships=[], web_ready=True)
    first = gui.build_plan(**args)
    second = gui.build_plan(**args)
    assert first["can_apply"] is True
    assert first["client"] == "TrustNewsWeb"
    assert first["plan_sha256"] == second["plan_sha256"]
    gui.print_plan(first)
    output = capsys.readouterr().out
    assert "client=TrustNewsWeb" in output
    assert "s03_gui_provision=DRY_RUN" in output
    assert "subject-a" not in output


def test_unmarked_disabled_user_requires_explicit_safe_resume():
    base = dict(context="k3s", issuer=ISSUER, username="synthetic_user",
                email=None, memberships=[], web_ready=True)
    unmarked_disabled = {
        **managed_user(), "attributes": {}, "requiredActions": ["UPDATE_PASSWORD"],
    }
    blocked = gui.build_plan(**base, user=unmarked_disabled)
    assert blocked["state"] == "BLOCKED_UNMARKED_DISABLED"
    assert blocked["can_apply"] is False

    resumable = gui.build_plan(
        **base, user=unmarked_disabled, resume_unmarked_disabled=True,
    )
    assert resumable["state"] == "RESUME_UNMARKED_DISABLED"
    assert resumable["can_apply"] is True

    without_password_reset = {**unmarked_disabled, "requiredActions": []}
    assert gui.build_plan(
        **base, user=without_password_reset, resume_unmarked_disabled=True,
    )["state"] == "BLOCKED_UNMARKED_DISABLED"

    assert gui.build_plan(**base, user=managed_user(enabled=True))["can_apply"] is False
    subject = managed_user()["id"]
    expected_org = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{ISSUER}|{subject}"))
    same_owner = {"issuer": ISSUER, "subject": subject, "org_id": expected_org,
                  "active": True, "legacy_client_ids": [f"user_{subject}"]}
    assert gui.build_plan(**{**base, "memberships": [same_owner]}, user=managed_user())["state"] == "RESUME_DISABLED"
    conflict = {**same_owner, "active": False}
    assert gui.build_plan(**{**base, "memberships": [conflict]}, user=managed_user())["state"] == "BLOCKED_MEMBERSHIP"
    assert gui.build_plan(**{**base, "web_ready": False}, user=None)["state"] == "BLOCKED_WEB_CLIENT"


def test_private_credentials_are_0600_and_refuse_unrelated_existing_file(tmp_path):
    path = gui.private_credentials_path(tmp_path, "synthetic_user", resume=False)
    gui.write_credentials(path, "synthetic_user", "temporary-test-password", "user_subject-a")
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert stat.S_IMODE(path.parent.stat().st_mode) == 0o700
    assert json.loads(path.read_text())["quota_client_id"] == "user_subject-a"
    with pytest.raises(RuntimeError, match="cannot be replaced"):
        gui.private_credentials_path(tmp_path, "synthetic_user", resume=False)
    assert gui.private_credentials_path(tmp_path, "synthetic_user", resume=True) == path


def test_private_credentials_refuse_symlinked_directory(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (tmp_path / "secrets").symlink_to(outside, target_is_directory=True)
    with pytest.raises(RuntimeError, match="cannot be a symlink"):
        gui.private_credentials_path(tmp_path, "synthetic_user", resume=False)


def test_web_client_must_have_gateway_and_service_audiences(monkeypatch):
    def request(_client, _method, path, **_kwargs):
        if path.endswith("/clients"):
            return [{"id": "web-uuid", "clientId": "TrustNewsWeb"}]
        if path.endswith("/default-client-scopes"):
            return [{"name": "trustnews-gateway-audience"}]
        return {"enabled": True, "standardFlowEnabled": True}

    monkeypatch.setattr(gui, "keycloak_request", request)
    required = {"trustnews-gateway-audience", "s03-aud-assermetry-news-handler"}
    assert gui.web_client_ready(object(), "/admin/realms/TrustNews", required) is False


def test_service_account_username_is_reserved(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["provision_s03_gui_user", "--context", "k3s",
                                  "--username", "service-account-test"])
    with pytest.raises(SystemExit, match="reserved"):
        gui.main()


def test_provision_enables_user_only_after_membership(monkeypatch, tmp_path):
    events = []
    user_updates = []
    user = {**managed_user(), "attributes": {}}
    subject = user["id"]
    user_state = dict(user)
    credential_path = gui.private_credentials_path(tmp_path, "synthetic_user", resume=False)

    def request(_client, method, path, **kwargs):
        events.append((method, path))
        if method == "GET" and path.endswith("/role-mappings/realm/composite"):
            return [{"name": "default-roles-trustnews"}]
        if method == "PUT" and path.endswith(f"/users/{subject}"):
            user_updates.append(kwargs["json"])
            user_state.update(kwargs["json"])
        if method == "GET" and path.endswith(f"/users/{subject}"):
            return dict(user_state)
        return None

    class Collection:
        def create_index(self, *_args, **_kwargs):
            events.append(("INDEX", "membership"))

        def update_one(self, filt, update, *, upsert):
            assert filt["subject"] == subject and filt["active"] is True
            assert update["$addToSet"]["legacy_client_ids"] == f"user_{subject}"
            assert upsert is True
            events.append(("UPSERT", "membership"))

        def find_one(self, filt, projection):
            assert filt["subject"] == subject and filt["legacy_client_ids"] == f"user_{subject}"
            assert projection == {"_id": 1}
            return {"_id": "membership-id"}

    monkeypatch.setattr(gui, "keycloak_request", request)
    monkeypatch.setattr(gui, "keycloak_user", lambda *_: user)
    monkeypatch.setattr(gui, "membership_rows", lambda *_: [])
    gui.provision(object(), "/admin/realms/TrustNews", "synthetic_user", None,
                  None, ISSUER, Collection(), credential_path)
    assert ("UPSERT", "membership") in events
    assert events.index(("UPSERT", "membership")) < events.index(
        ("PUT", f"/admin/realms/TrustNews/users/{subject}"))
    assert all(not (method == "POST" and "/clients" in path) for method, path in events)
    assert credential_path.exists()
    assert user_updates == [{"enabled": True}]
    assert gui.gui_provenance_kind(
        credential_path, issuer=ISSUER, username="synthetic_user",
        subject=subject, org_id=gui.application_org_id("synthetic_user"),
        disabled=False) == "journal"


def test_privileged_realm_role_blocks_before_membership_or_password(monkeypatch, tmp_path):
    calls = []

    def request(_client, method, path, **_kwargs):
        calls.append((method, path))
        return [{"name": "trust-admin"}]

    monkeypatch.setattr(gui, "keycloak_request", request)
    path = gui.private_credentials_path(tmp_path, "synthetic_user", resume=False)
    with pytest.raises(RuntimeError, match="privileged"):
        gui.provision(object(), "/admin/realms/TrustNews", "synthetic_user", None,
                      managed_user(), ISSUER, object(), path)
    assert len(calls) == 1 and calls[0][0] == "GET"
    assert not path.exists()


@pytest.mark.parametrize("context", ["kind-trust-news", "default"])
def test_delete_plan_requires_provenance_exact_owner_and_terminal_orders(context):
    user = managed_user(enabled=True)
    subject = user["id"]
    org_id = str(uuid.uuid4())
    membership = {"issuer": ISSUER, "subject": subject, "org_id": org_id,
                  "active": True, "legacy_client_ids": [f"user_{subject}"]}
    quota = {"client_id": f"user_{subject}", "reserved": {"news_generation": 0}}
    order = {"client_id": f"user_{subject}", "created_by_username": "synthetic_user",
             "org_id": org_id, "order_id": "order-1", "status": "VALIDATED"}
    base = dict(context=context, issuer=ISSUER, username="synthetic_user",
                user=user, memberships=[membership], quota_document=quota,
                orders=[order], delete_orders=True)
    ready = gui.build_delete_plan(**base)
    assert ready["state"] == "READY" and ready["can_apply"]
    assert ready["subject"] == subject and ready["org_id"] == org_id
    assert ready["plan_sha256"] == gui.build_delete_plan(**base)["plan_sha256"]
    assert gui.build_delete_plan(**{**base, "user": {**user, "attributes": {}}})["state"] == "BLOCKED_UNMANAGED"
    assert gui.build_delete_plan(**{**base, "orders": [{**order, "org_id": str(uuid.uuid4())}]})["state"] == "BLOCKED_ORDERS"
    assert gui.build_delete_plan(**{**base, "orders": [{**order, "status": "VALIDATION_PENDING"}]})["state"] == "BLOCKED_ORDERS"
    assert gui.build_delete_plan(**{**base, "delete_orders": False})["state"] == "BLOCKED_ORDERS_REQUIRE_FLAG"
    assert gui.build_delete_plan(**{**base, "quota_document": {**quota, "reserved": {"news_generation": 1}}})["state"] == "BLOCKED_QUOTA"
    assert gui.build_delete_plan(**{**base, "credentials_valid": False})["state"] == "BLOCKED_CREDENTIALS_FILE"


def test_gui_credentials_file_must_belong_to_exact_user(tmp_path):
    path = gui.private_credentials_path(tmp_path, "synthetic_user", resume=False)
    gui.write_credentials(path, "synthetic_user", "temporary-test-password", "user_subject-a")
    assert gui.gui_credentials_file_valid(path, "synthetic_user", "subject-a")
    assert not gui.gui_credentials_file_valid(path, "other_user", "subject-a")
    assert not gui.gui_credentials_file_valid(path, "synthetic_user", "subject-b")


@pytest.mark.parametrize("context", ["kind-trust-news", "default"])
def test_disabled_partial_run_uses_private_credentials_to_recover(context, tmp_path):
    user = {**managed_user(), "attributes": {}}
    org_id = str(uuid.uuid4())
    membership = {"issuer": ISSUER, "subject": user["id"], "org_id": org_id,
                  "active": True, "legacy_client_ids": ["user_subject-a"]}
    path = gui.private_credentials_path(tmp_path, "synthetic_user", resume=False)
    gui.write_credentials(path, "synthetic_user", "temporary-test-password", "user_subject-a")
    kind = gui.gui_provenance_kind(path, issuer=ISSUER, username="synthetic_user",
                                   subject=user["id"], org_id=org_id, disabled=True)
    assert kind == "legacy_credentials"
    plan = gui.build_plan(context=context, issuer=ISSUER, username="synthetic_user",
                          email=None, user=user, memberships=[membership], web_ready=True,
                          provenance=kind)
    assert plan["state"] == "RESUME_DISABLED"
    delete = gui.build_delete_plan(context=context, issuer=ISSUER,
                                   username="synthetic_user", user=user,
                                   memberships=[membership], quota_document=None,
                                   orders=[], delete_orders=False, provenance=kind)
    assert delete["state"] == "READY"
    assert gui.build_delete_plan(context=context, issuer=ISSUER,
                                 username="synthetic_user", user=user,
                                 memberships=[membership], quota_document=None,
                                 orders=[], delete_orders=False)["state"] == "BLOCKED_UNMANAGED"
    gui.write_gui_provenance(path, issuer=ISSUER, username="synthetic_user",
                              subject=user["id"], org_id=org_id)
    assert gui.gui_provenance_kind(path, issuer=ISSUER, username="synthetic_user",
                                   subject=user["id"], org_id=org_id,
                                   disabled=False) == "journal"
    assert gui.gui_provenance_kind(path, issuer=ISSUER, username="synthetic_user",
                                   subject=user["id"], org_id=str(uuid.uuid4()),
                                   disabled=False) is None
    assert gui.build_delete_plan(context=context, issuer=ISSUER,
                                 username="synthetic_user",
                                 user={**user, "enabled": True},
                                 memberships=[membership], quota_document=None,
                                 orders=[], delete_orders=False,
                                 provenance="legacy_credentials")["state"] == "BLOCKED_UNMANAGED"


@pytest.mark.parametrize("legacy", [False, True])
def test_delete_gui_identity_disables_and_verifies_exact_resources(monkeypatch, tmp_path, legacy):
    events = []
    user = managed_user(enabled=not legacy)
    if legacy:
        user["attributes"] = {}
    subject = user["id"]
    org_id = str(uuid.uuid4())
    membership = {"issuer": ISSUER, "subject": subject, "org_id": org_id,
                  "active": True, "legacy_client_ids": [f"user_{subject}"]}
    state = {"user": user, "membership": membership,
             "quota": {"client_id": f"user_{subject}", "reserved": {}}}
    path = gui.private_credentials_path(tmp_path, "synthetic_user", resume=False)
    gui.write_credentials(path, "synthetic_user", "temporary-test-password", f"user_{subject}")

    class Membership:
        def delete_many(self, filt):
            assert filt == {"issuer": ISSUER, "subject": subject, "org_id": org_id}
            assert state["user"]["enabled"] is False
            events.append("membership")
            state["membership"] = None

    class Quota:
        def find_one(self, filt, _projection):
            assert filt == {"client_id": f"user_{subject}"}
            return state["quota"]

        def delete_one(self, filt):
            assert filt == {"client_id": f"user_{subject}"}
            events.append("quota")
            state["quota"] = None

    def request(_client, method, resource, **kwargs):
        if method == "PUT":
            assert kwargs["json"] == {"enabled": False}
            state["user"] = {**state["user"], "enabled": False}
            events.append("disable")
        elif method == "DELETE":
            assert state["membership"] is None and state["quota"] is None
            assert not path.exists()
            state["user"] = None
            events.append("delete-user")
        return state["user"]

    monkeypatch.setattr(gui, "keycloak_request", request)
    monkeypatch.setattr(gui, "keycloak_user", lambda *_: state["user"])
    monkeypatch.setattr(gui, "membership_rows", lambda *_: [state["membership"]] if state["membership"] else [])
    gui.delete_gui_identity(object(), "/admin/realms/TrustNews", username="synthetic_user",
                            subject=subject, issuer=ISSUER, org_id=org_id,
                            membership_collection=Membership(), quota_collection=Quota(),
                            credentials_path=path)
    assert events == (["membership", "quota", "delete-user"] if legacy else
                      ["disable", "membership", "quota", "delete-user"])
    assert not gui.gui_provenance_path(path).exists()


@pytest.mark.parametrize("order_collection_name", ["orders", "news"])
def test_delete_gui_user_removes_only_terminal_owned_order_before_identity(monkeypatch, tmp_path, order_collection_name):
    gui.private_credentials_path(tmp_path, "synthetic_user", resume=False)
    user = managed_user(enabled=True)
    subject = user["id"]
    org_id = str(uuid.uuid4())
    membership = {"issuer": ISSUER, "subject": subject, "org_id": org_id,
                  "active": True, "legacy_client_ids": [f"user_{subject}"]}
    order = {"client_id": f"user_{subject}", "created_by_username": "synthetic_user",
             "org_id": org_id, "order_id": "order-1", "status": "VALIDATED"}
    events = []

    class Collection:
        def __init__(self, name):
            self.name = name
            self.rows = [order] if name == order_collection_name else []

        def find(self, filt, _projection):
            assert self.name == order_collection_name and filt == {"client_id": f"user_{subject}"}
            return list(self.rows)

        def delete_many(self, filt):
            assert filt == {"order_id": "order-1"}
            events.append(self.name)
            self.rows = []

        def count_documents(self, filt):
            if "order_id" in filt:
                return sum(row.get("order_id") == filt["order_id"] for row in self.rows)
            return len(self.rows)

    database = {name: Collection(name) for name in (order_collection_name, "events", "validations")}
    collections = {"orders": order_collection_name, "events": "events", "validations": "validations"}
    database["s03_memberships"] = object()
    database["clients_quotas"] = object()
    plan = gui.build_delete_plan(context="kind-trust-news", issuer=ISSUER,
        username="synthetic_user", user=user, memberships=[membership],
        quota_document={"client_id": f"user_{subject}"}, orders=[order],
        delete_orders=True, collections=collections)
    args = SimpleNamespace(context="kind-trust-news", username="synthetic_user",
                           delete_orders=True, apply=True, confirm_plan=plan["plan_sha256"])

    def request(_client, method, _path, **_kwargs):
        assert method in {"PUT", "GET"}
        if method == "PUT":
            events.append("disable")
        return {**user, "enabled": False}

    monkeypatch.setattr(gui, "keycloak_request", request)
    monkeypatch.setattr(gui, "delete_gui_identity", lambda *_args, **_kwargs: events.append("identity"))
    assert gui.delete_gui_user(args, database=database, client=object(),
        root="/admin/realms/TrustNews", issuer=ISSUER, repo_root=tmp_path,
        user=user, memberships=[membership],
        quota_document={"client_id": f"user_{subject}"}, collections=collections) == 0
    assert events == ["disable", "events", "validations", order_collection_name, "identity"]


def test_order_collection_names_follow_effective_handler_config():
    configured = {"MONGO_COLLECTION": "news", "MONGO_EVENTS_COLLECTION": "events",
                  "MONGO_VALIDATIONS_COLLECTION": "validations"}
    assert gui.collection_names(configured)["orders"] == "news"
    with pytest.raises(RuntimeError, match="Invalid collection name for orders"):
        gui.collection_names({"MONGO_EVENTS_COLLECTION": "events",
                              "MONGO_VALIDATIONS_COLLECTION": "validations"})
    with pytest.raises(RuntimeError, match="distinct"):
        gui.collection_names({**configured, "MONGO_COLLECTION": "events"})
