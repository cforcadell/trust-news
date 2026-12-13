"""The campaign budget must survive restarts and count ambiguous sends."""

import pytest

from scripts.security.s03_campaign_budget import load_budget, reserve


def test_limit_survives_restart_and_counts_unknown(tmp_path):
    work = tmp_path / "private"
    work.mkdir(mode=0o700)
    path = work / "budget.json"
    state = load_budget(path, "campaign-1", 1)
    first = reserve(path, state, "OWN-A")
    assert first["result"] == "unknown"
    recovered = load_budget(path, "campaign-1", 1)
    assert reserve(path, recovered, "OWN-B") is None
    assert len(recovered["reservations"]) == 1


@pytest.mark.parametrize("limit", [-1, 16, 30])
def test_hard_ceiling_rejects_larger_or_negative_limit(tmp_path, limit):
    with pytest.raises(ValueError):
        load_budget(tmp_path / "budget.json", "campaign-1", limit)


def test_zero_is_not_unlimited(tmp_path):
    state = load_budget(tmp_path / "budget.json", "campaign-1", 0)
    assert reserve(tmp_path / "budget.json", state, "OWN-A") is None


def test_resume_cannot_raise_budget(tmp_path):
    work = tmp_path / "private"
    work.mkdir(mode=0o700)
    path = work / "budget.json"
    state = load_budget(path, "campaign-1", 2)
    reserve(path, state, "OWN-A")
    with pytest.raises(ValueError):
        load_budget(path, "campaign-1", 3)


def test_public_runner_import_does_not_load_admin_modules():
    import subprocess
    import sys

    script = ("import sys; import scripts.security.run_s03_campaign; "
              "import scripts.security.s03_campaign_public; "
              "assert 'scripts.security.migrate_s03_owners' not in sys.modules; "
              "assert 'scripts.security.provision_s03_integration' not in sys.modules")
    subprocess.run([sys.executable, "-c", script], check=True, capture_output=True)


def test_public_runner_rejects_accounts_from_another_prepare(tmp_path):
    import json

    from scripts.security.s03_campaign_public import PublicCampaign

    work = tmp_path / "private"
    work.mkdir(mode=0o700)
    accounts = work / "accounts.json"
    accounts.write_text(json.dumps({"schema": 1, "campaign_id": "campaign-1",
                                    "environment": "kind", "gui": {}, "oauth": {}}))
    accounts.chmod(0o600)
    manifest = work / "manifest.json"
    manifest.write_text(json.dumps({"schema": 1, "campaign_id": "campaign-1",
                                    "environment": "kind", "max_e2e_tests": 0,
                                    "accounts_sha256": "0" * 64,
                                    "frontend_url": "https://localhost/gui/",
                                    "gateway_url": "https://localhost/backend",
                                    "issuer_url": "https://localhost/auth/realms/test"}))
    manifest.chmod(0o600)
    with pytest.raises(ValueError, match="Accounts file"):
        PublicCampaign(campaign_id="campaign-1", manifest_path=manifest,
                       accounts_path=accounts, results_path=work / "test-results.json",
                       budget_path=work / "e2e-budget.json", max_e2e_tests=0,
                       frontend_url=None, gateway_url=None, cert_file=None, key_file=None,
                       ca_file=None, news_file=work / "unused.txt", root=tmp_path)


def test_both_environments_use_the_same_phase_contract(tmp_path):
    from argparse import Namespace
    from pathlib import Path

    from scripts.security.run_s03_campaign import validate_phase_args

    spec = Path(__file__).resolve().parents[2] / "docs/security/s03-campaign-example.json"
    for environment, context in (("kind", "kind-trust-news"), ("hetzner", "default")):
        args = Namespace(campaign="campaign-1", max_e2e_tests=0, phase="prepare",
                         environment=environment, context=context, apply=False,
                         campaign_spec_file=spec,
                         deployment_evidence_file=None,
                         frontend_url="https://example.invalid/gui/",
                         gateway_url="https://example.invalid/backend")
        validate_phase_args(args)
        args.phase = "cleanup"
        validate_phase_args(args)
        args.phase = "test"
        args.context = None
        validate_phase_args(args)
        args.phase = "all"
        with pytest.raises(ValueError):
            validate_phase_args(args)
    args.phase = "prepare"
    args.environment = "kind"
    args.context = "kind-trust-news"
    args.frontend_url = "https://localhost:7443/gui/"
    validate_phase_args(args)
    args.frontend_url = "ftp://localhost:7443/gui/"
    with pytest.raises(ValueError, match="reachable from TEST"):
        validate_phase_args(args)


def test_campaign_spec_is_data_driven_and_rejects_bad_references(tmp_path):
    import json
    from pathlib import Path

    from scripts.security.run_s03_campaign import load_campaign_spec

    example = Path(__file__).resolve().parents[2] / "docs/security/s03-campaign-example.json"
    spec = load_campaign_spec(example, "campaign-1")
    assert len(spec["organizations"]) == 2
    assert [row["kind"] for row in spec["identities"]].count("oauth") == 3
    spec["identities"][0]["org"] = "OTHER"
    invalid = tmp_path / "invalid.json"
    invalid.write_text(json.dumps(spec), encoding="utf-8")
    with pytest.raises(ValueError, match="Invalid identity"):
        load_campaign_spec(invalid, "campaign-1")


def test_oauth_only_campaign_reuses_the_same_profile_contract(tmp_path):
    import json
    from pathlib import Path

    from scripts.security.run_s03_campaign import load_campaign_spec

    profile = Path(__file__).resolve().parents[2] / "docs/security/s03-campaign-oauth-only.json"
    spec = load_campaign_spec(profile, "campaign-1")
    assert {row["kind"] for row in spec["identities"]} == {"oauth"}
    assert len(spec["identities"]) == 3
    spec["identities"] = []
    invalid = tmp_path / "invalid.json"
    invalid.write_text(json.dumps(spec), encoding="utf-8")
    with pytest.raises(ValueError, match="identities"):
        load_campaign_spec(invalid, "campaign-1")


def test_prepare_uses_profile_values_without_alias_prefix_rules(tmp_path, monkeypatch):
    from argparse import Namespace

    from scripts.security import run_s03_campaign as campaign

    spec = {"schema": 1,
            "organizations": [{"alias": "WEST", "news_generation_limit": 3}],
            "identities": [
                {"alias": "PERSON", "kind": "gui", "org": "WEST", "news_generation_limit": 2},
                {"alias": "SERVICE", "kind": "oauth", "org": "WEST", "news_generation_limit": 1,
                 "expires_in_hours": 4,
                 "actions": ["orders:create", "orders:read", "orders:list", "events:read"]}]}
    work = tmp_path / "private"
    work.mkdir(mode=0o700)
    args = Namespace(campaign="campaign-1", context="kind-trust-news", environment="kind",
                     phase="prepare", state_dir=work, admin_state_file=work / "admin-state.json")
    runner = campaign.Campaign(args)
    runner.state = {"phase": "new", "orgs": {}, "users": {}, "integrations": {},
                    "campaign_spec": spec}
    calls = []
    monkeypatch.setattr(campaign, "provision", lambda context, module, options, **kwargs:
                        calls.append((module, options)))
    monkeypatch.setattr(runner, "lookup_user", lambda username: {"id": "subject-1"})
    runner.create()
    assert [module for module, _ in calls] == ["provision_s03_organization",
                                                  "provision_s03_gui_user", "provision_s03_integration"]
    assert calls[0][1][calls[0][1].index("--news-generation-limit") + 1] == "3"
    assert calls[1][1][calls[1][1].index("--news-generation-limit") + 1] == "2"
    assert calls[2][1][calls[2][1].index("--org-news-generation-limit") + 1] == "3"
    assert set(runner.state["users"]) == {"PERSON"}
    assert set(runner.state["integrations"]) == {"SERVICE"}


def test_deployment_verification_requires_private_evidence_in_both_environments(tmp_path):
    from argparse import Namespace

    from scripts.security.run_s03_campaign import validate_phase_args

    path = tmp_path / "deployment.json"
    path.write_text("{}", encoding="utf-8")
    path.chmod(0o600)
    for environment, context in (("kind", "kind-trust-news"), ("hetzner", "default")):
        args = Namespace(campaign="campaign-1", max_e2e_tests=0, phase="verify-on",
                         environment=environment, context=context, apply=False,
                         deployment_evidence_file=None,
                         frontend_url=None, gateway_url=None)
        with pytest.raises(ValueError, match="deployment-evidence-file"):
            validate_phase_args(args)
        args.deployment_evidence_file = path
        validate_phase_args(args)
        args.phase = "verify-off"
        validate_phase_args(args)


def test_public_test_requires_verified_on_before_loading_budget(tmp_path):
    import hashlib
    import json

    from scripts.security.s03_campaign_public import PublicCampaign

    work = tmp_path / "private"
    work.mkdir(mode=0o700)
    accounts = work / "accounts.json"
    accounts.write_text(json.dumps({"schema": 1, "campaign_id": "campaign-1",
                                    "environment": "kind", "gui": {}, "oauth": {}}))
    accounts.chmod(0o600)
    manifest = work / "manifest.json"
    manifest.write_text(json.dumps({"schema": 1, "campaign_id": "campaign-1",
                                    "environment": "kind", "max_e2e_tests": 0,
                                    "accounts_sha256": hashlib.sha256(accounts.read_bytes()).hexdigest(),
                                    "executor_sha256": "0" * 64}))
    manifest.chmod(0o600)
    with pytest.raises(ValueError, match="verified ON deployment"):
        PublicCampaign(campaign_id="campaign-1", manifest_path=manifest,
                       accounts_path=accounts, results_path=work / "test-results.json",
                       budget_path=work / "e2e-budget.json", max_e2e_tests=0,
                       frontend_url=None, gateway_url=None, cert_file=None, key_file=None,
                       ca_file=None, news_file=work / "unused.txt", root=tmp_path)
    assert not (work / "e2e-budget.json").exists()


def test_runtime_checkpoint_matches_all_ready_pods_and_image_digests(monkeypatch):
    from scripts.security import run_s03_campaign as campaign

    digest = "sha256:" + "a" * 64
    evidence = {"candidate_sha": "b" * 40, "deployment_id": "test-build",
                "images": {name: digest for name in campaign.REQUIRED_IMAGES.values()}}

    def fake_kubectl(_context, *args):
        if args[:2] == ("get", "configmap"):
            if args[2] == "s03-runtime":
                return {"data": {"S03_ENABLED": "true", "S03_INTEGRATIONS_ENABLED": "true"}}
            return {"data": {"BLOCKCHAIN_ENABLED": "false"}}
        if args[:2] == ("get", "deployment"):
            return {"metadata": {"generation": 1}, "spec": {"replicas": 1,
                    "selector": {"matchLabels": {"app": args[2]}}},
                    "status": {"readyReplicas": 1, "observedGeneration": 1}}
        if args[:2] == ("get", "pods"):
            deployment = args[args.index("-l") + 1].split("=", 1)[1]
            container = campaign.REQUIRED_IMAGES[deployment]
            return {"items": [{"metadata": {"name": deployment + "-pod"},
                    "status": {"containerStatuses": [{"name": container,
                    "ready": True, "imageID": "registry/image@" + digest}]}}]}
        raise AssertionError(args)

    monkeypatch.setattr(campaign, "kubectl", fake_kubectl, raising=False)
    monkeypatch.setattr(campaign, "run_command", lambda argv, **_: "false\n" if argv[-1] == "BLOCKCHAIN_ENABLED" else "true\n")
    result = campaign.verify_runtime_deployment("kind-trust-news", "true", evidence)
    assert result["images"] == evidence["images"]
    evidence["images"]["gateway"] = "sha256:" + "c" * 64
    with pytest.raises(RuntimeError, match="Image digest"):
        campaign.verify_runtime_deployment("kind-trust-news", "true", evidence)


def test_public_lifecycle_checkpoints_keep_token_on_test_host(tmp_path):
    import hashlib
    import json

    from scripts.security.s03_campaign_public import PublicCampaign, write_private

    root = __import__("pathlib").Path(__file__).resolve().parents[2]
    work = tmp_path / "private"
    work.mkdir(mode=0o700)
    accounts = work / "accounts.json"
    write_private(accounts, {"schema": 1, "campaign_id": "campaign-1", "environment": "kind",
                             "gui": {}, "oauth": {"INT-X": {"client_id": "tnapi-test", "client_secret": "old"}}})
    manifest = work / "manifest.json"
    write_private(manifest, {"schema": 1, "campaign_id": "campaign-1", "environment": "kind",
                             "max_e2e_tests": 0, "accounts_sha256": hashlib.sha256(accounts.read_bytes()).hexdigest(),
                             "executor_sha256": hashlib.sha256((root / "scripts/security/run_s03_campaign.py").read_bytes()).hexdigest(),
                             "issuer_url": "https://example.invalid/auth/realms/test",
                             "frontend_url": "https://example.invalid/gui/", "gateway_url": "https://example.invalid/backend",
                             "active_deployment": {"oauth_flag": "true", "candidate_sha": "a" * 40,
                                                   "images": {"gateway": "sha256:" + "b" * 64}}})
    runner = PublicCampaign(campaign_id="campaign-1", manifest_path=manifest,
                            accounts_path=accounts, results_path=work / "test-results.json",
                            budget_path=work / "e2e-budget.json", max_e2e_tests=0,
                            frontend_url=None, gateway_url=None, cert_file=None, key_file=None,
                            ca_file=None, news_file=work / "unused.txt", root=root)
    runner.results["lifecycle_alias"] = "INT-X"
    runner.request_admin_action("rotate", "INT-X", 1)

    class Response:
        def __init__(self, status, token=None):
            self.status_code = status
            self._token = token

        def json(self):
            return {"access_token": self._token}

    class Client:
        mode = "rotate"

        def post(self, _url, *, data):
            if self.mode == "rotate" and data["client_secret"] == "old":
                return Response(401)
            if self.mode == "suspend":
                return Response(401)
            return Response(200, "disposable.jwt.token")

        def get(self, _url, *, headers):
            return Response(403 if self.mode == "suspend" else 200)

    client = Client()
    for action, sequence in (("rotate", 1), ("suspend", 2), ("reactivate", 3)):
        request = work / "admin-request.json"
        write_private(work / "admin-response.json", {"schema": 1, "campaign_id": "campaign-1",
                      "environment": "kind", "action": action, "alias": "INT-X", "sequence": sequence,
                      "request_sha256": hashlib.sha256(request.read_bytes()).hexdigest(),
                      "status": "APPLIED", "client_secret": "new" if action == "rotate" else None,
                      "quota_status": "PASS" if action == "reactivate" else None})
        client.mode = action
        result = runner.resume_lifecycle(client)
        assert "disposable.jwt.token" not in (work / "test-results.json").read_text()
        if action != "reactivate":
            assert result["outcome"] == "WAITING_ADMIN"
    assert result["outcome"] == "PASS"
    assert not (work / "lifecycle-private.json").exists()


def test_edge_gate_accepts_api_auth_rejection_only_after_client_certificate():
    import httpx

    from scripts.security.s03_campaign_public import edge_passes

    blocked_edge = httpx.Response(403, text="blocked", headers={"content-type": "text/html"})
    rejected_api = httpx.Response(403, json={"detail": "Not authenticated"})
    assert edge_passes(blocked_edge, rejected_api)
    assert edge_passes(blocked_edge, httpx.Response(200))
    assert not edge_passes(blocked_edge, httpx.Response(403, text="blocked",
                                                       headers={"content-type": "text/html"}))
    assert not edge_passes(rejected_api, httpx.Response(200))


def test_public_test_stops_before_writes_and_admin_actions_after_login_failure(tmp_path, monkeypatch):
    import hashlib
    import httpx
    from pathlib import Path

    from scripts.security.s03_campaign_public import PublicCampaign, write_private

    root = Path(__file__).resolve().parents[2]
    work = tmp_path / "private"
    work.mkdir(mode=0o700)
    accounts = work / "accounts.json"
    write_private(accounts, {"schema": 1, "campaign_id": "campaign-1", "environment": "kind",
                             "gui": {}, "oauth": {"INT-X": {"client_id": "tnapi-test", "client_secret": "disposable"}}})
    manifest = work / "manifest.json"
    write_private(manifest, {"schema": 1, "campaign_id": "campaign-1", "environment": "kind",
                             "max_e2e_tests": 6, "accounts_sha256": hashlib.sha256(accounts.read_bytes()).hexdigest(),
                             "executor_sha256": hashlib.sha256((root / "scripts/security/run_s03_campaign.py").read_bytes()).hexdigest(),
                             "issuer_url": "https://example.invalid/auth/realms/test",
                             "frontend_url": "https://example.invalid/gui/", "gateway_url": "https://example.invalid/backend",
                             "active_deployment": {"oauth_flag": "true", "candidate_sha": "a" * 40,
                                                   "images": {"gateway": "sha256:" + "b" * 64}}})
    runner = PublicCampaign(campaign_id="campaign-1", manifest_path=manifest,
                            accounts_path=accounts, results_path=work / "test-results.json",
                            budget_path=work / "e2e-budget.json", max_e2e_tests=6,
                            frontend_url=None, gateway_url=None, cert_file=None, key_file=None,
                            ca_file=None, news_file=work / "unused.txt", root=root)
    monkeypatch.setattr(runner, "token", lambda _client, _alias: "disposable-token")
    monkeypatch.setattr(runner, "send_order", lambda *_args, **_kwargs: pytest.fail("order write attempted"))

    class Client:
        def __init__(self, **_kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            pass

        def get(self, url, **_kwargs):
            return httpx.Response(404 if url.endswith("/admin/llm") else 401)

    monkeypatch.setattr(httpx, "Client", Client)
    result = runner.run()
    assert result["outcome"] == "NO-GO"
    assert any(row["id"] == "OAUTH-OWN-INT-X" and row["status"] == "BLOCKED"
               for row in result["checks"])
    assert not (work / "e2e-budget.json").exists()
    assert not (work / "admin-request.json").exists()


def test_public_test_stops_after_accepted_order_without_assertions(tmp_path, monkeypatch):
    import hashlib
    import httpx
    from pathlib import Path

    from scripts.security.s03_campaign_public import PublicCampaign, write_private

    root = Path(__file__).resolve().parents[2]
    work = tmp_path / "private"
    work.mkdir(mode=0o700)
    accounts = work / "accounts.json"
    write_private(accounts, {"schema": 1, "campaign_id": "campaign-1", "environment": "kind",
                             "gui": {}, "oauth": {alias: {"client_id": alias, "client_secret": "disposable"}
                                                 for alias in ("INT-A", "INT-B")}})
    manifest = work / "manifest.json"
    write_private(manifest, {"schema": 1, "campaign_id": "campaign-1", "environment": "kind",
                             "max_e2e_tests": 6, "accounts_sha256": hashlib.sha256(accounts.read_bytes()).hexdigest(),
                             "executor_sha256": hashlib.sha256((root / "scripts/security/run_s03_campaign.py").read_bytes()).hexdigest(),
                             "issuer_url": "https://example.invalid/auth/realms/test",
                             "frontend_url": "https://example.invalid/gui/", "gateway_url": "https://example.invalid/backend",
                             "active_deployment": {"oauth_flag": "true", "candidate_sha": "a" * 40,
                                                   "images": {"gateway": "sha256:" + "b" * 64}}})
    runner = PublicCampaign(campaign_id="campaign-1", manifest_path=manifest,
                            accounts_path=accounts, results_path=work / "test-results.json",
                            budget_path=work / "e2e-budget.json", max_e2e_tests=6,
                            frontend_url=None, gateway_url=None, cert_file=None, key_file=None,
                            ca_file=None, news_file=root / "tests/data/frontend-e2e/resources/cases/light-news.txt",
                            root=root)
    monkeypatch.setattr(runner, "token", lambda _client, _alias: "disposable-token")
    writes = []
    monkeypatch.setattr(runner, "send_order", lambda _client, *, alias, **_kwargs:
                        (writes.append(alias) or (202, "order-1")))

    class Client:
        def __init__(self, **_kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            pass

        def get(self, url, **_kwargs):
            if url.endswith("/orders/order-1"):
                return httpx.Response(200, json={"status": "ASSERTIONS_NOT_AVAILABLE",
                                                 "assertions": [], "assertions_error": {"attempts": 3}})
            return httpx.Response(404 if url.endswith("/admin/llm") else 200)

    monkeypatch.setattr(httpx, "Client", Client)
    result = runner.run()
    assert result["outcome"] == "NO-GO"
    assert writes == ["INT-A"]
    assert any(row["id"] == "ASSERTIONS-INT-A" and row["status"] == "FAIL"
               for row in result["checks"])
    assert not (work / "admin-request.json").exists()


def test_admin_action_does_not_repeat_an_uncertain_transition(tmp_path, monkeypatch):
    import json
    from argparse import Namespace

    from scripts.security import run_s03_campaign as campaign

    work = tmp_path / "private"
    work.mkdir(mode=0o700)
    state = work / "admin-state.json"
    campaign.write_json(state, {"schema": 1, "campaign": "campaign-1", "environment": "kind",
                                "context": "kind-trust-news", "phase": "active",
                                "integrations": {"INT-X": {"integration_id": "test-integration", "confirmed": True}}})
    request = work / "admin-request.json"
    campaign.write_json(request, {"schema": 1, "campaign_id": "campaign-1", "environment": "kind",
                                  "action": "rotate", "alias": "INT-X", "sequence": 1})
    args = Namespace(campaign="campaign-1", environment="kind", context="kind-trust-news",
                     admin_state_file=state, admin_request_file=request,
                     admin_response_file=work / "admin-response.json", state_dir=work)
    monkeypatch.setattr(campaign, "load_admin_access", lambda: None)
    monkeypatch.setattr(campaign.Campaign, "preflight", lambda self: None)
    calls = []

    def interrupted(*_args, **_kwargs):
        calls.append("called")
        raise RuntimeError("interrupted")

    monkeypatch.setattr(campaign, "provision", interrupted)
    with pytest.raises(RuntimeError, match="interrupted"):
        campaign.admin_action_phase(args)
    assert json.loads(state.read_text())["action_journal"]["1"]["status"] == "started"
    with pytest.raises(RuntimeError, match="outcome is uncertain"):
        campaign.admin_action_phase(args)
    assert calls == ["called"]


def test_admin_rotation_response_is_private_and_idempotent(tmp_path, monkeypatch):
    import json
    from argparse import Namespace

    from scripts.security import run_s03_campaign as campaign

    work = tmp_path / "private"
    work.mkdir(mode=0o700)
    state = work / "admin-state.json"
    campaign.write_json(state, {"schema": 1, "campaign": "campaign-1", "environment": "kind",
                                "context": "kind-trust-news", "phase": "active",
                                "integrations": {"INT-X": {"integration_id": "test-integration", "confirmed": True}}})
    request = work / "admin-request.json"
    campaign.write_json(request, {"schema": 1, "campaign_id": "campaign-1", "environment": "kind",
                                  "action": "rotate", "alias": "INT-X", "sequence": 1})
    credentials = tmp_path / "secrets/clients"
    credentials.mkdir(parents=True, mode=0o700)
    secret_path = credentials / "api-test-integration.json"
    campaign.write_json(secret_path, {"client_secret": "rotated-disposable-secret"})
    args = Namespace(campaign="campaign-1", environment="kind", context="kind-trust-news",
                     admin_state_file=state, admin_request_file=request,
                     admin_response_file=work / "admin-response.json", state_dir=work)
    monkeypatch.setattr(campaign, "ROOT", tmp_path)
    monkeypatch.setattr(campaign, "load_admin_access", lambda: None)
    monkeypatch.setattr(campaign.Campaign, "preflight", lambda self: None)
    calls = []
    monkeypatch.setattr(campaign, "provision", lambda *_args, **_kwargs: calls.append("rotated"))
    campaign.admin_action_phase(args)
    campaign.admin_action_phase(args)
    response = json.loads(args.admin_response_file.read_text())
    assert response["client_secret"] == "rotated-disposable-secret"
    assert args.admin_response_file.stat().st_mode & 0o077 == 0
    assert calls == ["rotated"]


def test_verify_on_marks_manifest_ready_only_after_runtime_match(tmp_path, monkeypatch):
    import json
    from argparse import Namespace

    from scripts.security import run_s03_campaign as campaign

    work = tmp_path / "private"
    work.mkdir(mode=0o700)
    state = work / "admin-state.json"
    manifest = work / "manifest.json"
    evidence_file = work / "deployment-on.json"
    campaign.write_json(state, {"schema": 1, "campaign": "campaign-1", "environment": "kind",
                                "context": "kind-trust-news", "phase": "prepared"})
    campaign.write_json(manifest, {"schema": 1, "campaign_id": "campaign-1", "environment": "kind"})
    evidence = {"schema": 1, "environment": "kind", "candidate_sha": "a" * 40,
                "deployment_id": "local-build", "images": {name: "sha256:" + "b" * 64
                for name in campaign.REQUIRED_IMAGES.values()}}
    campaign.write_json(evidence_file, evidence)
    args = Namespace(campaign="campaign-1", environment="kind", context="kind-trust-news",
                     admin_state_file=state, manifest_file=manifest,
                     deployment_evidence_file=evidence_file, state_dir=work)
    monkeypatch.setattr(campaign, "load_admin_access", lambda: None)

    def failed_runtime(*_args):
        raise RuntimeError("flag differs")

    monkeypatch.setattr(campaign, "verify_runtime_deployment", failed_runtime)
    with pytest.raises(RuntimeError, match="flag differs"):
        campaign.verify_deployment_phase(args, expected_flag="true")
    assert "active_deployment" not in json.loads(manifest.read_text())
    monkeypatch.setattr(campaign, "verify_runtime_deployment", lambda _ctx, flag, row: {
        "candidate_sha": row["candidate_sha"], "deployment_id": row["deployment_id"],
        "images": row["images"], "oauth_flag": flag, "verified_at": "2026-12-06T00:00:00Z"})
    campaign.verify_deployment_phase(args, expected_flag="true")
    assert json.loads(manifest.read_text())["active_deployment"]["oauth_flag"] == "true"
    assert json.loads(state.read_text())["phase"] == "active"


def test_verify_off_closes_only_automated_phases(tmp_path, monkeypatch):
    import json
    from argparse import Namespace

    from scripts.security import run_s03_campaign as campaign

    work = tmp_path / "private"
    work.mkdir(mode=0o700)
    state = work / "admin-state.json"
    evidence_file = work / "deployment-off.json"
    campaign.write_json(state, {"schema": 1, "campaign": "campaign-1", "environment": "kind",
                                "context": "kind-trust-news", "phase": "clean", "orgs": {"A": "org"}})
    campaign.write_json(work / "cleanup-results.json", {"campaign_id": "campaign-1", "status": "PASS"})
    campaign.write_json(work / "test-results.json", {"campaign_id": "campaign-1",
                                                   "environment": "kind", "outcome": "PASS", "budget_reserved": 0})
    evidence = {"schema": 1, "environment": "kind", "candidate_sha": "a" * 40,
                "deployment_id": "local-off", "images": {name: "sha256:" + "b" * 64
                for name in campaign.REQUIRED_IMAGES.values()}}
    campaign.write_json(evidence_file, evidence)
    args = Namespace(campaign="campaign-1", environment="kind", context="kind-trust-news",
                     admin_state_file=state, accounts_file=work / "accounts.json",
                     test_results_file=work / "test-results.json", max_e2e_tests=0,
                     deployment_evidence_file=evidence_file, state_dir=work)
    monkeypatch.setattr(campaign, "load_admin_access", lambda: None)
    monkeypatch.setattr(campaign, "verify_runtime_deployment", lambda _ctx, flag, row: {
        "candidate_sha": row["candidate_sha"], "deployment_id": row["deployment_id"],
        "images": row["images"], "oauth_flag": flag, "verified_at": "2026-12-06T00:00:00Z"})
    campaign.verify_deployment_phase(args, expected_flag="false")
    report = json.loads((work / "final-report.json").read_text())
    assert report["outcome"] == "PASS"
    assert report["security_decision"] == "PENDING_EXTERNAL_GATES"
