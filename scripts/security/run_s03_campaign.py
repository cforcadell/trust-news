#!/usr/bin/env python3
"""Run a disposable S03 campaign in independent administrative and public phases.

PREPARE and CLEANUP require --apply for environment mutations. TEST sends public
requests only after reserving a durable E2E budget slot.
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
    parser.add_argument("--phase", choices=("prepare", "test", "cleanup", "all"), required=True)
    parser.add_argument("--context", help="Kubernetes context for administrative phases")
    parser.add_argument("--campaign-id", "--campaign", dest="campaign", required=True)
    parser.add_argument("--work-dir", "--state-dir", dest="state_dir", type=Path)
    parser.add_argument("--manifest-file", type=Path)
    parser.add_argument("--accounts-file", type=Path)
    parser.add_argument("--admin-state-file", type=Path)
    parser.add_argument("--test-results-file", type=Path)
    parser.add_argument("--apply", action="store_true", help="Create, test and clean disposable resources")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--max-e2e-tests", type=int, default=15)
    parser.add_argument("--provider-mode", choices=("mock", "real"), default="real")
    parser.add_argument("--gateway-url", help="Gateway base URL; local port-forward used in kind if omitted")
    parser.add_argument("--frontend-url", help="Browser GUI URL, default https://localhost:7443/gui/ in kind")
    parser.add_argument("--news-file", type=Path, default=ROOT / "tests/data/frontend-e2e/resources/cases/light-news.txt")
    parser.add_argument("--cert-file", type=Path, help="Hetzner mTLS client certificate path")
    parser.add_argument("--key-file", type=Path, help="Hetzner mTLS private key path")
    parser.add_argument("--ca-file", type=Path, help="Trusted public TLS CA for TEST")
    parser.add_argument("--activate-command-file", type=Path,
                        help="Private JSON argv for approved versioned OAuth-on deployment")
    parser.add_argument("--rollback-command-file", type=Path,
                        help="Private JSON argv for approved versioned OAuth-off deployment")
    args = parser.parse_args()
    args.state_dir = args.state_dir or Path.home() / ".s03-campaigns" / args.campaign
    args.manifest_file = args.manifest_file or args.state_dir / "manifest.json"
    args.accounts_file = args.accounts_file or args.state_dir / "accounts.json"
    args.admin_state_file = args.admin_state_file or args.state_dir / "admin-state.json"
    args.test_results_file = args.test_results_file or args.state_dir / "test-results.json"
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


def deployment_command_args(path: Path) -> list[str]:
    try:
        private_file(path)
    except FileNotFoundError as exc:
        raise RuntimeError(f"Deployment command file is missing: {path.name}") from exc
    try:
        argv = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Deployment command file is not valid JSON: {path.name}") from exc
    if not isinstance(argv, list) or not argv or not all(isinstance(item, str) and item for item in argv):
        raise RuntimeError("Deployment command must be a nonempty JSON argv array")
    return argv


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
        self.browser_proxy_url = ""
        self.collection_names = {"orders": "orders", "events": "events", "validations": "validations"}

    def plan_hash(self) -> str:
        args = self.args
        payload = {"schema": 1, "environment": args.environment, "context": args.context,
                   "campaign": args.campaign, "provider_mode": args.provider_mode,
                   "max_e2e_tests": args.max_e2e_tests,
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
            if (self.state.get("schema", 1) != 1
                    or self.state.get("campaign") != self.args.campaign
                    or self.state.get("context") != self.args.context
                    or self.state.get("environment") != self.args.environment):
                raise RuntimeError("Private journal belongs to another campaign or context")
        else:
            if self.args.phase == "cleanup":
                raise RuntimeError("Cleanup requires an existing private journal")
            self.state = {"schema": 1, "campaign": self.args.campaign, "context": self.args.context,
                          "environment": self.args.environment, "created_at": now(),
                          "orgs": {}, "users": {}, "integrations": {}, "orders": {},
                          "extra_orders": [],
                          "attempts": [], "phase": "new"}
            self.save()



    def deployment_command(self, path: Path) -> None:
        run_command(deployment_command_args(path), timeout=900)


    def preflight(self) -> None:
        args = self.args
        runtime = kubectl(args.context, "get", "configmap", "s03-runtime", "-n", "apis", "-o", "json")
        values = runtime.get("data") or {}
        expected_integration = "false" if args.environment == "hetzner" and args.phase == "prepare" else "true"
        self.check("SETUP-S03", values.get("S03_ENABLED") == "true"
                   and (args.phase == "cleanup" or values.get("S03_INTEGRATIONS_ENABLED") == expected_integration),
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
        self.check("SETUP-BUDGET", 0 <= args.max_e2e_tests <= 15,
                   f"E2E write ceiling={args.max_e2e_tests}")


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
    if args.phase == "all" and args.environment != "kind":
        raise ValueError("--phase all is only allowed in kind")
    if args.phase in ("prepare", "cleanup", "all") and not args.context:
        raise ValueError("Administrative phases require --context")
    if args.phase == "test" and args.context:
        raise ValueError("TEST does not accept a Kubernetes context")
    if args.environment == "kind" and args.context and args.context != "kind-trust-news":
        raise ValueError("kind requires kind-trust-news context")
    if args.environment == "hetzner" and args.context == "kind-trust-news":
        raise ValueError("Hetzner cannot use kind context")
    if args.phase == "prepare" and args.environment == "hetzner":
        if not args.activate_command_file or not args.rollback_command_file:
            raise ValueError("Hetzner PREPARE needs approved OAuth-on and OAuth-off commands")
        deployment_command_args(args.activate_command_file)
        deployment_command_args(args.rollback_command_file)
    if args.phase == "cleanup" and args.environment == "hetzner":
        if not args.rollback_command_file:
            raise ValueError("Hetzner CLEANUP needs the approved OAuth-off command")
        deployment_command_args(args.rollback_command_file)
    if args.phase in ("prepare", "cleanup", "all") and args.apply is False:
        return
    if args.phase == "test" and args.apply:
        raise ValueError("TEST has no administrative --apply operation")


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


def export_accounts(args: argparse.Namespace, admin: Campaign) -> None:
    accounts = {"schema": 1, "campaign_id": args.campaign, "environment": args.environment,
                "gui": {}, "oauth": {}}
    for alias, row in admin.state["users"].items():
        password = admin.prepare_browser_user(alias)
        accounts["gui"][alias] = {"username": row["username"], "password": password,
                                   "org_id": row["org_id"], "news_generation_limit": 1}
    for alias, row in admin.state["integrations"].items():
        path = ROOT / "secrets/clients" / f"api-{row['integration_id']}.json"
        private_file(path)
        credentials = json.loads(path.read_text(encoding="utf-8"))
        accounts["oauth"][alias] = {"client_id": credentials["client_id"],
                                     "client_secret": credentials["client_secret"],
                                     "org_id": row["org_id"], "news_generation_limit": 1}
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
                           "extra_orders": [], "attempts": [], "phase": "new"}
        admin.preflight()
        if not args.apply:
            print(f"PREPARE_PLAN sha256={admin.plan_hash()} status=READY")
            return
        if admin.state.get("phase") != "new":
            raise RuntimeError("PREPARE already started; run CLEANUP or inspect private journal")
        runtime = kubectl(args.context, "get", "configmap", "s03-runtime", "-n", "apis", "-o", "json")
        admin.state["original_flags"] = {key: (runtime.get("data") or {}).get(key)
                                         for key in ("S03_ENABLED", "S03_INTEGRATIONS_ENABLED",
                                                     "BLOCKCHAIN_ENABLED")}
        admin.save()
        admin.connect()
        admin.create()
        export_accounts(args, admin)
        if args.environment == "hetzner":
            if not args.activate_command_file:
                raise RuntimeError("Approved OAuth-on command is required")
            admin.deployment_command(args.activate_command_file)
            runtime = kubectl(args.context, "get", "configmap", "s03-runtime", "-n", "apis", "-o", "json")
            if (runtime.get("data") or {}).get("S03_INTEGRATIONS_ENABLED") != "true":
                raise RuntimeError("OAuth-on rollout is not effective")
        admin.state["phase"] = "prepared"
        admin.save()
        print(f"PREPARE_RESULT READY manifest={args.manifest_file} accounts={args.accounts_file} admin={args.admin_state_file}")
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
    rollback_ok = args.environment == "kind"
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
        if args.apply and args.environment == "hetzner" and args.rollback_command_file:
            try:
                admin.deployment_command(args.rollback_command_file)
                runtime = kubectl(args.context, "get", "configmap", "s03-runtime", "-n", "apis", "-o", "json")
                original = admin.state.get("original_flags") or {}
                rollback_ok = all((runtime.get("data") or {}).get(key) == value for key, value in original.items())
                rollback_ok = rollback_ok and original.get("S03_INTEGRATIONS_ENABLED") == "false"
                if not rollback_ok:
                    raise RuntimeError("OAuth-off state not observed after rollback")
            except Exception:
                admin.report["checks"].append({"id": "ROLLBACK-01", "status": "FAILED", "utc": now(),
                                               "detail": "OAuth-off rollout failed"})
        admin.stack.close()
        if args.apply:
            clean = admin.state.get("phase") == "clean"
            status = "PASS" if clean and rollback_ok and failure is None else "FAILED"
            write_json(args.state_dir / "cleanup-results.json", {"schema": 1, "campaign_id": args.campaign,
                       "environment": args.environment, "finished_at": now(), "status": status,
                       "cleanup_complete": clean, "rollback_verified": rollback_ok,
                       "error_type": failure})
            test_status = "NOT RUN"
            e2e_reserved = None
            if args.test_results_file.exists():
                private_file(args.test_results_file)
                result = json.loads(args.test_results_file.read_text(encoding="utf-8"))
                if result.get("campaign_id") == args.campaign:
                    test_status = result.get("outcome", "NOT RUN")
                    e2e_reserved = result.get("budget_reserved")
            write_json(args.state_dir / "final-report.json", {"schema": 1, "campaign_id": args.campaign,
                       "environment": args.environment, "prepare_complete": bool(admin.state.get("orgs")),
                       "test_status": test_status, "cleanup_status": status,
                       "max_e2e_tests": args.max_e2e_tests, "e2e_reserved": e2e_reserved,
                       "checks": admin.report["checks"], "finished_at": now()})
            if status == "PASS":
                args.accounts_file.unlink(missing_ok=True)
    if not rollback_ok or failure:
        raise RuntimeError("CLEANUP or rollback needs operator review; see cleanup-results.json")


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
        else:
            try:
                prepare(args)
                if args.apply:
                    ingress = Campaign(args)
                    try:
                        if not args.frontend_url:
                            args.frontend_url = ingress.start_kind_ingress()
                        external_test(args)
                    finally:
                        ingress.stack.close()
            finally:
                if args.apply:
                    cleanup_phase(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
