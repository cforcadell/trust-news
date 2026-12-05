#!/usr/bin/env python3
"""Run and clean a disposable S03 identity isolation campaign.

This is an operator-side engine. Provisioning is delegated to the reviewed S03
provisioners; the campaign journal contains only exact resources it created.
No live writes occur without --apply and an explicit per-run budget.
"""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
import re
import secrets
import socket
import stat
import subprocess
import sys
import time
import uuid
from contextlib import ExitStack
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

from scripts.security.migrate_s03_owners import (
    keycloak_admin_token, kubectl, mongo_uri, read_secret, start_port_forward,
)
from scripts.security.provision_s03_integration import MARKER
from scripts.security.reconcile_s03_keycloak import request as keycloak_request
from scripts.security.s03_mtls_browser_proxy import BrowserBridge

ROOT = Path(__file__).resolve().parents[2]
ALIASES = (("GUI-A1", "A"), ("GUI-A2", "A"), ("GUI-B1", "B"),
           ("INT-A1", "A"), ("INT-A2", "A"), ("INT-B1", "B"))
TERMINAL = {"VALIDATED", "VALIDATED_WITH_ERRORS", "VALIDATED_AUTOMATICALLY", "FAILED", "ERROR",
            "ASSERTIONS_NOT_AVAILABLE", "NO_VALIDATORS_AVAILABLE", "QUOTA_EXCEEDED"}
SAFE_NAME = re.compile(r"[a-z][a-z0-9-]{2,32}\Z")
PLAN_HASH = re.compile(r"plan_sha256=([0-9a-f]{64})")


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--environment", choices=("kind", "hetzner"), required=True)
    parser.add_argument("--context", required=True)
    parser.add_argument("--campaign", required=True, help="New unique lower-case campaign label")
    parser.add_argument("--state-dir", type=Path, required=True, help="Private 0700 directory outside Git")
    parser.add_argument("--report-dir", type=Path, required=True)
    parser.add_argument("--apply", action="store_true", help="Create, test and clean disposable resources")
    parser.add_argument("--confirm-plan", help="SHA-256 printed by a previous read-only campaign plan")
    parser.add_argument("--cleanup-only", action="store_true", help="Resume exact-ID cleanup only")
    parser.add_argument("--max-real-attempts", type=int, default=0,
                        help="Authorized ceiling of real generation attempts, at most 15")
    parser.add_argument("--max-mock-attempts", type=int, default=30)
    parser.add_argument("--provider-mode", choices=("mock", "real"), required=True)
    parser.add_argument("--max-cost-usd", type=float, default=0.0,
                        help="Authorized monetary campaign ceiling; required for real provider")
    parser.add_argument("--gateway-url", help="Gateway base URL; local port-forward used in kind if omitted")
    parser.add_argument("--frontend-url", help="Browser GUI URL, default https://localhost:7443/gui/ in kind")
    parser.add_argument("--news-file", type=Path, default=ROOT / "tests/data/frontend-e2e/resources/cases/light-news.txt")
    parser.add_argument("--cert-file", type=Path, help="Hetzner mTLS client certificate path")
    parser.add_argument("--key-file", type=Path, help="Hetzner mTLS private key path")
    parser.add_argument("--activate-command-file", type=Path,
                        help="Private JSON argv for approved versioned OAuth-on deployment")
    parser.add_argument("--rollback-command-file", type=Path,
                        help="Private JSON argv for approved versioned OAuth-off deployment")
    return parser.parse_args()


def private_dir(path: Path) -> None:
    if path.is_symlink():
        raise RuntimeError("Private state directory is a symlink")
    path.mkdir(parents=True, mode=0o700, exist_ok=True)
    info = path.stat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o700:
        raise RuntimeError("Private state directory must be owned by operator and mode 0700")


def private_file(path: Path) -> None:
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o600:
        raise RuntimeError("Private file must be owned by operator and mode 0600")


def write_json(path: Path, value: dict, mode: int = 0o600) -> None:
    temporary = path.with_name(f".{path.name}.{secrets.token_hex(8)}.tmp")
    fd = os.open(temporary, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_NOFOLLOW", 0), mode)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(value, handle, sort_keys=True, indent=2, default=str)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def run_command(argv: list[str], *, env: dict | None = None, timeout: int = 90,
                diagnostic_path: Path | None = None) -> str:
    result = subprocess.run(argv, cwd=ROOT, env=env, text=True, capture_output=True,
                            timeout=timeout, check=False)
    if result.returncode:
        if diagnostic_path is not None:
            write_json(diagnostic_path, {"stdout": result.stdout, "stderr": result.stderr,
                                         "exit_code": result.returncode})
        raise RuntimeError(f"Command failed: {Path(argv[0]).name} exit={result.returncode}; details suppressed")
    return result.stdout


def provision(context: str, module: str, arguments: list[str], *, diagnostic_path: Path | None = None) -> None:
    base = [sys.executable, "-m", f"scripts.security.{module}", "--context", context, *arguments]
    output = run_command(base, timeout=120, diagnostic_path=diagnostic_path)
    match = PLAN_HASH.search(output)
    if not match or ("READY" not in output and "state=NEW" not in output):
        raise RuntimeError(f"Provisioning plan blocked for {module}; details suppressed")
    run_command([*base, "--apply", "--confirm-context", context,
                 "--confirm-plan", match.group(1)], timeout=120, diagnostic_path=diagnostic_path)


def make_id(campaign: str, alias: str) -> str:
    return f"{campaign}-{alias.lower()}"


def keycloak_client(base_url: str, username: str, password: str):
    """Use the shared token helper and refresh an expired admin token once."""
    import httpx

    class RefreshingClient(httpx.Client):
        def request(self, method, url, **kwargs):
            response = super().request(method, url, **kwargs)
            if response.status_code == 401 and "/protocol/openid-connect/token" not in str(url):
                with httpx.Client(base_url=base_url, timeout=20) as auth_client:
                    token = keycloak_admin_token(auth_client, username, password)
                self.headers["Authorization"] = f"Bearer {token}"
                response = super().request(method, url, **kwargs)
            return response

    client = RefreshingClient(base_url=base_url, timeout=20)
    with httpx.Client(base_url=base_url, timeout=20) as auth_client:
        token = keycloak_admin_token(auth_client, username, password)
    client.headers["Authorization"] = f"Bearer {token}"
    return client


class Campaign:
    def __init__(self, args: argparse.Namespace):
        self.args = args
        self.state_path = args.state_dir / "journal.json"
        self.state: dict = {}
        self.report: dict = {"schema": 1, "campaign": args.campaign,
                             "environment": args.environment, "started_at": now(),
                             "checks": [], "outcome": "NO-GO"}
        self.stack = ExitStack()
        self.db = None
        self.kc = None
        self.kc_root = ""
        self.gateway = None
        self.gateway_url = ""
        self.issuer = ""
        self.browser_proxy_url = ""
        self.collection_names = {"orders": "orders", "events": "events", "validations": "validations"}

    def plan_hash(self) -> str:
        args = self.args
        payload = {"schema": 1, "environment": args.environment, "context": args.context,
                   "campaign": args.campaign, "provider_mode": args.provider_mode,
                   "max_real_attempts": args.max_real_attempts,
                   "max_mock_attempts": args.max_mock_attempts,
                   "max_cost_usd": args.max_cost_usd,
                   "frontend_url": args.frontend_url,
                   "gateway_url": args.gateway_url,
                   "cert_file": str(args.cert_file) if args.cert_file else None,
                   "identities": ALIASES,
                   "news_sha256": hashlib.sha256(args.news_file.read_bytes()).hexdigest()
                   if args.news_file.is_file() else None}
        return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()

    def save(self) -> None:
        write_json(self.state_path, self.state)

    def check(self, case: str, ok: bool, detail: str = "", *, blocked: bool = False) -> None:
        status = "PASS" if ok else "BLOCKED" if blocked else "FAILED"
        row = {"id": case, "status": status, "utc": now(), "detail": detail}
        self.report["checks"].append(row)
        print(f"{case} {status}{(' ' + detail) if detail else ''}", flush=True)
        if not ok and not blocked:
            raise RuntimeError(f"Security check failed: {case}")

    def load_state(self) -> None:
        if self.state_path.exists():
            private_file(self.state_path)
            self.state = json.loads(self.state_path.read_text())
            if self.state.get("campaign") != self.args.campaign or self.state.get("context") != self.args.context:
                raise RuntimeError("Private journal belongs to another campaign or context")
        else:
            if self.args.cleanup_only:
                raise RuntimeError("Cleanup requires an existing private journal")
            self.state = {"campaign": self.args.campaign, "context": self.args.context,
                          "environment": self.args.environment, "created_at": now(),
                          "orgs": {}, "users": {}, "integrations": {}, "orders": {},
                          "extra_orders": [],
                          "attempts": [], "phase": "new"}
            self.save()

    def finish_report(self) -> None:
        self.report["finished_at"] = now()
        self.report["attempts_real"] = sum(row["provider"] == "real" for row in self.state.get("attempts", []))
        self.report["attempts_mock"] = sum(row["provider"] == "mock" for row in self.state.get("attempts", []))
        self.report["cleanup_complete"] = self.state.get("phase") == "clean"
        scope = "cleanup" if self.args.cleanup_only else "campaign" if self.args.apply else "plan"
        self.report["scope"] = scope
        if scope == "plan":
            self.report["outcome"] = ("READY" if all(row["status"] == "PASS" for row in self.report["checks"])
                                      else "BLOCKED")
        elif scope == "cleanup":
            self.report["outcome"] = ("PASS" if self.report["cleanup_complete"]
                                      and all(row["status"] in ("PASS", "SKIPPED") for row in self.report["checks"])
                                      else "FAILED")
        elif self.report["cleanup_complete"] and all(row["status"] in ("PASS", "SKIPPED")
                                                      for row in self.report["checks"]):
            self.report["outcome"] = "PASS"
        if scope == "campaign" and self.args.provider_mode == "real" and self.report["attempts_real"]:
            self.report["budget_usd_authorized"] = self.args.max_cost_usd
            self.report["cost_usd_observed"] = None
            self.report["checks"].append({"id": "COST-BILLING", "status": "BLOCKED", "utc": now(),
                                           "detail": "Provider billing not available to the runner; USD ceiling cannot be proven"})
            self.report["outcome"] = "NO-GO"
        self.args.report_dir.mkdir(parents=True, exist_ok=True)
        basename = "cleanup-report" if scope == "cleanup" else "report"
        write_json(self.args.report_dir / f"{basename}.json", self.report, 0o600)
        lines = [f"# Campaña S03 {self.args.campaign}", "", f"Entorno: `{self.args.environment}`",
                 f"Resultado de seguridad: **{self.report['outcome']}**", "",
                 "| Control | Resultado | Observación |", "| --- | --- | --- |"]
        for row in self.report["checks"]:
            detail = row["detail"].replace("|", "/").replace("\n", " ")
            lines.append(f"| {row['id']} | {row['status']} | {detail} |")
        lines.extend(["", f"Solicitudes reales contabilizadas: {self.report['attempts_real']}/15.",
                      f"Limpieza verificada: {self.report['cleanup_complete']}.", ""])
        (self.args.report_dir / f"{basename}.md").write_text("\n".join(lines), encoding="utf-8")
        prefix = {"plan": "PLAN_RESULT", "cleanup": "CLEANUP_RESULT", "campaign": "CAMPAIGN_RESULT"}[scope]
        print(f"{prefix} {self.report['outcome']} report={self.args.report_dir / (basename + '.md')}", flush=True)

    def validate_args(self) -> None:
        args = self.args
        if not SAFE_NAME.fullmatch(args.campaign):
            raise RuntimeError("Campaign name must be 3-32 lower-case letters, numbers or hyphens")
        if args.environment == "kind" and args.context != "kind-trust-news":
            raise RuntimeError("kind environment requires kind-trust-news context")
        if args.environment == "hetzner" and args.context == "kind-trust-news":
            raise RuntimeError("hetzner environment cannot use kind context")
        if not 0 <= args.max_real_attempts <= 15 or args.max_mock_attempts < 0:
            raise RuntimeError("Invalid attempt budget")
        if args.provider_mode == "real" and args.apply and not args.cleanup_only:
            if args.max_real_attempts < 6 or args.max_cost_usd <= 0:
                raise RuntimeError("Real provider requires at least six attempts and a positive USD ceiling")
        if args.environment == "hetzner":
            for path in (args.cert_file, args.key_file):
                if path is None:
                    raise RuntimeError("Hetzner requires client certificate and private key")
                private_file(path)
            required_commands = (args.rollback_command_file,) if args.cleanup_only else (
                args.activate_command_file, args.rollback_command_file)
            for path in required_commands:
                if path is None:
                    raise RuntimeError("Hetzner requires approved activation and rollback commands")
                private_file(path)
        if args.apply and not args.news_file.is_file() and not args.cleanup_only:
            raise RuntimeError("Synthetic news file is missing")
        if args.apply and not args.cleanup_only and args.confirm_plan != self.plan_hash():
            raise RuntimeError("Apply requires --confirm-plan matching the read-only plan")

    def deployment_command(self, path: Path) -> None:
        private_file(path)
        argv = json.loads(path.read_text())
        if not isinstance(argv, list) or not argv or not all(isinstance(item, str) and item for item in argv):
            raise RuntimeError("Deployment command must be a nonempty JSON argv array")
        run_command(argv, timeout=900)

    def perimeter(self) -> None:
        if self.args.environment != "hetzner":
            self.report["checks"].append({"id": "EDGE-01", "status": "SKIPPED",
                                           "utc": now(), "detail": "Cloudflare not applicable in kind"})
            return
        import httpx

        origin = self.args.frontend_url or "https://assermetry.com/gui/"
        for path in ("/gui/", "/backend/orders/list"):
            url = f"{urlsplit(origin).scheme}://{urlsplit(origin).netloc}{path}"
            with httpx.Client(timeout=20, follow_redirects=False) as client:
                without = client.get(url)
            with httpx.Client(timeout=20, follow_redirects=False,
                              cert=(str(self.args.cert_file), str(self.args.key_file))) as client:
                with_cert = client.get(url)
            self.check(f"EDGE-{path}", without.status_code == 403
                       and with_cert.status_code in (200, 302, 401),
                       f"without={without.status_code} with={with_cert.status_code}")

    def preflight(self) -> None:
        args = self.args
        runtime = kubectl(args.context, "get", "configmap", "s03-runtime", "-n", "apis", "-o", "json")
        values = runtime.get("data") or {}
        self.check("SETUP-S03", values.get("S03_ENABLED") == "true"
                   and (args.cleanup_only or values.get("S03_INTEGRATIONS_ENABLED") == "true"),
                   "S03 gate and expected integration state")
        if values.get("BLOCKCHAIN_ENABLED", "false").lower() == "true":
            self.check("SETUP-BLOCKCHAIN", False, "Blockchain must be off")
        else:
            self.check("SETUP-BLOCKCHAIN", True, "Blockchain off")
        deployments = kubectl(args.context, "get", "deploy", "-n", "apis", "-o", "json")
        required = {"gateway", "admin-deployment", "news-handler", "generate-asertions"}
        ready = {item["metadata"]["name"] for item in deployments.get("items", [])
                 if item.get("status", {}).get("readyReplicas", 0) >= 1}
        self.check("SETUP-READY", required <= ready, f"required deployments ready={len(required & ready)}/{len(required)}")
        self.issuer = (kubectl(args.context, "get", "configmap", "gateway-config", "-n", "apis", "-o", "json")
                       .get("data", {}).get("KEYCLOAK_ISSUER_URL", ""))
        self.check("SETUP-ISSUER", urlsplit(self.issuer).scheme == "https", "HTTPS issuer configured")
        source = kubectl(args.context, "get", "configmap", "source-router-config", "-n", "apis", "-o", "json")
        effective_provider = (source.get("data") or {}).get("LLM_PROVIDER", "").lower()
        self.check("SETUP-PROVIDER", (effective_provider in {"mock", "fake", "stub"})
                   if args.provider_mode == "mock" else effective_provider not in {"", "mock", "fake", "stub"},
                   f"configured provider={effective_provider} requested={args.provider_mode}")
        handler = kubectl(args.context, "get", "configmap", "news-handler-config", "-n", "apis", "-o", "json")
        handler_data = handler.get("data") or {}
        for key, setting, fallback in (("orders", "MONGO_COLLECTION", "orders"),
                                       ("events", "MONGO_EVENTS_COLLECTION", "events"),
                                       ("validations", "MONGO_VALIDATIONS_COLLECTION", "validations")):
            name = handler_data.get(setting, fallback)
            if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,62}", name):
                raise RuntimeError(f"Invalid collection name for {key}")
            self.collection_names[key] = name
        self.check("SETUP-COLLECTIONS", True, "MongoDB collection names read from effective ConfigMap")
        if args.provider_mode == "real":
            self.check("SETUP-BUDGET", args.max_real_attempts >= 6 and args.max_cost_usd > 0,
                       f"real write ceiling={args.max_real_attempts} monetary ceiling=${args.max_cost_usd:.2f}", blocked=True)
        else:
            self.check("SETUP-BUDGET", args.max_mock_attempts >= 6,
                       f"mock write ceiling={args.max_mock_attempts}", blocked=True)

    def reserve_attempt(self, alias: str) -> None:
        provider = self.args.provider_mode
        limit = self.args.max_real_attempts if provider == "real" else self.args.max_mock_attempts
        used = sum(row["provider"] == provider for row in self.state["attempts"])
        if used >= limit:
            raise RuntimeError(f"{provider} generation budget exhausted")
        self.state["attempts"].append({"alias": alias, "provider": provider,
                                       "reserved_at": now(), "result": "unknown",
                                       "idempotency_key": str(uuid.uuid4())})
        self.save()

    def connect(self) -> None:
        import httpx
        from pymongo import MongoClient

        args = self.args
        mongo_secret = read_secret(args.context, "mongodb-app-secret", "apis")
        kc_secret = read_secret(args.context, "keycloak-admin-secret", "infra")
        mongo_port = start_port_forward(self.stack, args.context, "infra", "mongodb", 27017)
        kc_port = start_port_forward(self.stack, args.context, "infra", "keycloak", 8080)
        mongo = MongoClient(mongo_uri(mongo_secret, mongo_port), serverSelectionTimeoutMS=5000)
        self.stack.callback(mongo.close)
        self.db = mongo[mongo_secret["MONGO_APP_DATABASE"]]
        self.db.command("ping")
        self.kc = keycloak_client(f"http://127.0.0.1:{kc_port}/auth",
                                  kc_secret["ADMIN_USER"], kc_secret["ADMIN_PASSWORD"])
        self.stack.callback(self.kc.close)
        realm = self.issuer.rstrip("/").rsplit("/", 1)[-1]
        self.kc_root = f"/admin/realms/{realm}"
        if args.gateway_url:
            self.gateway_url = args.gateway_url.rstrip("/")
        elif args.environment == "kind":
            gateway_port = start_port_forward(self.stack, args.context, "apis", "gateway", 8500)
            self.gateway_url = f"http://127.0.0.1:{gateway_port}"
        else:
            self.gateway_url = "https://assermetry.com/backend"
        self.gateway = httpx.Client(base_url=self.gateway_url, timeout=35,
                                    cert=(str(args.cert_file), str(args.key_file))
                                    if args.environment == "hetzner" else None)
        self.stack.callback(self.gateway.close)

    def create(self) -> None:
        if self.state["phase"] != "new":
            raise RuntimeError("Create phase already started; use --cleanup-only to recover safely")
        args = self.args
        self.state["phase"] = "creating"
        for label in ("A", "B"):
            org_id = str(uuid.uuid4())
            self.state["orgs"][label] = org_id
            self.save()
            provision(args.context, "provision_s03_organization",
                      ["--org-id", org_id, "--news-generation-limit", "2" if label == "A" else "1",
                       "--blockchain-validation-limit", "0"],
                      diagnostic_path=args.state_dir / f"provision-org-{label.lower()}-error.json")
        self.check("ORG-01", len(set(self.state["orgs"].values())) == 2, "two disposable organizations created")
        expiry = (datetime.now(timezone.utc) + timedelta(hours=8)).isoformat()
        for alias, label in ALIASES:
            identifier = make_id(args.campaign, alias)
            org_id = self.state["orgs"][label]
            if alias.startswith("GUI"):
                self.state["users"][alias] = {"username": identifier, "org_id": org_id,
                                               "confirmed": False}
                self.save()
                provision(args.context, "provision_s03_gui_user",
                          ["--username", identifier, "--org-id", org_id,
                           "--email", f"{identifier}@example.invalid",
                           "--news-generation-limit", "1", "--blockchain-validation-limit", "0"],
                          diagnostic_path=args.state_dir / f"provision-{alias.lower()}-error.json")
                user = self.lookup_user(identifier)
                if not user:
                    raise RuntimeError("Provisioned GUI user disappeared")
                self.state["users"][alias]["subject"] = user["id"]
                self.state["users"][alias]["confirmed"] = True
                self.save()
            else:
                self.state["integrations"][alias] = {"integration_id": identifier, "org_id": org_id,
                                                      "confirmed": False}
                self.save()
                options = ["--integration-id", identifier, "--org-id", org_id,
                           "--expires-at", expiry, "--news-generation-limit", "1",
                           "--blockchain-validation-limit", "0", "--org-news-generation-limit",
                           "2" if label == "A" else "1", "--org-blockchain-validation-limit", "0"]
                for action in ("orders:create", "orders:read", "orders:list", "events:read"):
                    options.extend(("--action", action))
                provision(args.context, "provision_s03_integration", options,
                          diagnostic_path=args.state_dir / f"provision-{alias.lower()}-error.json")
                self.state["integrations"][alias]["confirmed"] = True
                self.save()
        self.state["phase"] = "created"
        self.save()
        self.check("ID-01", len(self.state["users"]) == 3 and len(self.state["integrations"]) == 3,
                   "three GUI and three OAuth identities created")

    def oauth_token(self, alias: str) -> str:
        row = self.state["integrations"][alias]
        path = ROOT / "secrets/clients" / f"api-{row['integration_id']}.json"
        private_file(path)
        credentials = json.loads(path.read_text())
        response = self.kc.post(f"/realms/{self.kc_root.rsplit('/', 1)[-1]}/protocol/openid-connect/token",
                                data={"grant_type": "client_credentials", **credentials})
        if response.status_code != 200:
            raise RuntimeError(f"OAuth token failed for {alias}: status={response.status_code}")
        return response.json()["access_token"]

    def oauth_e2e(self) -> None:
        text = self.args.news_file.read_text(encoding="utf-8").strip()
        for alias in ("INT-A1", "INT-A2", "INT-B1"):
            token = self.oauth_token(alias)
            headers = {"Authorization": f"Bearer {token}"}
            self.reserve_attempt(alias)
            headers["Idempotency-Key"] = self.state["attempts"][-1]["idempotency_key"]
            response = self.gateway.post("/orders/publishNew", headers=headers,
                                         json={"text": text, "validation_mode": "LIGHT"})
            self.state["attempts"][-1]["result"] = f"http-{response.status_code}"
            self.save()
            if response.status_code != 202:
                self.check(f"OAUTH-OWN-{alias}", False, f"create status={response.status_code}")
            order_id = response.json().get("order_id")
            if not order_id:
                self.check(f"OAUTH-OWN-{alias}", False, "missing order ID")
            self.state["orders"][alias] = order_id
            self.save()
            own = self.gateway.get(f"/orders/{order_id}", headers={"Authorization": f"Bearer {token}"})
            self.check(f"OAUTH-OWN-{alias}", own.status_code == 200,
                       f"create=202 own-read={own.status_code}")

    def isolation(self) -> None:
        for actor in ("INT-A1", "INT-A2", "INT-B1"):
            token = self.oauth_token(actor)
            headers = {"Authorization": f"Bearer {token}"}
            for owner, order_id in self.state["orders"].items():
                if owner == actor:
                    continue
                for suffix in ("", "/events"):
                    result = self.gateway.get(f"/orders/{order_id}{suffix}", headers=headers)
                    self.check(f"ISO-{actor}-{owner}{'-EVENTS' if suffix else ''}",
                               result.status_code in (403, 404), f"status={result.status_code}")
            listed = self.gateway.get("/orders/list", headers=headers)
            leaked = any(other_id in listed.text for owner, other_id in self.state["orders"].items() if owner != actor)
            self.check(f"ISO-LIST-{actor}", listed.status_code == 200 and not leaked,
                       f"status={listed.status_code} foreign_order_present={leaked}")
            admin = self.gateway.get("/admin/llm", headers=headers)
            self.check(f"ADMIN-DENY-{actor}", admin.status_code in (401, 403, 404),
                       f"status={admin.status_code}")

    def security_negatives(self) -> None:
        first = self.state["integrations"]["INT-A1"]["integration_id"]
        second = self.state["integrations"]["INT-A2"]["integration_id"]
        first_path = ROOT / "secrets/clients" / f"api-{first}.json"
        second_path = ROOT / "secrets/clients" / f"api-{second}.json"
        private_file(first_path)
        private_file(second_path)
        first_cred = json.loads(first_path.read_text())
        second_cred = json.loads(second_path.read_text())
        realm = self.kc_root.rsplit("/", 1)[-1]
        swapped = self.kc.post(f"/realms/{realm}/protocol/openid-connect/token", data={
            "grant_type": "client_credentials", "client_id": first_cred["client_id"],
            "client_secret": second_cred["client_secret"]})
        self.check("OAUTH-SWAPPED-SECRET", swapped.status_code in (400, 401),
                   f"status={swapped.status_code}")
        missing = self.gateway.get("/orders/list")
        self.check("OAUTH-MISSING-TOKEN", missing.status_code in (401, 403),
                   f"status={missing.status_code}")
        invalid = self.gateway.get("/orders/list", headers={"Authorization": "Bearer invalid.invalid.invalid"})
        self.check("OAUTH-INVALID-TOKEN", invalid.status_code in (401, 403),
                   f"status={invalid.status_code}")
        for alias in ("INT-A1", "INT-A2", "INT-B1"):
            token = self.oauth_token(alias)
            response = self.gateway.get("/orders/list?view_all=true",
                                        headers={"Authorization": f"Bearer {token}"})
            self.check(f"READ-ALL-DENY-{alias}", response.status_code == 403,
                       f"status={response.status_code}")

    def quota_replay(self) -> None:
        alias = "INT-A1"
        token = self.oauth_token(alias)
        text = self.args.news_file.read_text(encoding="utf-8").strip()
        original = next(row for row in self.state["attempts"] if row["alias"] == alias)
        cases = (("QUOTA-REPLAY", original["idempotency_key"], text, 202),
                 ("QUOTA-CONFLICT", original["idempotency_key"], text + " Alteración sintética.", 409),
                 ("QUOTA-EXHAUST", str(uuid.uuid4()), text, 429))
        for case, key, body, expected in cases:
            provider = self.args.provider_mode
            limit = self.args.max_real_attempts if provider == "real" else self.args.max_mock_attempts
            used = sum(row["provider"] == provider for row in self.state["attempts"])
            if used >= limit:
                self.check(case, False, "write-attempt budget exhausted; no POST sent", blocked=True)
                continue
            self.reserve_attempt(alias)
            self.state["attempts"][-1]["idempotency_key"] = key
            self.save()
            response = self.gateway.post("/orders/publishNew", headers={
                "Authorization": f"Bearer {token}", "Idempotency-Key": key},
                json={"text": body, "validation_mode": "LIGHT"})
            self.state["attempts"][-1]["result"] = f"http-{response.status_code}"
            if response.status_code == 202:
                received = response.json().get("order_id")
                if received and received != self.state["orders"][alias]:
                    self.state["extra_orders"].append(received)
            self.save()
            same_order = (response.status_code != 202 or response.json().get("order_id") == self.state["orders"][alias])
            self.check(case, response.status_code == expected and same_order,
                       f"status={response.status_code} duplicate_order={not same_order}")

    def quota_snapshots(self) -> None:
        deadline = time.monotonic() + 300
        for alias, order_id in self.state["orders"].items():
            while True:
                order = self.db[self.collection_names["orders"]].find_one({"order_id": order_id}, {"status": 1})
                if order and order.get("status") in TERMINAL:
                    break
                if time.monotonic() > deadline:
                    self.check(f"QUOTA-ORDER-{alias}", False, "order did not become terminal")
                time.sleep(3)
        for alias, row in self.state["users"].items():
            user = self.lookup_user(row["username"])
            quota = self.db["clients_quotas"].find_one({"client_id": f"user_{user['id']}"}) if user else None
            consumed = (quota or {}).get("consumed", {}).get("news_generation")
            reserved = (quota or {}).get("reserved", {}).get("news_generation")
            self.check(f"QUOTA-HUMAN-{alias}", consumed == 1 and reserved == 0,
                       f"consumed={consumed} reserved={reserved}")
        for label, expected in (("A", 2), ("B", 1)):
            org = self.db["s03_organizations"].find_one({"org_id": self.state["orgs"][label]}) or {}
            consumed = org.get("consumed", {}).get("news_generation")
            reserved = org.get("reserved", {}).get("news_generation")
            self.check(f"QUOTA-ORG-{label}", consumed == expected and reserved == 0,
                       f"consumed={consumed} reserved={reserved}")
            for alias, row in self.state["integrations"].items():
                if row["org_id"] != self.state["orgs"][label]:
                    continue
                quota = org.get("integrations", {}).get(row["integration_id"], {})
                used = quota.get("consumed", {}).get("news_generation")
                held = quota.get("reserved", {}).get("news_generation")
                self.check(f"QUOTA-INT-{alias}", used == 1 and held == 0,
                           f"consumed={used} reserved={held}")

    def lifecycle(self) -> None:
        alias = "INT-A1"
        integration_id = self.state["integrations"][alias]["integration_id"]
        path = ROOT / "secrets/clients" / f"api-{integration_id}.json"
        old = json.loads(path.read_text())
        prior_token = self.oauth_token(alias)
        provision(self.args.context, "provision_s03_integration",
                  ["--integration-id", integration_id, "--operation", "rotate"])
        new = json.loads(path.read_text())
        realm = self.kc_root.rsplit("/", 1)[-1]
        old_auth = self.kc.post(f"/realms/{realm}/protocol/openid-connect/token", data={
            "grant_type": "client_credentials", **old})
        self.check("LIFE-ROTATE", old_auth.status_code in (400, 401) and old != new,
                   f"old credential status={old_auth.status_code}")
        self.oauth_token(alias)
        provision(self.args.context, "provision_s03_integration",
                  ["--integration-id", integration_id, "--operation", "suspend"])
        order_id = self.state["orders"][alias]
        denied = self.gateway.get(f"/orders/{order_id}",
                                  headers={"Authorization": f"Bearer {prior_token}"})
        self.check("LIFE-SUSPEND-JWT", denied.status_code in (401, 403),
                   f"preissued token status={denied.status_code}")
        new_auth = self.kc.post(f"/realms/{realm}/protocol/openid-connect/token", data={
            "grant_type": "client_credentials", **new})
        self.check("LIFE-SUSPEND-NEW", new_auth.status_code in (400, 401),
                   f"new token status={new_auth.status_code}")
        provision(self.args.context, "provision_s03_integration",
                  ["--integration-id", integration_id, "--operation", "reactivate"])
        self.oauth_token(alias)
        self.check("LIFE-REACTIVATE", True, "new token accepted after reactivation")

    def lookup_user(self, username: str) -> dict | None:
        rows = keycloak_request(self.kc, "GET", f"{self.kc_root}/users", params={"username": username, "exact": "true"})
        matches = [row for row in rows if row.get("username") == username]
        if len(matches) > 1:
            raise RuntimeError("Duplicate test username")
        return matches[0] if matches else None

    def lookup_client(self, client_id: str) -> dict | None:
        rows = keycloak_request(self.kc, "GET", f"{self.kc_root}/clients", params={"clientId": client_id})
        matches = [row for row in rows if row.get("clientId") == client_id]
        if len(matches) > 1:
            raise RuntimeError("Duplicate test client")
        return matches[0] if matches else None

    def prepare_browser_user(self, alias: str) -> str:
        """Set a disposable permanent password so Chrome can use normal OIDC."""
        row = self.state["users"][alias]
        user = self.lookup_user(row["username"])
        if not user:
            raise RuntimeError(f"Missing disposable user {alias}")
        subject = user["id"]
        full = keycloak_request(self.kc, "GET", f"{self.kc_root}/users/{subject}")
        memberships = self.db["s03_memberships"].count_documents({
            "issuer": self.issuer, "subject": subject, "org_id": row["org_id"], "active": True})
        if memberships != 1:
            raise RuntimeError(f"Disposable user membership ambiguous for {alias}")
        password = secrets.token_urlsafe(36)
        keycloak_request(self.kc, "PUT", f"{self.kc_root}/users/{subject}", json={
            **full, "email": f"{row['username']}@example.invalid", "emailVerified": True,
            "firstName": "Synthetic", "lastName": "Campaign", "requiredActions": [],
        })
        keycloak_request(self.kc, "PUT", f"{self.kc_root}/users/{subject}/reset-password",
                         json={"type": "password", "temporary": False, "value": password})
        return password

    def start_kind_ingress(self) -> str:
        if self.args.frontend_url:
            return self.args.frontend_url
        port = 7443
        with socket.socket() as probe:
            if probe.connect_ex(("127.0.0.1", port)) == 0:
                raise RuntimeError("Port 7443 is occupied; specify --frontend-url for an approved ingress")
        process = subprocess.Popen(
            ["kubectl", "--context", self.args.context, "-n", "kube-system", "port-forward",
             "--address", "127.0.0.1", "service/traefik", f"{port}:443"],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True,
        )

        def stop() -> None:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=3)

        self.stack.callback(stop)
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise RuntimeError("Kind ingress port-forward failed")
            with socket.socket() as probe:
                if probe.connect_ex(("127.0.0.1", port)) == 0:
                    return "https://localhost:7443/gui/"
            time.sleep(0.1)
        raise RuntimeError("Kind ingress port-forward timed out")

    def browser_case(self, alias: str, password: str, forbidden: list[str],
                     *, login_only: bool, frontend_url: str) -> dict:
        case_dir = self.args.state_dir / f"browser-{alias.lower()}-{'read' if login_only else 'write'}"
        private_dir(case_dir)
        if any(case_dir.iterdir()):
            raise RuntimeError("Browser artifact directory already exists; refusing to repeat login/write")
        env = os.environ.copy()
        env.update({
            "ASSERMETRY_USERNAME": self.state["users"][alias]["username"],
            "ASSERMETRY_PASSWORD": password,
            "ASSERMETRY_URL": frontend_url,
            "ASSERMETRY_CASE_FILE": str(ROOT / "tests/data/frontend-e2e/resources/cases/light.json"),
            "ASSERMETRY_ARTIFACTS_DIR": str(case_dir),
            "ASSERMETRY_RUN_ID": f"{self.args.campaign}-{alias.lower()}",
            "ASSERMETRY_FORBIDDEN_ORDER_IDS": json.dumps(forbidden),
            "ASSERMETRY_LOGIN_ONLY": "true" if login_only else "false",
            "ASSERMETRY_SECURITY_MODE": "true",
        })
        if self.browser_proxy_url:
            env["ASSERMETRY_PROXY_URL"] = self.browser_proxy_url
        process = subprocess.run(["node", str(ROOT / "tests/frontend/e2e/ui-smoke-test.js")],
                                 cwd=ROOT, env=env, text=True, capture_output=True,
                                 timeout=420, check=False)
        report_path = case_dir / "report.json"
        if not report_path.is_file():
            raise RuntimeError(f"Browser case {alias} produced no report; status={process.returncode}")
        report = json.loads(report_path.read_text())
        ids = report.get("createdResources", {}).get("orderIds", [])
        if not login_only and not ids and not any(
            item.get("name") == "Alta de una única noticia" for item in report.get("tests", [])):
            self.state["attempts"][-1]["result"] = "not-sent"
            self.save()
        if ids and not login_only:
            self.state["orders"][alias] = ids[0]
            self.state["attempts"][-1]["result"] = f"browser-{report.get('status', 'UNKNOWN')}"
            self.save()
        if process.returncode or report.get("status") != "PASS":
            raise RuntimeError(f"Browser case {alias} failed; see private browser report")
        return report

    def gui_e2e(self) -> None:
        if self.args.environment == "kind":
            frontend_url = self.start_kind_ingress()
        else:
            frontend_url = self.args.frontend_url or "https://assermetry.com/gui/"
            host = urlsplit(frontend_url).hostname
            if not host:
                raise RuntimeError("Invalid Hetzner frontend URL")
            bridge = BrowserBridge(host=host, cert=self.args.cert_file,
                                   key=self.args.key_file, private_dir=self.args.state_dir)
            self.stack.callback(bridge.close)
            self.browser_proxy_url = bridge.url
        passwords: dict[str, str] = {}
        for alias in ("GUI-A1", "GUI-A2", "GUI-B1"):
            passwords[alias] = self.prepare_browser_user(alias)
        for alias in ("GUI-A1", "GUI-A2", "GUI-B1"):
            self.reserve_attempt(alias)
            report = self.browser_case(alias, passwords[alias], [], login_only=False,
                                       frontend_url=frontend_url)
            self.check(f"GUI-OWN-{alias}", bool(report["createdResources"]["orderIds"]),
                       "OIDC login and own LIGHT order completed")
        for alias in ("GUI-A1", "GUI-A2", "GUI-B1"):
            forbidden = [order_id for owner, order_id in self.state["orders"].items() if owner != alias]
            report = self.browser_case(alias, passwords[alias], forbidden, login_only=True,
                                       frontend_url=frontend_url)
            self.check(f"ISO-GUI-{alias}", report.get("status") == "PASS",
                       f"foreign detail/events denied for {len(forbidden)} orders")

    def cleanup(self) -> None:
        self.state["phase"] = "cleaning"
        self.save()
        for attempt in self.state["attempts"]:
            if attempt.get("result") != "unknown":
                continue
            alias = attempt["alias"]
            if alias.startswith("INT"):
                order = self.db[self.collection_names["orders"]].find_one({"idempotency_key": attempt["idempotency_key"],
                                                       "integration_id": self.state["integrations"][alias]["integration_id"]},
                                                      {"order_id": 1})
            else:
                order = self.db[self.collection_names["orders"]].find_one({"created_by_username": self.state["users"][alias]["username"],
                                                       "org_id": self.state["users"][alias]["org_id"]},
                                                      {"order_id": 1})
            if order:
                if alias not in self.state["orders"]:
                    self.state["orders"][alias] = order["order_id"]
                elif order["order_id"] != self.state["orders"][alias] and order["order_id"] not in self.state["extra_orders"]:
                    self.state["extra_orders"].append(order["order_id"])
                attempt["result"] = "reconciled-order"
                self.save()
            else:
                raise RuntimeError("Ambiguous write has no order; refusing destructive cleanup")
        ids = list(self.state["orders"].values()) + self.state.get("extra_orders", [])
        for alias, row in self.state["users"].items():
            user = self.lookup_user(row["username"])
            if not user:
                continue
            full = keycloak_request(self.kc, "GET", f"{self.kc_root}/users/{user['id']}")
            membership = self.db["s03_memberships"].count_documents({
                "issuer": self.issuer, "subject": user["id"], "org_id": row["org_id"]})
            if not row.get("confirmed") and not row.get("subject"):
                # The provisioner may have completed just before the admin token
                # expired. Recover only a uniquely named, freshly created account
                # with the exact email, membership and quota from this journal.
                created_ms = full.get("createdTimestamp", 0)
                journal_ms = int(datetime.fromisoformat(self.state["created_at"]).timestamp() * 1000)
                quota = self.db["clients_quotas"].count_documents({"client_id": f"user_{user['id']}"})
                if (full.get("username") == row["username"]
                        and full.get("email") == f"{row['username']}@example.invalid"
                        and created_ms >= journal_ms - 60000 and membership == 1 and quota == 1):
                    row["subject"] = user["id"]
                    row["confirmed"] = True
                    self.save()
            if not row.get("confirmed") or row.get("subject") != user["id"] or membership != 1:
                raise RuntimeError(f"Unverified Keycloak user for {alias}; refusing deletion")
            keycloak_request(self.kc, "PUT", f"{self.kc_root}/users/{user['id']}", json={**full, "enabled": False})
        for alias, row in self.state["integrations"].items():
            client_id = f"tnapi-{row['integration_id']}"
            client = self.lookup_client(client_id)
            if not client:
                continue
            full = keycloak_request(self.kc, "GET", f"{self.kc_root}/clients/{client['id']}")
            if not row.get("confirmed") or (full.get("attributes") or {}).get(MARKER) != row["integration_id"]:
                raise RuntimeError(f"Unmarked Keycloak client for {alias}; refusing deletion")
            self.db["s03_integrations"].update_one({"integration_id": row["integration_id"],
                                                    "org_id": row["org_id"]}, {"$set": {"status": "retired"}})
            keycloak_request(self.kc, "PUT", f"{self.kc_root}/clients/{client['id']}",
                             json={**full, "enabled": False})
        for order_id in ids:
            deadline = time.monotonic() + 300
            while True:
                order = self.db[self.collection_names["orders"]].find_one({"order_id": order_id}, {"status": 1})
                if not order or order.get("status") in TERMINAL:
                    break
                if time.monotonic() >= deadline:
                    raise RuntimeError("Test order still active; cleanup is resumable after terminal state")
                time.sleep(3)
        for alias, row in self.state["users"].items():
            user = self.lookup_user(row["username"])
            subject = row.get("subject")
            if not row.get("confirmed") or not subject:
                if user:
                    raise RuntimeError("Unconfirmed GUI principal exists; refusing deletion")
                continue
            if user and user["id"] != subject:
                raise RuntimeError("GUI principal subject changed; refusing deletion")
            quota_state = self.db["clients_quotas"].find_one({"client_id": f"user_{subject}"}) or {}
            if any((quota_state.get("reserved") or {}).values()):
                raise RuntimeError("Human quota reservation pending; cleanup paused")
            self.db["s03_memberships"].delete_many({"issuer": self.issuer, "subject": subject,
                                                     "org_id": row["org_id"]})
            self.db["clients_quotas"].delete_one({"client_id": f"user_{subject}"})
            if (self.db["s03_memberships"].count_documents({"issuer": self.issuer, "subject": subject,
                                                            "org_id": row["org_id"]})
                    or self.db["clients_quotas"].count_documents({"client_id": f"user_{subject}"})):
                raise RuntimeError("GUI Mongo records remain after deletion")
            if user:
                keycloak_request(self.kc, "DELETE", f"{self.kc_root}/users/{subject}")
            (ROOT / "secrets/clients" / f"gui-{row['username']}.json").unlink(missing_ok=True)
            if self.lookup_user(row["username"]):
                raise RuntimeError("Keycloak user deletion not verified")
        for alias, row in self.state["integrations"].items():
            integration_id = row["integration_id"]
            org_state = self.db["s03_organizations"].find_one({"org_id": row["org_id"]}) or {}
            quota_state = (org_state.get("integrations") or {}).get(integration_id) or {}
            if any((quota_state.get("reserved") or {}).values()):
                raise RuntimeError("Integration quota reservation pending; cleanup paused")
            binding = self.db["s03_integrations"].find_one({"integration_id": integration_id,
                                                            "org_id": row["org_id"]})
            if binding:
                self.db["s03_integrations"].delete_one({"_id": binding["_id"]})
            self.db["s03_organizations"].update_one({"org_id": row["org_id"]},
                                                     {"$unset": {f"integrations.{integration_id}": ""}})
            org_after = self.db["s03_organizations"].find_one({"org_id": row["org_id"]}) or {}
            if (self.db["s03_integrations"].count_documents({"integration_id": integration_id,
                                                             "org_id": row["org_id"]})
                    or integration_id in (org_after.get("integrations") or {})):
                raise RuntimeError("Integration Mongo records remain after deletion")
            client = self.lookup_client(f"tnapi-{integration_id}")
            if client:
                keycloak_request(self.kc, "DELETE", f"{self.kc_root}/clients/{client['id']}")
            (ROOT / "secrets/clients" / f"api-{integration_id}.json").unlink(missing_ok=True)
            if self.lookup_client(f"tnapi-{integration_id}"):
                raise RuntimeError("Keycloak client deletion not verified")
        for collection in ("orders", "events", "validations"):
            for order_id in ids:
                self.db[self.collection_names[collection]].delete_many({"order_id": order_id})
                if self.db[self.collection_names[collection]].count_documents({"order_id": order_id}):
                    raise RuntimeError(f"{collection} cleanup not verified")
        for org_id in self.state["orgs"].values():
            org = self.db["s03_organizations"].find_one({"org_id": org_id})
            if org:
                if org.get("integrations") or any(org.get("reserved", {}).values()):
                    raise RuntimeError("Organization not empty or quota reservation pending")
                self.db["s03_organizations"].delete_one({"_id": org["_id"]})
            if self.db["s03_organizations"].count_documents({"org_id": org_id}):
                raise RuntimeError("Organization deletion not verified")
        self.state["phase"] = "clean"
        self.save()
        self.check("CLEAN-EXACT", True, "Keycloak/Mongo/application records absent by exact IDs")

    def execute(self) -> int:
        private_dir(self.args.state_dir)
        lock_path = self.args.state_dir / ".lock"
        with lock_path.open("a+") as lock:
            os.chmod(lock_path, 0o600)
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.load_state()
            result = 0
            try:
                self.validate_args()
                print(f"CAMPAIGN_PLAN sha256={self.plan_hash()} environment={self.args.environment}", flush=True)
                if self.args.apply and self.args.environment == "hetzner" and not self.args.cleanup_only:
                    self.deployment_command(self.args.activate_command_file)
                self.preflight()
                if not self.args.apply and not self.args.cleanup_only:
                    self.check("PLAN", True, "read-only preflight; use --apply to create identities")
                else:
                    if not self.args.cleanup_only:
                        self.perimeter()
                    self.connect()
                    if self.args.cleanup_only:
                        self.cleanup()
                    else:
                        self.create()
                        self.oauth_e2e()
                        self.gui_e2e()
                        self.quota_snapshots()
                        self.quota_replay()
                        self.security_negatives()
                        self.isolation()
                        self.lifecycle()
            except Exception as exc:
                self.report["error"] = type(exc).__name__
                self.report["checks"].append({"id": "CAMPAIGN-EXECUTION", "status": "FAILED",
                                               "utc": now(), "detail": type(exc).__name__})
                print(f"CAMPAIGN_ERROR {type(exc).__name__}: {str(exc)[:160]}", file=sys.stderr)
                result = 1
            finally:
                if self.args.apply and not self.args.cleanup_only and self.state.get("phase") not in ("new", "clean"):
                    try:
                        if self.db is not None and self.kc is not None:
                            self.cleanup()
                    except Exception as exc:
                        self.report["checks"].append({"id": "CLEAN-EXACT", "status": "FAILED",
                                                       "utc": now(), "detail": type(exc).__name__})
                        result = 1
                if self.args.apply and self.args.environment == "hetzner":
                    try:
                        self.deployment_command(self.args.rollback_command_file)
                        self.check("ROLLBACK-01", True, "approved OAuth-off command completed")
                    except Exception as exc:
                        self.report["checks"].append({"id": "ROLLBACK-01", "status": "FAILED",
                                                       "utc": now(), "detail": type(exc).__name__})
                        result = 1
                self.stack.close()
                self.finish_report()
            return result


def main() -> int:
    args = parse_args()
    campaign = Campaign(args)
    return campaign.execute()


if __name__ == "__main__":
    raise SystemExit(main())
