#!/usr/bin/env python3
"""Run a disposable S03 campaign in independent administrative and public phases.

Deployments are external checkpoints in both environments. TEST sends public
requests only after an administrator verifies the active deployment.
"""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
import re
import secrets
import stat
import subprocess
import sys
import time
import uuid
from contextlib import ExitStack
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]
TERMINAL = {"VALIDATED", "VALIDATED_WITH_ERRORS", "VALIDATED_AUTOMATICALLY", "FAILED", "ERROR",
            "ASSERTIONS_NOT_AVAILABLE", "NO_VALIDATORS_AVAILABLE", "QUOTA_EXCEEDED"}
SAFE_NAME = re.compile(r"[a-z][a-z0-9-]{2,32}\Z")
SPEC_ALIAS = re.compile(r"[A-Z][A-Z0-9-]{0,15}\Z")
PLAN_HASH = re.compile(r"plan_sha256=([0-9a-f]{64})")


def load_campaign_spec(path: Path, campaign: str) -> dict:
    """Validate the versioned disposable account catalogue before any write."""
    spec = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(spec, dict) or set(spec) != {"schema", "organizations", "identities"} or spec["schema"] != 1:
        raise ValueError("Campaign spec requires schema, organizations and identities")
    orgs, identities = spec["organizations"], spec["identities"]
    if not isinstance(orgs, list) or not 1 <= len(orgs) <= 2 or not isinstance(identities, list) or not identities:
        raise ValueError("Campaign spec requires one or two organizations and identities")
    org_names = set()
    action_catalog = {row["action"] for row in json.loads(
        (ROOT / "api/common/security/integration-routes.json").read_text(encoding="utf-8"))}
    required_actions = {"orders:create", "orders:read", "orders:list", "events:read"}
    for row in orgs:
        if (not isinstance(row, dict) or set(row) != {"alias", "news_generation_limit"}
                or not isinstance(row["alias"], str) or not SPEC_ALIAS.fullmatch(row["alias"])
                or type(row["news_generation_limit"]) is not int or row["news_generation_limit"] < 0
                or row["alias"] in org_names):
            raise ValueError("Invalid or repeated organization in campaign spec")
        org_names.add(row["alias"])
    aliases = set()
    kinds = set()
    for row in identities:
        if not isinstance(row, dict) or row.get("kind") not in {"gui", "oauth"}:
            raise ValueError("Campaign identities require kind gui or oauth")
        required = {"alias", "kind", "org", "news_generation_limit"}
        if row["kind"] == "oauth":
            required |= {"expires_in_hours", "actions"}
        if set(row) != required:
            raise ValueError("Campaign identity has missing or unknown fields")
        alias = row["alias"]
        identifier = make_id(campaign, alias) if isinstance(alias, str) else ""
        if (not isinstance(alias, str) or not SPEC_ALIAS.fullmatch(alias) or alias in aliases
                or row["org"] not in org_names or not re.fullmatch(r"[a-z][a-z0-9-]{2,47}", identifier)
                or type(row["news_generation_limit"]) is not int or row["news_generation_limit"] < 0):
            raise ValueError("Invalid identity alias, organization or quota in campaign spec")
        if row["kind"] == "oauth":
            actions = row["actions"]
            if (type(row["expires_in_hours"]) is not int or not 1 <= row["expires_in_hours"] <= 24
                    or not isinstance(actions, list) or not actions
                    or any(not isinstance(action, str) for action in actions)
                    or len(set(actions)) != len(actions)
                    or not required_actions <= set(actions) or not set(actions) <= action_catalog):
                raise ValueError("Invalid OAuth lifetime or actions in campaign spec")
        aliases.add(alias)
        kinds.add(row["kind"])
    if kinds != {"gui", "oauth"}:
        raise ValueError("Campaign spec requires GUI and OAuth identities")
    return spec


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--environment", choices=("kind", "hetzner"), required=True)
    parser.add_argument("--phase", choices=("prepare", "verify-on", "test", "admin-action", "cleanup", "verify-off"), required=True)
    parser.add_argument("--context", help="Kubernetes context for administrative phases")
    parser.add_argument("--campaign-id", "--campaign", dest="campaign", required=True)
    parser.add_argument("--work-dir", "--state-dir", dest="state_dir", type=Path)
    parser.add_argument("--manifest-file", type=Path)
    parser.add_argument("--accounts-file", type=Path)
    parser.add_argument("--admin-state-file", type=Path)
    parser.add_argument("--test-results-file", type=Path)
    parser.add_argument("--admin-request-file", type=Path)
    parser.add_argument("--admin-response-file", type=Path)
    parser.add_argument("--apply", action="store_true", help="Apply administrative PREPARE, ACTION or CLEANUP mutations")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--max-e2e-tests", type=int, default=15)
    parser.add_argument("--provider-mode", choices=("mock", "real"), default="real")
    parser.add_argument("--campaign-spec-file", type=Path, help="Versioned disposable organizations and identities for PREPARE")
    parser.add_argument("--gateway-url", help="Gateway URL reachable from TEST; required in split kind PREPARE")
    parser.add_argument("--frontend-url", help="Browser GUI URL reachable from TEST; required in split kind PREPARE")
    parser.add_argument("--news-file", type=Path, default=ROOT / "tests/data/frontend-e2e/resources/cases/light-news.txt")
    parser.add_argument("--cert-file", type=Path, help="Hetzner mTLS client certificate path")
    parser.add_argument("--key-file", type=Path, help="Hetzner mTLS private key path")
    parser.add_argument("--ca-file", type=Path, help="Trusted public TLS CA for TEST")
    parser.add_argument("--deployment-evidence-file", type=Path,
                        help="Private JSON with deployment SHA, ID and expected image digests")
    args = parser.parse_args()
    args.state_dir = args.state_dir or Path.home() / ".s03-campaigns" / args.campaign
    args.manifest_file = args.manifest_file or args.state_dir / "manifest.json"
    args.accounts_file = args.accounts_file or args.state_dir / "accounts.json"
    args.admin_state_file = args.admin_state_file or args.state_dir / "admin-state.json"
    args.test_results_file = args.test_results_file or args.state_dir / "test-results.json"
    args.admin_request_file = args.admin_request_file or args.state_dir / "admin-request.json"
    args.admin_response_file = args.admin_response_file or args.state_dir / "admin-response.json"
    return args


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
        self.state_path = args.admin_state_file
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
        self.collection_names = {"orders": "orders", "events": "events", "validations": "validations"}

    def plan_hash(self) -> str:
        args = self.args
        payload = {"schema": 1, "environment": args.environment, "context": args.context,
                   "campaign": args.campaign, "provider_mode": args.provider_mode,
                   "max_e2e_tests": args.max_e2e_tests,
                   "frontend_url": args.frontend_url,
                   "gateway_url": args.gateway_url,
                   "cert_file": str(args.cert_file) if args.cert_file else None,
                   "campaign_spec": self.state.get("campaign_spec"),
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
            if (self.state.get("schema", 1) != 1
                    or self.state.get("campaign") != self.args.campaign
                    or self.state.get("context") != self.args.context
                    or self.state.get("environment") != self.args.environment):
                raise RuntimeError("Private journal belongs to another campaign or context")
        else:
            if self.args.phase != "prepare":
                raise RuntimeError("This phase requires an existing private journal")
            self.state = {"schema": 1, "campaign": self.args.campaign, "context": self.args.context,
                          "environment": self.args.environment, "created_at": now(),
                          "orgs": {}, "users": {}, "integrations": {}, "orders": {},
                          "extra_orders": [],
                          "attempts": [], "phase": "new",
                          "max_e2e_tests": self.args.max_e2e_tests,
                          "campaign_spec": load_campaign_spec(self.args.campaign_spec_file, self.args.campaign)}
            self.save()



    def preflight(self) -> None:
        args = self.args
        runtime = kubectl(args.context, "get", "configmap", "s03-runtime", "-n", "apis", "-o", "json")
        values = runtime.get("data") or {}
        # PREPARE is administrative and can start with either persisted OAuth
        # setting. It records that setting; VERIFY ON remains a separate gate.
        expected_integration = "true"
        self.check("SETUP-S03", values.get("S03_ENABLED") == "true"
                   and (args.phase in {"prepare", "cleanup"}
                        or values.get("S03_INTEGRATIONS_ENABLED") == expected_integration),
                   "S03 gate and phase-compatible integration state")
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
        budget = self.state.get("max_e2e_tests", args.max_e2e_tests)
        self.check("SETUP-BUDGET", 0 <= budget <= 15,
                   f"E2E write ceiling={budget}")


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
            raise RuntimeError("Create phase already started; run CLEANUP to recover safely")
        args = self.args
        spec = self.state["campaign_spec"]
        org_limits = {row["alias"]: row["news_generation_limit"] for row in spec["organizations"]}
        self.state["phase"] = "creating"
        for label, limit in org_limits.items():
            org_id = str(uuid.uuid4())
            self.state["orgs"][label] = org_id
            self.save()
            provision(args.context, "provision_s03_organization",
                      ["--org-id", org_id, "--news-generation-limit", str(limit),
                       "--blockchain-validation-limit", "0"],
                      diagnostic_path=args.state_dir / f"provision-org-{label.lower()}-error.json")
        self.check("ORG-01", len(set(self.state["orgs"].values())) == len(org_limits),
                   f"{len(org_limits)} disposable organizations created")
        for identity in spec["identities"]:
            alias, label = identity["alias"], identity["org"]
            limit = identity["news_generation_limit"]
            identifier = make_id(args.campaign, alias)
            org_id = self.state["orgs"][label]
            if identity["kind"] == "gui":
                self.state["users"][alias] = {"username": identifier, "org_id": org_id,
                                               "news_generation_limit": limit, "confirmed": False}
                self.save()
                provision(args.context, "provision_s03_gui_user",
                          ["--username", identifier, "--org-id", org_id,
                           "--email", f"{identifier}@example.invalid",
                           "--news-generation-limit", str(limit), "--blockchain-validation-limit", "0"],
                          diagnostic_path=args.state_dir / f"provision-{alias.lower()}-error.json")
                user = self.lookup_user(identifier)
                if not user:
                    raise RuntimeError("Provisioned GUI user disappeared")
                self.state["users"][alias]["subject"] = user["id"]
                self.state["users"][alias]["confirmed"] = True
                self.save()
            else:
                self.state["integrations"][alias] = {"integration_id": identifier, "org_id": org_id,
                                                      "news_generation_limit": limit, "confirmed": False}
                self.save()
                expiry = (datetime.now(timezone.utc) + timedelta(hours=identity["expires_in_hours"])).isoformat()
                options = ["--integration-id", identifier, "--org-id", org_id,
                           "--expires-at", expiry, "--news-generation-limit", str(limit),
                           "--blockchain-validation-limit", "0", "--org-news-generation-limit",
                           str(org_limits[label]), "--org-blockchain-validation-limit", "0"]
                for action in identity["actions"]:
                    options.extend(("--action", action))
                provision(args.context, "provision_s03_integration", options,
                          diagnostic_path=args.state_dir / f"provision-{alias.lower()}-error.json")
                self.state["integrations"][alias]["confirmed"] = True
                self.save()
        self.state["phase"] = "created"
        self.save()
        expected_gui = sum(row["kind"] == "gui" for row in spec["identities"])
        expected_oauth = len(spec["identities"]) - expected_gui
        self.check("ID-01", len(self.state["users"]) == expected_gui
                   and len(self.state["integrations"]) == expected_oauth,
                   f"{expected_gui} GUI and {expected_oauth} OAuth identities created")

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

    def cleanup(self) -> None:
        self.state["phase"] = "cleaning"
        self.save()
        for attempt in self.state["attempts"]:
            if attempt.get("result") != "unknown":
                continue
            alias = attempt["alias"]
            if alias in self.state["integrations"]:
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

def load_admin_access() -> None:
    """Keep the TEST process independent of administrative modules."""
    from scripts.security.migrate_s03_owners import (
        keycloak_admin_token, kubectl, mongo_uri, read_secret, start_port_forward,
    )
    from scripts.security.provision_s03_integration import MARKER
    from scripts.security.reconcile_s03_keycloak import request as keycloak_request
    globals().update({"keycloak_admin_token": keycloak_admin_token, "kubectl": kubectl,
                      "mongo_uri": mongo_uri, "read_secret": read_secret,
                      "start_port_forward": start_port_forward, "MARKER": MARKER,
                      "keycloak_request": keycloak_request})


def validate_phase_args(args: argparse.Namespace) -> None:
    from scripts.security.s03_campaign_budget import HARD_LIMIT

    if not SAFE_NAME.fullmatch(args.campaign):
        raise ValueError("Invalid campaign ID")
    if not 0 <= args.max_e2e_tests <= HARD_LIMIT:
        raise ValueError(f"--max-e2e-tests must be between 0 and {HARD_LIMIT}")
    if args.phase == "prepare":
        if not getattr(args, "campaign_spec_file", None):
            raise ValueError("PREPARE requires --campaign-spec-file")
        load_campaign_spec(args.campaign_spec_file, args.campaign)
    if args.phase != "test" and not args.context:
        raise ValueError("Administrative phases require --context")
    if args.phase == "test" and args.context:
        raise ValueError("TEST does not accept a Kubernetes context")
    if args.environment == "kind" and args.context and args.context != "kind-trust-news":
        raise ValueError("kind requires kind-trust-news context")
    if args.environment == "hetzner" and args.context == "kind-trust-news":
        raise ValueError("Hetzner cannot use kind context")
    if args.phase == "prepare" and args.environment == "kind" and (not args.frontend_url or not args.gateway_url):
        raise ValueError("Split kind PREPARE needs public frontend and gateway URLs reachable from TEST")
    if args.phase == "prepare" and args.environment == "kind":
        for url in (args.frontend_url, args.gateway_url):
            parsed = urlsplit(url)
            if parsed.scheme not in {"http", "https"} or parsed.hostname is None:
                raise ValueError("Split kind URLs must have an HTTP(S) scheme and host reachable from TEST")
    if args.phase in ("verify-on", "verify-off"):
        if args.apply:
            raise ValueError("Deployment verification is read-only")
        if not args.deployment_evidence_file:
            raise ValueError("Deployment verification needs --deployment-evidence-file")
        private_file(args.deployment_evidence_file)
    if args.phase == "test" and args.apply:
        raise ValueError("TEST has no administrative --apply operation")
    if args.phase == "admin-action" and not args.apply:
        raise ValueError("ADMIN ACTION requires --apply after reviewing the request")


def campaign_manifest(args: argparse.Namespace, admin: Campaign) -> dict:
    code_hash = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    return {"schema": 1, "campaign_id": args.campaign, "environment": args.environment,
            "created_at": admin.state["created_at"], "issuer_url": admin.issuer,
            "frontend_url": args.frontend_url or ("https://assermetry.com/gui/" if args.environment == "hetzner"
                                                 else "https://localhost:7443/gui/"),
            "gateway_url": args.gateway_url or ("https://assermetry.com/backend" if args.environment == "hetzner"
                                               else "https://localhost:7443/backend"),
            "max_e2e_tests": args.max_e2e_tests,
            "executor_sha256": code_hash}


REQUIRED_IMAGES = {"gateway": "gateway", "admin-deployment": "admin",
                   "news-handler": "news-handler", "generate-asertions": "generate-asertions"}


def deployment_evidence(path: Path, environment: str) -> dict:
    private_file(path)
    evidence = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(evidence, dict):
        raise ValueError("Deployment evidence must be a JSON object")
    images = evidence.get("images")
    if (evidence.get("schema") != 1 or evidence.get("environment") != environment
            or not re.fullmatch(r"[0-9a-f]{40,64}", str(evidence.get("candidate_sha", "")))
            or not isinstance(evidence.get("deployment_id"), str)
            or not evidence["deployment_id"] or len(evidence["deployment_id"]) > 128
            or not isinstance(images, dict) or set(images) != set(REQUIRED_IMAGES.values())
            or any(not re.fullmatch(r"sha256:[0-9a-f]{64}", str(value)) for value in images.values())):
        raise ValueError("Deployment evidence must bind environment, SHA, deployment ID and four image digests")
    return evidence


def verify_runtime_deployment(context: str, expected_flag: str, evidence: dict) -> dict:
    runtime = kubectl(context, "get", "configmap", "s03-runtime", "-n", "apis", "-o", "json")
    flags = runtime.get("data") or {}
    if flags.get("S03_ENABLED") != "true" or flags.get("S03_INTEGRATIONS_ENABLED") != expected_flag:
        raise RuntimeError("S03 runtime flag does not match the deployment checkpoint")
    blockchain = kubectl(context, "get", "configmap", "blockchain-mode", "-n", "apis", "-o", "json")
    if (blockchain.get("data") or {}).get("BLOCKCHAIN_ENABLED") != "false":
        raise RuntimeError("Blockchain is not effectively OFF")
    observed = {}
    for deployment_name, container_name in REQUIRED_IMAGES.items():
        deployment = kubectl(context, "get", "deployment", deployment_name, "-n", "apis", "-o", "json")
        spec = deployment.get("spec") or {}
        desired = spec.get("replicas", 1)
        status = deployment.get("status") or {}
        if (not isinstance(desired, int) or desired < 1 or status.get("readyReplicas", 0) != desired
                or status.get("observedGeneration", 0) < deployment["metadata"].get("generation", 0)):
            raise RuntimeError(f"Deployment is not fully ready: {deployment_name}")
        labels = (spec.get("selector") or {}).get("matchLabels") or {}
        if not labels:
            raise RuntimeError(f"Deployment selector is missing: {deployment_name}")
        selector = ",".join(f"{key}={value}" for key, value in sorted(labels.items()))
        pods = kubectl(context, "get", "pods", "-n", "apis", "-l", selector, "-o", "json").get("items") or []
        ready_pods = [pod for pod in pods if pod.get("metadata", {}).get("deletionTimestamp") is None]
        if len(ready_pods) != desired:
            raise RuntimeError(f"Pod count does not match deployment: {deployment_name}")
        for pod in ready_pods:
            pod_name = pod["metadata"]["name"]
            containers = {row["name"]: row for row in (pod.get("status") or {}).get("containerStatuses") or []}
            container = containers.get(container_name) or {}
            image_id = container.get("imageID", "")
            digest = evidence["images"][container_name]
            if not container.get("ready") or digest not in image_id:
                raise RuntimeError(f"Image digest or readiness differs: {deployment_name}")
            value = run_command(["kubectl", "--context", context, "--request-timeout=15s",
                                 "exec", "-n", "apis", pod_name, "-c", container_name,
                                 "--", "printenv", "S03_INTEGRATIONS_ENABLED"], timeout=25).strip()
            if value != expected_flag:
                raise RuntimeError(f"Pod OAuth flag differs: {deployment_name}")
            value = run_command(["kubectl", "--context", context, "--request-timeout=15s",
                                 "exec", "-n", "apis", pod_name, "-c", container_name,
                                 "--", "printenv", "S03_ENABLED"], timeout=25).strip()
            if value != "true":
                raise RuntimeError(f"Pod S03 flag differs: {deployment_name}")
            if container_name in {"gateway", "news-handler"}:
                value = run_command(["kubectl", "--context", context, "--request-timeout=15s",
                                     "exec", "-n", "apis", pod_name, "-c", container_name,
                                     "--", "printenv", "BLOCKCHAIN_ENABLED"], timeout=25).strip()
                if value != "false":
                    raise RuntimeError(f"Pod Blockchain flag differs: {deployment_name}")
            observed[container_name] = digest
    return {"candidate_sha": evidence["candidate_sha"], "deployment_id": evidence["deployment_id"],
            "images": observed, "verified_at": now(), "oauth_flag": expected_flag}


def verify_deployment_phase(args: argparse.Namespace, *, expected_flag: str) -> None:
    load_admin_access()
    admin = Campaign(args)
    admin.load_state()
    if expected_flag == "true" and admin.state.get("phase") not in {"prepared", "active"}:
        raise RuntimeError("VERIFY ON requires completed PREPARE")
    evidence = deployment_evidence(args.deployment_evidence_file, args.environment)
    verified = verify_runtime_deployment(args.context, expected_flag, evidence)
    if expected_flag == "true":
        private_file(args.manifest_file)
        manifest = json.loads(args.manifest_file.read_text(encoding="utf-8"))
        if manifest.get("campaign_id") != args.campaign or manifest.get("environment") != args.environment:
            raise RuntimeError("Manifest does not belong to this campaign")
        if admin.state.get("active_deployment") and admin.state["active_deployment"]["candidate_sha"] != verified["candidate_sha"]:
            raise RuntimeError("Active candidate changed during the campaign")
        manifest["active_deployment"] = verified
        write_json(args.manifest_file, manifest)
        admin.state["active_deployment"] = verified
        admin.state["phase"] = "active"
        admin.save()
        print("VERIFY_ON PASS; manifest ready for TEST")
        return
    admin.state["off_deployment"] = verified
    admin.save()
    print("VERIFY_OFF PASS" if admin.state.get("phase") == "clean" else "VERIFY_OFF PASS; cleanup still pending")
    if admin.state.get("phase") == "clean":
        finalize_campaign(args, admin)


def campaign_quota_snapshot(args: argparse.Namespace, admin: Campaign) -> str:
    if not args.test_results_file.exists():
        return "BLOCKED"
    private_file(args.test_results_file)
    results = json.loads(args.test_results_file.read_text(encoding="utf-8"))
    if (results.get("schema") != 1 or results.get("campaign_id") != args.campaign
            or results.get("environment") != args.environment or not isinstance(results.get("orders"), dict)):
        raise RuntimeError("Quota snapshot needs matching TEST results")
    orders = results["orders"]
    for alias, row in admin.state["users"].items():
        quota = admin.db["clients_quotas"].find_one({"client_id": f"user_{row['subject']}"}) or {}
        expected = 1 if alias in orders else 0
        if (quota.get("consumed", {}).get("news_generation") != expected
                or quota.get("reserved", {}).get("news_generation", 0) != 0):
            return "FAILED"
    for org_label, org_id in admin.state["orgs"].items():
        org = admin.db["s03_organizations"].find_one({"org_id": org_id}) or {}
        org_expected = 0
        for alias, row in admin.state["integrations"].items():
            if row["org_id"] != org_id:
                continue
            expected = 1 if alias in orders else 0
            org_expected += expected
            quota = (org.get("integrations") or {}).get(row["integration_id"]) or {}
            if (quota.get("consumed", {}).get("news_generation") != expected
                    or quota.get("reserved", {}).get("news_generation", 0) != 0):
                return "FAILED"
        if (org.get("consumed", {}).get("news_generation") != org_expected
                or org.get("reserved", {}).get("news_generation", 0) != 0):
            return "FAILED"
    return "PASS"


def admin_action_phase(args: argparse.Namespace) -> None:
    load_admin_access()
    private_file(args.admin_request_file)
    request_bytes = args.admin_request_file.read_bytes()
    request = json.loads(request_bytes)
    if not isinstance(request, dict):
        raise ValueError("Administrative request must be a JSON object")
    sequence = request.get("sequence")
    actions = ("rotate", "suspend", "reactivate")
    if (request.get("schema") != 1 or request.get("campaign_id") != args.campaign
            or request.get("environment") != args.environment or type(sequence) is not int
            or not 1 <= sequence <= len(actions) or request.get("action") != actions[sequence - 1]):
        raise ValueError("Administrative request does not match the campaign lifecycle")
    admin = Campaign(args)
    admin.load_state()
    if admin.state.get("phase") != "active":
        raise RuntimeError("Administrative action requires active campaign")
    admin.preflight()
    alias = request.get("alias")
    row = admin.state["integrations"].get(alias)
    if not row or not row.get("confirmed"):
        raise RuntimeError("Administrative request targets no confirmed disposable integration")
    request_hash = hashlib.sha256(request_bytes).hexdigest()
    journal = admin.state.setdefault("action_journal", {})
    for prior in range(1, sequence):
        if journal.get(str(prior), {}).get("status") != "applied":
            raise RuntimeError("Previous administrative action is not complete")
    previous = journal.get(str(sequence))
    if previous and previous.get("request_sha256") != request_hash:
        raise RuntimeError("Administrative request changed after starting")
    if previous and previous.get("status") == "started":
        raise RuntimeError("Administrative action outcome is uncertain; inspect Keycloak before retry")
    action = actions[sequence - 1]
    if not previous:
        journal[str(sequence)] = {"action": action, "alias": alias,
                                  "request_sha256": request_hash, "status": "started", "started_at": now()}
        admin.save()
        provision(args.context, "provision_s03_integration",
                  ["--integration-id", row["integration_id"], "--operation", action],
                  diagnostic_path=args.state_dir / f"admin-action-{sequence}-error.json")
        journal[str(sequence)]["status"] = "applied"
        journal[str(sequence)]["applied_at"] = now()
        admin.save()
    response = {"schema": 1, "campaign_id": args.campaign, "environment": args.environment,
                "action": action, "alias": alias, "sequence": sequence,
                "request_sha256": request_hash, "status": "APPLIED"}
    if action == "rotate":
        credential_path = ROOT / "secrets/clients" / f"api-{row['integration_id']}.json"
        private_file(credential_path)
        response["client_secret"] = json.loads(credential_path.read_text(encoding="utf-8"))["client_secret"]
    if action == "reactivate":
        try:
            admin.connect()
            response["quota_status"] = campaign_quota_snapshot(args, admin)
        finally:
            admin.stack.close()
    write_json(args.admin_response_file, response)
    print(f"ADMIN_ACTION APPLIED action={action} sequence={sequence}; transfer private response to TEST")


def export_accounts(args: argparse.Namespace, admin: Campaign) -> None:
    accounts = {"schema": 1, "campaign_id": args.campaign, "environment": args.environment,
                "gui": {}, "oauth": {}}
    for alias, row in admin.state["users"].items():
        password = admin.prepare_browser_user(alias)
        accounts["gui"][alias] = {"username": row["username"], "password": password,
                                   "org_id": row["org_id"], "news_generation_limit": row["news_generation_limit"]}
    for alias, row in admin.state["integrations"].items():
        path = ROOT / "secrets/clients" / f"api-{row['integration_id']}.json"
        private_file(path)
        credentials = json.loads(path.read_text(encoding="utf-8"))
        accounts["oauth"][alias] = {"client_id": credentials["client_id"],
                                     "client_secret": credentials["client_secret"],
                                     "org_id": row["org_id"], "news_generation_limit": row["news_generation_limit"]}
    write_json(args.accounts_file, accounts)
    manifest = campaign_manifest(args, admin)
    manifest["accounts_sha256"] = hashlib.sha256(args.accounts_file.read_bytes()).hexdigest()
    write_json(args.manifest_file, manifest)


def prepare(args: argparse.Namespace) -> None:
    load_admin_access()
    admin = Campaign(args)
    try:
        if args.admin_state_file.exists() or args.apply:
            admin.load_state()
        else:
            admin.state = {"schema": 1, "campaign": args.campaign, "context": args.context,
                           "environment": args.environment, "created_at": now(),
                           "orgs": {}, "users": {}, "integrations": {}, "orders": {},
                           "extra_orders": [], "attempts": [], "phase": "new",
                           "max_e2e_tests": args.max_e2e_tests,
                           "campaign_spec": load_campaign_spec(args.campaign_spec_file, args.campaign)}
        admin.preflight()
        if admin.state.get("phase") != "new":
            raise RuntimeError("PREPARE already started; run CLEANUP or inspect private journal")
        if not args.apply:
            print(f"PREPARE_PLAN sha256={admin.plan_hash()} status=READY")
            return
        runtime = kubectl(args.context, "get", "configmap", "s03-runtime", "-n", "apis", "-o", "json")
        admin.state["original_flags"] = {key: (runtime.get("data") or {}).get(key)
                                         for key in ("S03_ENABLED", "S03_INTEGRATIONS_ENABLED",
                                                     "BLOCKCHAIN_ENABLED")}
        admin.save()
        admin.connect()
        admin.create()
        export_accounts(args, admin)
        admin.state["phase"] = "prepared"
        admin.save()
        print(f"PREPARE_RESULT WAITING_FOR_DEPLOYMENT manifest={args.manifest_file} accounts={args.accounts_file} admin={args.admin_state_file}")
    finally:
        admin.stack.close()


def external_test(args: argparse.Namespace) -> None:
    from scripts.security.s03_campaign_public import PublicCampaign

    runner = PublicCampaign(campaign_id=args.campaign, manifest_path=args.manifest_file,
                            accounts_path=args.accounts_file, results_path=args.test_results_file,
                            budget_path=args.state_dir / "e2e-budget.json", max_e2e_tests=args.max_e2e_tests,
                            frontend_url=args.frontend_url, gateway_url=args.gateway_url,
                            cert_file=args.cert_file, key_file=args.key_file, ca_file=args.ca_file,
                            news_file=args.news_file, root=ROOT, resume=args.resume)
    try:
        result = runner.run()
    except Exception:
        runner.results["outcome"] = "NO-GO"
        from scripts.security.s03_campaign_public import write_private
        write_private(args.test_results_file, runner.results)
        raise
    print(f"TEST_RESULT {result['outcome']} results={args.test_results_file} budget={result['budget_reserved']}/{result['max_e2e_tests']}")


def finalize_campaign(args: argparse.Namespace, admin: Campaign) -> None:
    test_status = "NOT RUN"
    e2e_reserved = None
    if args.test_results_file.exists():
        private_file(args.test_results_file)
        result = json.loads(args.test_results_file.read_text(encoding="utf-8"))
        if result.get("campaign_id") == args.campaign and result.get("environment") == args.environment:
            test_status = result.get("outcome", "NOT RUN")
            e2e_reserved = result.get("budget_reserved")
    clean = admin.state.get("phase") == "clean"
    off = bool(admin.state.get("off_deployment"))
    cleanup_status = "NOT RUN"
    cleanup_file = args.state_dir / "cleanup-results.json"
    if cleanup_file.exists():
        private_file(cleanup_file)
        cleanup_result = json.loads(cleanup_file.read_text(encoding="utf-8"))
        if cleanup_result.get("campaign_id") == args.campaign:
            cleanup_status = cleanup_result.get("status", "FAILED")
    outcome = "PASS" if clean and off and cleanup_status == "PASS" and test_status == "PASS" else "NO-GO"
    security_decision = "PENDING_EXTERNAL_GATES" if outcome == "PASS" else "NO-GO"
    write_json(args.state_dir / "final-report.json", {"schema": 1, "campaign_id": args.campaign,
               "environment": args.environment, "outcome": outcome,
               "outcome_scope": "automated_campaign_phases", "security_decision": security_decision,
               "prepare_complete": bool(admin.state.get("orgs")), "test_status": test_status,
               "cleanup_status": cleanup_status, "rollback_verified": off,
               "active_deployment": admin.state.get("active_deployment"),
               "off_deployment": admin.state.get("off_deployment"),
               "max_e2e_tests": admin.state.get("max_e2e_tests", args.max_e2e_tests),
               "e2e_reserved": e2e_reserved,
               "checks": admin.report["checks"], "finished_at": now()})
    if clean and off:
        args.accounts_file.unlink(missing_ok=True)
    print(f"FINAL_RESULT {outcome} security_decision={security_decision}")


def import_test_orders(args: argparse.Namespace, admin: Campaign) -> None:
    if not args.test_results_file.exists():
        return
    private_file(args.test_results_file)
    results = json.loads(args.test_results_file.read_text(encoding="utf-8"))
    if results.get("schema") != 1 or results.get("campaign_id") != args.campaign:
        raise RuntimeError("TEST results belong to a different campaign")
    if args.accounts_file.exists():
        private_file(args.accounts_file)
        if results.get("accounts_sha256") != hashlib.sha256(args.accounts_file.read_bytes()).hexdigest():
            raise RuntimeError("TEST used a different accounts file")
    if results.get("environment") != args.environment or not isinstance(results.get("orders"), dict):
        raise RuntimeError("TEST results have invalid environment or orders")
    for alias, order_id in results["orders"].items():
        if alias in admin.state["integrations"]:
            owner = admin.state["integrations"][alias]
            query = {"order_id": order_id, "integration_id": owner["integration_id"],
                     "org_id": owner["org_id"]}
        elif alias in admin.state["users"]:
            owner = admin.state["users"][alias]
            query = {"order_id": order_id, "created_by_username": owner["username"],
                     "org_id": owner["org_id"]}
        else:
            raise RuntimeError("TEST order alias is not in the admin inventory")
        if not admin.db[admin.collection_names["orders"]].find_one(query, {"_id": 1}):
            raise RuntimeError("TEST order ownership cannot be verified")
        admin.state["orders"][alias] = order_id
        admin.save()
    for row in results.get("extra_orders", []):
        if not isinstance(row, dict) or set(row) != {"alias", "order_id"}:
            raise RuntimeError("Invalid extra order record")
        alias, order_id = row["alias"], row["order_id"]
        if alias not in admin.state["integrations"]:
            raise RuntimeError("Extra order owner is not a disposable integration")
        owner = admin.state["integrations"][alias]
        query = {"order_id": order_id, "integration_id": owner["integration_id"],
                 "org_id": owner["org_id"]}
        if not admin.db[admin.collection_names["orders"]].find_one(query, {"_id": 1}):
            raise RuntimeError("Extra order ownership cannot be verified")
        if order_id not in admin.state["extra_orders"]:
            admin.state["extra_orders"].append(order_id)
            admin.save()


def reconcile_campaign_orders(admin: Campaign) -> None:
    """Find only orders owned by the exact disposable principals in the journal."""
    collection = admin.db[admin.collection_names["orders"]]
    known = set(admin.state["orders"].values()) | set(admin.state.get("extra_orders", []))
    principals = [({"integration_id": row["integration_id"], "org_id": row["org_id"]}, alias)
                  for alias, row in admin.state["integrations"].items()]
    principals.extend(({"created_by_username": row["username"], "org_id": row["org_id"]}, alias)
                      for alias, row in admin.state["users"].items())
    for selector, alias in principals:
        for order in collection.find(selector, {"order_id": 1}):
            order_id = order.get("order_id")
            if not isinstance(order_id, str) or not order_id:
                raise RuntimeError(f"Order for {alias} has no exact ID; cleanup paused")
            if order_id not in known:
                admin.state["extra_orders"].append(order_id)
                known.add(order_id)
                admin.save()


def cleanup_phase(args: argparse.Namespace) -> None:
    load_admin_access()
    admin = Campaign(args)
    failure = None
    try:
        if not args.admin_state_file.exists():
            raise RuntimeError("CLEANUP needs the incremental admin inventory")
        admin.load_state()
        if not args.apply:
            print(f"CLEANUP_PLAN resources={len(admin.state['users']) + len(admin.state['integrations']) + len(admin.state['orgs'])}")
            return
        admin.preflight()
        admin.connect()
        if admin.state.get("phase") != "clean":
            try:
                import_test_orders(args, admin)
            except Exception as exc:
                failure = f"TEST_IMPORT_{type(exc).__name__}"
                admin.report["checks"].append({"id": "TEST-IMPORT", "status": "FAILED",
                                               "utc": now(), "detail": type(exc).__name__})
            reconcile_campaign_orders(admin)
        admin.cleanup()
    except Exception as exc:
        failure = type(exc).__name__
        raise
    finally:
        admin.stack.close()
        if args.apply:
            clean = admin.state.get("phase") == "clean"
            status = "PASS" if clean and failure is None else "FAILED"
            write_json(args.state_dir / "cleanup-results.json", {"schema": 1, "campaign_id": args.campaign,
                       "environment": args.environment, "finished_at": now(), "status": status,
                       "cleanup_complete": clean, "rollback_verified": bool(admin.state.get("off_deployment")),
                       "error_type": failure})
            if admin.state.get("off_deployment"):
                finalize_campaign(args, admin)
            else:
                print("CLEANUP_RESULT PASS; external OFF deployment and VERIFY OFF still required" if clean
                      else "CLEANUP_RESULT FAILED; retry after reviewing private journal")
    if failure:
        raise RuntimeError("CLEANUP needs operator review; see cleanup-results.json")


def main() -> int:
    args = parse_args()
    validate_phase_args(args)
    if args.state_dir == Path.home() / ".s03-campaigns" / args.campaign:
        parent = args.state_dir.parent
        parent.mkdir(mode=0o700, exist_ok=True)
        if parent.stat().st_mode & 0o077:
            raise RuntimeError("Campaign parent directory must be private")
    private_dir(args.state_dir)
    lock_path = args.state_dir / ".lock"
    with lock_path.open("a+") as lock:
        os.chmod(lock_path, 0o600)
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.phase == "prepare":
            prepare(args)
        elif args.phase == "test":
            external_test(args)
        elif args.phase == "cleanup":
            cleanup_phase(args)
        elif args.phase == "verify-on":
            verify_deployment_phase(args, expected_flag="true")
        elif args.phase == "admin-action":
            admin_action_phase(args)
        elif args.phase == "verify-off":
            verify_deployment_phase(args, expected_flag="false")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
