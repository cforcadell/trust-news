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


def test_hetzner_prepare_plan_rejects_missing_deployment_command(tmp_path):
    from argparse import Namespace

    from scripts.security.run_s03_campaign import validate_phase_args

    args = Namespace(campaign="campaign-1", max_e2e_tests=0, phase="prepare",
                     environment="hetzner", context="default", apply=False,
                     activate_command_file=tmp_path / "oauth-on.json",
                     rollback_command_file=tmp_path / "oauth-off.json")
    with pytest.raises(RuntimeError, match="Deployment command file is missing: oauth-on.json"):
        validate_phase_args(args)


def test_hetzner_prepare_plan_checks_both_command_files(tmp_path):
    from argparse import Namespace

    from scripts.security.run_s03_campaign import validate_phase_args

    on = tmp_path / "oauth-on.json"
    off = tmp_path / "oauth-off.json"
    on.write_text('["approved-deploy", "on"]', encoding="utf-8")
    off.write_text('{"command": "off"}', encoding="utf-8")
    on.chmod(0o600)
    off.chmod(0o600)
    args = Namespace(campaign="campaign-1", max_e2e_tests=0, phase="prepare",
                     environment="hetzner", context="default", apply=False,
                     activate_command_file=on, rollback_command_file=off)
    with pytest.raises(RuntimeError, match="nonempty JSON argv array"):
        validate_phase_args(args)
    off.write_text('["approved-deploy", "off"]', encoding="utf-8")
    validate_phase_args(args)
