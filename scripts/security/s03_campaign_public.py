"""Public-only S03 checks. This module has no Kubernetes or admin imports."""

from __future__ import annotations

import json
import hashlib
import os
import subprocess
import time
from contextlib import ExitStack
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from scripts.security.s03_campaign_budget import load_budget, reserve, save_budget
from scripts.security.s03_mtls_browser_proxy import BrowserBridge

ASSERTIONS_TIMEOUT_SECONDS = 600
ASSERTIONS_POLL_SECONDS = 3
FAILED_ORDER_STATUSES = {"ASSERTIONS_NOT_AVAILABLE", "NO_VALIDATORS_AVAILABLE", "QUOTA_EXCEEDED",
                         "BLOCKCHAIN_ERROR", "FAILED", "ERROR"}
COMPLETED_ORDER_STATUSES = {"VALIDATED", "VALIDATED_WITH_ERRORS", "VALIDATED_AUTOMATICALLY"}


def utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def check_private(path: Path) -> None:
    if path.is_symlink() or not path.is_file() or path.stat().st_mode & 0o077:
        raise ValueError(f"Private campaign input is missing or has broad permissions: {path.name}")


def write_private(path: Path, value: dict) -> None:
    from scripts.security.s03_campaign_budget import save_budget

    save_budget(path, value)


def edge_passes(without_cert, with_cert) -> bool:
    def api_rejection(response) -> bool:
        if not response.headers.get("content-type", "").lower().startswith("application/json"):
            return False
        try:
            body = response.json()
            return isinstance(body, dict) and "detail" in body
        except ValueError:
            return False

    if without_cert.status_code != 403 or api_rejection(without_cert):
        return False
    return with_cert.status_code in (200, 302, 401) or (with_cert.status_code == 403
                                                      and api_rejection(with_cert))


class PublicCampaign:
    def __init__(self, *, campaign_id: str, manifest_path: Path, accounts_path: Path,
                 results_path: Path, budget_path: Path, max_e2e_tests: int,
                 frontend_url: str | None, gateway_url: str | None,
                 cert_file: Path | None, key_file: Path | None, ca_file: Path | None,
                 news_file: Path, root: Path, resume: bool = False,
                 evaluation_levels: list[str] | None = None):
        check_private(manifest_path)
        check_private(accounts_path)
        self.manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.accounts = json.loads(accounts_path.read_text(encoding="utf-8"))
        if (self.manifest.get("schema") != 1 or self.accounts.get("schema") != 1
                or self.manifest.get("campaign_id") != campaign_id
                or self.accounts.get("campaign_id") != campaign_id
                or self.manifest.get("environment") != self.accounts.get("environment")):
            raise ValueError("Campaign exchange files are incompatible")
        account_hash = hashlib.sha256(accounts_path.read_bytes()).hexdigest()
        if self.manifest.get("accounts_sha256") != account_hash:
            raise ValueError("Accounts file does not match PREPARE manifest")
        if max_e2e_tests > self.manifest.get("max_e2e_tests", -1):
            raise ValueError("TEST cannot raise PREPARE's E2E limit")
        deployment = self.manifest.get("active_deployment") or {}
        executor = root / "scripts/security/run_s03_campaign.py"
        if (deployment.get("oauth_flag") != "true"
                or not deployment.get("candidate_sha") or not deployment.get("images")
                or self.manifest.get("executor_sha256") != hashlib.sha256(executor.read_bytes()).hexdigest()):
            raise ValueError("TEST requires verified ON deployment and matching executor")
        self.id = campaign_id
        self.results_path = results_path
        self.budget_path = budget_path
        self.budget = load_budget(budget_path, campaign_id, max_e2e_tests)
        self.root = root
        self.news_file = news_file
        self.evaluation_levels = list(evaluation_levels or [])
        if (len(self.evaluation_levels) != len(set(self.evaluation_levels))
                or any(level not in {"OFF", "SUMMARY", "FULL"} for level in self.evaluation_levels)):
            raise ValueError("Evaluation levels must be unique values from OFF, SUMMARY and FULL")
        self.frontend_url = frontend_url or self.manifest["frontend_url"]
        self.gateway_url = gateway_url or self.manifest["gateway_url"]
        self.issuer = self.manifest["issuer_url"]
        self.cert = (cert_file, key_file) if cert_file and key_file else None
        if self.manifest["environment"] == "hetzner" and not self.cert:
            raise ValueError("Hetzner TEST requires the local mTLS certificate and key")
        if self.cert:
            check_private(cert_file)
            check_private(key_file)
        # Local kind ingress may use a self-signed certificate. Limit the
        # trust bypass to kind; Hetzner continues to use explicit/system CA.
        self.verify = False if self.manifest["environment"] == "kind" else (str(ca_file) if ca_file else True)
        if ca_file:
            check_private(ca_file)
        if results_path.exists():
            if not resume:
                raise ValueError("TEST results already exist; use --resume after inspecting the journal")
            check_private(results_path)
            self.results = json.loads(results_path.read_text(encoding="utf-8"))
            if self.results.get("campaign_id") != campaign_id or self.results.get("schema") != 1:
                raise ValueError("Results belong to a different campaign")
        else:
            self.results = {"schema": 1, "campaign_id": campaign_id,
                            "environment": self.manifest["environment"], "started_at": utc(),
                            "accounts_sha256": account_hash,
                            "checks": [], "orders": {}, "extra_orders": [], "attempts": [],
                            "outcome": "NOT RUN"}
        self.results["max_e2e_tests"] = self.budget["limit"]
        self.results["budget_reserved"] = len(self.budget["reservations"])

    def record(self, case: str, status: str, detail: str, *, order_id: str | None = None) -> None:
        row = {"id": case, "status": status, "utc": utc(), "detail": detail}
        if order_id:
            row["order_id"] = order_id
        self.results["checks"].append(row)
        self.results["budget_reserved"] = len(self.budget["reservations"])
        write_private(self.results_path, self.results)

    def completed(self, case: str) -> bool:
        return any(row["id"] == case for row in self.results["checks"])

    def ambiguous(self, case: str) -> bool:
        return any(row["case_id"] == case for row in self.budget["reservations"])

    def request_admin_action(self, action: str, alias: str, sequence: int) -> dict:
        request = {"schema": 1, "campaign_id": self.id, "environment": self.manifest["environment"],
                   "action": action, "alias": alias, "sequence": sequence, "created_at": utc()}
        write_private(self.results_path.parent / "admin-request.json", request)
        self.results["lifecycle_stage"] = action
        self.results["lifecycle_sequence"] = sequence
        self.results["outcome"] = "WAITING_ADMIN"
        write_private(self.results_path, self.results)
        return self.results

    def resume_lifecycle(self, client) -> dict:
        stage = self.results["lifecycle_stage"]
        sequence = self.results["lifecycle_sequence"]
        alias = self.results["lifecycle_alias"]
        response_path = self.results_path.parent / "admin-response.json"
        request_path = self.results_path.parent / "admin-request.json"
        if not response_path.exists():
            return self.results
        check_private(response_path)
        check_private(request_path)
        response = json.loads(response_path.read_text(encoding="utf-8"))
        request_hash = hashlib.sha256(request_path.read_bytes()).hexdigest()
        if (response.get("schema") != 1 or response.get("campaign_id") != self.id
                or response.get("environment") != self.manifest["environment"]
                or response.get("action") != stage or response.get("alias") != alias
                or response.get("sequence") != sequence or response.get("request_sha256") != request_hash
                or response.get("status") != "APPLIED"):
            if response.get("sequence") == sequence - 1:
                return self.results
            raise RuntimeError("Administrative response does not match pending TEST checkpoint")
        private_path = self.results_path.parent / "lifecycle-private.json"
        if private_path.exists():
            check_private(private_path)
            private_state = json.loads(private_path.read_text(encoding="utf-8"))
        else:
            private_state = {}
        account = self.accounts["oauth"][alias]
        if stage == "rotate":
            old = client.post(f"{self.issuer.rstrip('/')}/protocol/openid-connect/token",
                              data={"grant_type": "client_credentials", "client_id": account["client_id"],
                                    "client_secret": account["client_secret"]})
            new_secret = response.get("client_secret")
            if not isinstance(new_secret, str) or not new_secret:
                raise RuntimeError("Rotation response has no new disposable credential")
            private_state["client_secret"] = new_secret
            write_private(private_path, private_state)
            new = client.post(f"{self.issuer.rstrip('/')}/protocol/openid-connect/token",
                              data={"grant_type": "client_credentials", "client_id": account["client_id"],
                                    "client_secret": new_secret})
            self.record("LIFE-ROTATE", "PASS" if old.status_code in (400, 401) and new.status_code == 200
                        else "FAIL", f"old={old.status_code} new={new.status_code}")
            if new.status_code != 200:
                raise RuntimeError("Rotated credential was not accepted")
            private_state["preissued_token"] = new.json()["access_token"]
            write_private(private_path, private_state)
            next_action = "suspend"
        elif stage == "suspend":
            prior = client.get(self.gateway_url + "/orders/list",
                               headers={"Authorization": f"Bearer {private_state['preissued_token']}"})
            new = client.post(f"{self.issuer.rstrip('/')}/protocol/openid-connect/token",
                              data={"grant_type": "client_credentials", "client_id": account["client_id"],
                                    "client_secret": private_state["client_secret"]})
            self.record("LIFE-SUSPEND-JWT", "PASS" if prior.status_code == 403 else "FAIL",
                        f"preissued status={prior.status_code}")
            self.record("LIFE-SUSPEND-NEW", "PASS" if new.status_code in (400, 401) else "FAIL",
                        f"new token status={new.status_code}")
            next_action = "reactivate"
        elif stage == "reactivate":
            new = client.post(f"{self.issuer.rstrip('/')}/protocol/openid-connect/token",
                              data={"grant_type": "client_credentials", "client_id": account["client_id"],
                                    "client_secret": private_state["client_secret"]})
            listing = client.get(self.gateway_url + "/orders/list",
                                 headers={"Authorization": f"Bearer {new.json()['access_token']}"}) if new.status_code == 200 else None
            self.record("LIFE-REACTIVATE", "PASS" if new.status_code == 200
                        and listing is not None and listing.status_code == 200 else "FAIL",
                        f"new token status={new.status_code} list={listing.status_code if listing else 'none'}")
            if response.get("quota_status") in ("PASS", "FAILED"):
                self.record("QUOTA-ADMIN-SNAPSHOT", response["quota_status"],
                            "Administrative counters compared with identified campaign orders")
            else:
                self.record("QUOTA-ADMIN-SNAPSHOT", "BLOCKED", "Administrative quota snapshot missing")
            self.results.pop("lifecycle_stage", None)
            self.results.pop("lifecycle_sequence", None)
            self.results["finished_at"] = utc()
            self.results["outcome"] = "PASS" if all(row["status"] == "PASS" for row in self.results["checks"]) else "NO-GO"
            write_private(self.results_path, self.results)
            response_path.unlink()
            private_path.unlink(missing_ok=True)
            request_path.unlink()
            return self.results
        else:
            raise RuntimeError("Unknown lifecycle checkpoint")
        result = self.request_admin_action(next_action, alias, sequence + 1)
        response_path.unlink()
        return result

    def token(self, client, alias: str) -> str:
        account = self.accounts["oauth"][alias]
        response = client.post(f"{self.issuer.rstrip('/')}/protocol/openid-connect/token",
                               data={"grant_type": "client_credentials",
                                     "client_id": account["client_id"],
                                     "client_secret": account["client_secret"]})
        if response.status_code != 200:
            raise RuntimeError(f"Token request failed for {alias}: HTTP {response.status_code}")
        return response.json()["access_token"]

    def send_order(self, client, *, alias: str, token: str, case_id: str,
                   text: str, request_id: str | None = None,
                   evaluation_level: str | None = None) -> tuple[int, str | None] | None:
        if self.ambiguous(case_id):
            self.record(case_id, "BLOCKED", "AMBIGUOUS_E2E_REQUEST; reconcile in CLEANUP")
            return None
        attempt = reserve(self.budget_path, self.budget, case_id)
        if attempt is None:
            self.record(case_id, "SKIPPED", "E2E_BUDGET_EXHAUSTED")
            return None
        if request_id:
            attempt["request_id"] = request_id
            save_budget(self.budget_path, self.budget)
        self.results["attempts"].append({"case_id": case_id,
                                         "request_id": attempt["request_id"]})
        write_private(self.results_path, self.results)
        body = {"text": text, "validation_mode": "LIGHT"}
        if evaluation_level and evaluation_level != "OFF":
            body["evaluation"] = {"schema_version": "evaluation-context-v1",
                                  "level": evaluation_level, "cache_mode": "WARM"}
        response = client.post(self.gateway_url + "/orders/publishNew",
                               headers={"Authorization": f"Bearer {token}",
                                        "Idempotency-Key": attempt["request_id"]}, json=body)
        attempt["result"] = f"http-{response.status_code}"
        save_budget(self.budget_path, self.budget)
        order_id = response.json().get("order_id") if response.status_code == 202 else None
        return response.status_code, order_id

    def run_evaluation_levels(self, client, alias: str, token: str, text: str) -> bool:
        """Publish the requested levels through the same bounded OAuth campaign."""
        if not self.evaluation_levels:
            return True
        capabilities = client.get(self.gateway_url + "/capabilities",
                                  headers={"Authorization": f"Bearer {token}"})
        supported = set((capabilities.json().get("evaluation") or {}).get("levels", [])) \
            if capabilities.status_code == 200 else set()
        if not set(self.evaluation_levels) <= supported:
            self.record("EVALUATION-LEVELS", "BLOCKED", "Requested levels not advertised by Gateway")
            return False
        for index, level in enumerate(self.evaluation_levels):
            case = f"OAUTH-OWN-{alias}" if index == 0 else f"EVALUATION-{level}-AUTHORIZED-{alias}"
            if self.completed(case):
                continue
            result = self.send_order(client, alias=alias, token=token, case_id=case,
                                     text=text, evaluation_level=level)
            if result is None:
                return False
            status, order_id = result
            if status != 202 or not order_id:
                self.record(case, "FAIL", f"create status={status}")
                return False
            if alias not in self.results["orders"]:
                self.results["orders"][alias] = order_id
            elif order_id != self.results["orders"][alias]:
                self.results["extra_orders"].append({"alias": alias, "order_id": order_id})
            write_private(self.results_path, self.results)
            generated = self.wait_for_assertions(client, alias=alias, token=token, order_id=order_id)
            terminal = generated and self.wait_for_terminal_order(
                client, alias=alias, token=token, order_id=order_id)
            # The public order view carries functional results and the effective
            # policy. Full trace export is intentionally restricted to elevated
            # operators and is not required for this comparison.
            detail = client.get(self.gateway_url + f"/orders/{order_id}",
                                headers={"Authorization": f"Bearer {token}"})
            if detail.status_code != 200:
                self.record(case, "FAIL", f"detail status={detail.status_code}", order_id=order_id)
                return False
            order = detail.json()
            assertions = order.get("assertions") or []
            validation_map = order.get("validations") or {}
            validation_count = sum(len(rows) for rows in validation_map.values()
                                   if isinstance(rows, dict))
            observed_level = (order.get("evaluation") or {}).get("level", "OFF")
            functional = {"status": order.get("status"), "assertion_count": len(assertions),
                          "validation_count": validation_count,
                          "validators_pending": order.get("validators_pending", 0),
                          "assertions_error": bool(order.get("assertions_error"))}
            self.results.setdefault("level_results", []).append({
                "level": level, "order_id": order_id, "functional": functional,
                "evaluation_acknowledged": observed_level == level,
                "api_order_response_bytes": len(detail.content),
            })
            ok = terminal and observed_level == level
            self.record(case, "PASS" if ok else "FAIL",
                        f"level={level} status={functional['status']} assertions={len(assertions)} "
                        f"validations={validation_count} api_bytes={len(detail.content)}",
                        order_id=order_id)
            if not ok:
                return False
        return True

    def wait_for_assertions(self, client, *, alias: str, token: str, order_id: str) -> bool:
        """Follow an accepted order until assertions appear or generation fails."""
        deadline = time.monotonic() + ASSERTIONS_TIMEOUT_SECONDS
        while True:
            response = client.get(self.gateway_url + f"/orders/{order_id}",
                                  headers={"Authorization": f"Bearer {token}"})
            if response.status_code != 200:
                self.record(f"ASSERTIONS-{alias}", "FAIL", f"detail status={response.status_code}")
                return False
            order = response.json()
            status = str(order.get("status") or "UNKNOWN").upper()
            assertions = order.get("assertions")
            count = len(assertions) if isinstance(assertions, list) else 0
            if status in FAILED_ORDER_STATUSES or order.get("assertions_error"):
                self.record(f"ASSERTIONS-{alias}", "FAIL", f"order status={status} count={count}")
                return False
            if count:
                self.record(f"ASSERTIONS-{alias}", "PASS", f"order status={status} count={count}")
                return True
            if status in COMPLETED_ORDER_STATUSES or time.monotonic() >= deadline:
                self.record(f"ASSERTIONS-{alias}", "FAIL", f"order status={status} count=0 or timeout")
                return False
            time.sleep(ASSERTIONS_POLL_SECONDS)

    def wait_for_terminal_order(self, client, *, alias: str, token: str, order_id: str) -> bool:
        """Keep the E2E comparison open through final validation and consensus."""
        deadline = time.monotonic() + ASSERTIONS_TIMEOUT_SECONDS
        while time.monotonic() < deadline:
            response = client.get(self.gateway_url + f"/orders/{order_id}",
                                  headers={"Authorization": f"Bearer {token}"})
            if response.status_code != 200:
                self.record(f"TERMINAL-{alias}", "FAIL", f"detail status={response.status_code}",
                            order_id=order_id)
                return False
            status = str(response.json().get("status") or "UNKNOWN").upper()
            if status in COMPLETED_ORDER_STATUSES:
                return True
            if status in FAILED_ORDER_STATUSES:
                self.record(f"TERMINAL-{alias}", "FAIL", f"order status={status}", order_id=order_id)
                return False
            time.sleep(ASSERTIONS_POLL_SECONDS)
        self.record(f"TERMINAL-{alias}", "FAIL", "terminal status timeout", order_id=order_id)
        return False

    def run_browser(self, alias: str, *, login_only: bool, forbidden: list[str], proxy: str | None,
                    reservation: dict | None = None) -> dict:
        account = self.accounts["gui"][alias]
        artifacts = self.results_path.parent / "evidence" / f"{alias.lower()}-{'read' if login_only else 'write'}"
        if artifacts.exists() and any(artifacts.iterdir()):
            raise RuntimeError("Browser artifact directory already exists; refusing ambiguous replay")
        artifacts.mkdir(mode=0o700, parents=True, exist_ok=True)
        env = os.environ.copy()
        env.update({"ASSERMETRY_USERNAME": account["username"],
                    "ASSERMETRY_PASSWORD": account["password"],
                    "ASSERMETRY_URL": self.frontend_url,
                    "ASSERMETRY_CASE_FILE": str(self.root / "tests/data/frontend-e2e/resources/cases/light.json"),
                    "ASSERMETRY_ARTIFACTS_DIR": str(artifacts),
                    "ASSERMETRY_RUN_ID": f"{self.id}-{alias.lower()}",
                    "ASSERMETRY_FORBIDDEN_ORDER_IDS": json.dumps(forbidden),
                    "ASSERMETRY_LOGIN_ONLY": "true" if login_only else "false",
                    "ASSERMETRY_SECURITY_MODE": "true"})
        if proxy:
            env["ASSERMETRY_PROXY_URL"] = proxy
        process = subprocess.run(["node", str(self.root / "tests/frontend/e2e/ui-smoke-test.js")],
                                 cwd=self.root, env=env, capture_output=True, timeout=420, check=False)
        report_path = artifacts / "report.json"
        if not report_path.is_file():
            raise RuntimeError(f"Browser produced no report for {alias}; exit={process.returncode}")
        report = json.loads(report_path.read_text(encoding="utf-8"))
        self.record(f"GUI-LOGIN-{alias}", "PASS" if process.returncode == 0
                    and report.get("status") == "PASS" else "FAIL", "Browser OIDC session")
        orders = report.get("createdResources", {}).get("orderIds", [])
        if reservation is not None:
            reservation["result"] = "observed-order" if orders else "unknown"
            save_budget(self.budget_path, self.budget)
        if orders:
            self.results["orders"][alias] = orders[0]
            self.record(f"GUI-OWN-{alias}", "PASS" if process.returncode == 0
                        and report.get("status") == "PASS" else "FAIL",
                        "Browser own-order flow", order_id=orders[0])
        elif not login_only:
            self.record(f"GUI-OWN-{alias}", "FAIL", "Browser created no identifiable order")
        return report

    def run(self) -> dict:
        import httpx

        if self.results.get("finished_at"):
            raise ValueError("TEST already finished; resume is for interrupted executions")
        with ExitStack() as stack:
            client = stack.enter_context(httpx.Client(timeout=35, verify=self.verify, cert=self.cert))
            if self.results.get("lifecycle_stage"):
                return self.resume_lifecycle(client)
            proxy = None
            if self.manifest["environment"] == "hetzner":
                if self.accounts["gui"]:
                    host = urlsplit(self.frontend_url).hostname
                    bridge = BrowserBridge(host=host, cert=self.cert[0], key=self.cert[1],
                                           private_dir=self.results_path.parent)
                    stack.callback(bridge.close)
                    proxy = bridge.url
                for path in ("/gui/", "/backend/orders/list"):
                    origin = f"{urlsplit(self.frontend_url).scheme}://{urlsplit(self.frontend_url).netloc}"
                    without = httpx.get(origin + path, verify=self.verify, follow_redirects=False)
                    with_cert = client.get(origin + path, follow_redirects=False)
                    self.record(f"EDGE-{path}", "PASS" if edge_passes(without, with_cert) else "FAIL",
                                f"without={without.status_code} with={with_cert.status_code}")
            if self.evaluation_levels:
                if not self.accounts["oauth"]:
                    raise ValueError("Evaluation-level comparison requires a disposable OAuth identity")
                alias = next(iter(self.accounts["oauth"]))
                token = self.token(client, alias)
                if not self.run_evaluation_levels(
                        client, alias, token, self.news_file.read_text(encoding="utf-8").strip()):
                    self.results["finished_at"] = utc()
                    self.results["outcome"] = "NO-GO"
                    write_private(self.results_path, self.results)
                    return self.results
            for alias in self.accounts["oauth"]:
                if self.completed(f"OAUTH-OWN-{alias}"):
                    continue
                token = self.token(client, alias)
                headers = {"Authorization": f"Bearer {token}"}
                listing = client.get(self.gateway_url + "/orders/list", headers=headers)
                self.record(f"OAUTH-LOGIN-{alias}", "PASS" if listing.status_code == 200 else "FAIL",
                            f"list status={listing.status_code}")
                admin = client.get(self.gateway_url + "/admin/llm", headers=headers)
                self.record(f"ADMIN-DENY-{alias}", "PASS" if admin.status_code in (401, 403, 404) else "FAIL",
                            f"status={admin.status_code}")
                if listing.status_code != 200:
                    self.record(f"OAUTH-OWN-{alias}", "BLOCKED", "Authenticated listing failed before write")
                    continue
                result = self.send_order(client, alias=alias, token=token,
                                         case_id=f"OAUTH-OWN-{alias}",
                                         text=self.news_file.read_text(encoding="utf-8").strip())
                if result is None:
                    continue
                status, order_id = result
                if order_id:
                    self.results["orders"][alias] = order_id
                created = status == 202 and bool(order_id)
                self.record(f"OAUTH-OWN-{alias}", "PASS" if created else "FAIL",
                            f"create status={status}", order_id=order_id)
                if not created or not self.wait_for_assertions(client, alias=alias, token=token,
                                                               order_id=order_id):
                    self.results["finished_at"] = utc()
                    self.results["outcome"] = "NO-GO"
                    write_private(self.results_path, self.results)
                    return self.results
            missing = client.get(self.gateway_url + "/orders/list")
            self.record("OAUTH-MISSING-TOKEN", "PASS" if missing.status_code in (401, 403) else "FAIL",
                        f"status={missing.status_code}")
            invalid = client.get(self.gateway_url + "/orders/list",
                                 headers={"Authorization": "Bearer invalid.invalid.invalid"})
            self.record("OAUTH-INVALID-TOKEN", "PASS" if invalid.status_code in (401, 403) else "FAIL",
                        f"status={invalid.status_code}")
            oauth_aliases = list(self.accounts["oauth"])
            if len(oauth_aliases) >= 2:
                first = self.accounts["oauth"][oauth_aliases[0]]
                second = self.accounts["oauth"][oauth_aliases[1]]
                swapped = client.post(f"{self.issuer.rstrip('/')}/protocol/openid-connect/token",
                                      data={"grant_type": "client_credentials",
                                            "client_id": first["client_id"],
                                            "client_secret": second["client_secret"]})
                self.record("OAUTH-SWAPPED-SECRET", "PASS" if swapped.status_code in (400, 401) else "FAIL",
                            f"status={swapped.status_code}")
            for alias in self.accounts["oauth"]:
                token = self.token(client, alias)
                denied = client.get(self.gateway_url + "/orders/list?view_all=true",
                                    headers={"Authorization": f"Bearer {token}"})
                self.record(f"READ-ALL-DENY-{alias}", "PASS" if denied.status_code == 403 else "FAIL",
                            f"status={denied.status_code}")
            for alias in self.accounts["gui"]:
                if self.completed(f"GUI-OWN-{alias}"):
                    continue
                if self.ambiguous(f"GUI-OWN-{alias}"):
                    self.record(f"GUI-OWN-{alias}", "BLOCKED", "AMBIGUOUS_E2E_REQUEST; reconcile in CLEANUP")
                    continue
                attempt = reserve(self.budget_path, self.budget, f"GUI-OWN-{alias}")
                if attempt is None:
                    self.record(f"GUI-OWN-{alias}", "SKIPPED", "E2E_BUDGET_EXHAUSTED")
                else:
                    self.run_browser(alias, login_only=False, forbidden=[], proxy=proxy, reservation=attempt)
            if self.accounts["oauth"]:
                first_alias = next(iter(self.accounts["oauth"]))
                first_order = self.results["orders"].get(first_alias)
                initial = next((row for row in self.results["attempts"]
                                if row["case_id"] == f"OAUTH-OWN-{first_alias}"), None)
                if first_order and initial:
                    token = self.token(client, first_alias)
                    original_text = self.news_file.read_text(encoding="utf-8").strip()
                    scenarios = (("QUOTA-REPLAY", original_text, initial["request_id"], 202),
                                 ("QUOTA-CONFLICT", original_text + " Alteración sintética.",
                                  initial["request_id"], 409),
                                 ("QUOTA-EXHAUST", original_text, None, 429))
                    for case, body, request_id, expected in scenarios:
                        if self.completed(case):
                            continue
                        result = self.send_order(client, alias=first_alias, token=token,
                                                 case_id=case, text=body, request_id=request_id)
                        if result is None:
                            continue
                        status, order_id = result
                        if order_id and order_id != first_order:
                            self.results["extra_orders"].append({"alias": first_alias,
                                                                  "order_id": order_id})
                        same = order_id == first_order if status == 202 else True
                        self.record(case, "PASS" if status == expected and same else "FAIL",
                                    f"status={status} same_original_order={same}")
                else:
                    for case in ("QUOTA-REPLAY", "QUOTA-CONFLICT", "QUOTA-EXHAUST"):
                        if not self.completed(case):
                            self.record(case, "SKIPPED", "NO_ORIGINAL_OAUTH_ORDER")
            for alias in self.accounts["gui"]:
                if self.completed(f"ISO-GUI-{alias}"):
                    continue
                forbidden = [order for owner, order in self.results["orders"].items() if owner != alias]
                report = self.run_browser(alias, login_only=True, forbidden=forbidden, proxy=proxy)
                self.record(f"ISO-GUI-{alias}",
                            ("PASS" if report.get("status") == "PASS" else "FAIL") if forbidden else "SKIPPED",
                            f"foreign orders checked={len(forbidden)}" if forbidden else "NO_FOREIGN_ORDER")
            for alias in self.accounts["oauth"]:
                token = self.token(client, alias)
                if not any(owner != alias for owner in self.results["orders"]):
                    self.record(f"ISO-{alias}", "SKIPPED", "NO_FOREIGN_ORDER")
                for owner, order in self.results["orders"].items():
                    if owner == alias:
                        continue
                    response = client.get(self.gateway_url + f"/orders/{order}",
                                          headers={"Authorization": f"Bearer {token}"})
                    self.record(f"ISO-{alias}-{owner}", "PASS" if response.status_code in (403, 404) else "FAIL",
                                f"status={response.status_code}")
            if any(row["status"] != "PASS" for row in self.results["checks"]):
                self.results["finished_at"] = utc()
                self.results["outcome"] = "NO-GO"
                write_private(self.results_path, self.results)
                return self.results
            if self.accounts["oauth"]:
                alias = next(iter(self.accounts["oauth"]))
                self.results["lifecycle_alias"] = alias
                return self.request_admin_action("rotate", alias, 1)
            for case in ("LIFE-ROTATE", "LIFE-SUSPEND-JWT", "LIFE-REACTIVATE", "QUOTA-ADMIN-SNAPSHOT"):
                self.record(case, "BLOCKED", "No disposable OAuth integration available")
            self.results["finished_at"] = utc()
            self.results["outcome"] = ("PASS" if all(row["status"] == "PASS" for row in self.results["checks"])
                                       else "NO-GO")
            write_private(self.results_path, self.results)
            return self.results
