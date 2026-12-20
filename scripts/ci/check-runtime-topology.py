#!/usr/bin/env python3
"""Check isolated SQLite journals in rendered and deployed Kubernetes consumers."""

import argparse
import json
import re
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

import yaml
from kustomize_resources import render


MOUNT_PATH = "/var/lib/trustnews/runtime"
QUANTITY = re.compile(r"^([0-9]+(?:\.[0-9]+)?)(Ki|Mi|Gi|Ti|K|M|G|T)?$")
MULTIPLIER = {None: 1, "K": 1000, "M": 1000**2, "G": 1000**3, "T": 1000**4,
              "Ki": 1024, "Mi": 1024**2, "Gi": 1024**3, "Ti": 1024**4}


def bytes_for(value):
    match = QUANTITY.fullmatch(str(value))
    if not match:
        raise ValueError(f"unsupported storage quantity: {value}")
    return Decimal(match.group(1)) * MULTIPLIER[match.group(2)]


def kubectl_json(*args, missing_ok=False):
    command = ["kubectl", *args, "-o", "json"]
    if missing_ok:
        command.append("--ignore-not-found")
    result = subprocess.run(command, check=True, capture_output=True, text=True)
    resource = json.loads(result.stdout) if result.stdout.strip() else None
    return None if missing_ok and resource and not resource.get("kind") else resource


def journal_claim(deployment):
    name = deployment["metadata"]["name"]
    volumes = {volume["name"]: volume for volume in deployment["spec"]["template"]["spec"].get("volumes", [])}
    claims = set()
    for container in deployment["spec"]["template"]["spec"]["containers"]:
        for mount in container.get("volumeMounts", []):
            if mount.get("mountPath") != MOUNT_PATH:
                continue
            if mount.get("readOnly"):
                raise ValueError(f"{name}: journal mount is read-only")
            volume = volumes.get(mount["name"], {})
            claim = volume.get("persistentVolumeClaim", {}).get("claimName")
            if not claim:
                raise ValueError(f"{name}: journal mount has no PVC")
            claims.add(claim)
    if len(claims) != 1:
        raise ValueError(f"{name}: expected exactly one journal PVC, found {len(claims)}")
    return claims.pop()


def expected_topology(overlays):
    expected = {}
    owner_of_claim = {}
    for overlay in overlays:
        resources = render(overlay)
        deployments = [item for item in resources if item.get("kind") == "Deployment"]
        pvcs = {item["metadata"]["name"]: item for item in resources
                if item.get("kind") == "PersistentVolumeClaim"}
        if not deployments:
            raise ValueError(f"{overlay}: no Deployment was rendered")
        for deployment in deployments:
            name = deployment["metadata"]["name"]
            namespace = deployment["metadata"].get("namespace", "default")
            key = f"{namespace}/{name}"
            spec = deployment["spec"]
            if key in expected:
                raise ValueError(f"{key}: duplicate Deployment across overlays")
            if spec.get("replicas", 1) != 1 or spec.get("strategy", {}).get("type") != "Recreate":
                raise ValueError(f"{key}: journal consumer requires one replica and Recreate")
            claim = journal_claim(deployment)
            claim_key = f"{namespace}/{claim}"
            if claim_key in owner_of_claim:
                raise ValueError(f"{claim_key}: shared by {owner_of_claim[claim_key]} and {key}")
            owner_of_claim[claim_key] = key
            pvc = pvcs.get(claim)
            if not pvc:
                raise ValueError(f"{key}: {claim} is not declared in {overlay}")
            modes = pvc["spec"].get("accessModes", [])
            if not set(modes) & {"ReadWriteOnce", "ReadWriteOncePod"} or "ReadWriteMany" in modes:
                raise ValueError(f"{claim_key}: expected a single-writer access mode")
            requested = pvc["spec"].get("resources", {}).get("requests", {}).get("storage")
            if not requested or bytes_for(requested) <= 0:
                raise ValueError(f"{claim_key}: storage request is missing")
            expected[key] = {"namespace": namespace, "name": name, "claim": claim,
                             "requested": requested}
    return expected


def capture_before(expected, path):
    snapshot = {}
    for key, entry in expected.items():
        deployment = kubectl_json("get", "deployment", entry["name"], "-n", entry["namespace"], missing_ok=True)
        if deployment and journal_claim(deployment) != entry["claim"]:
            raise ValueError(f"{key}: existing journal PVC differs from the candidate; migration requires review")
        pvc = kubectl_json("get", "pvc", entry["claim"], "-n", entry["namespace"], missing_ok=True)
        if deployment and not pvc:
            raise ValueError(f"{key}: existing Deployment has no journal PVC")
        snapshot[key] = ({"claim_uid": pvc["metadata"]["uid"],
                          "volume_name": pvc["spec"].get("volumeName")}
                         if pvc else None)
    Path(path).write_text(json.dumps(snapshot, sort_keys=True) + "\n")


def check_live(expected, before=None):
    snapshot = json.loads(Path(before).read_text()) if before else {}
    for key, entry in expected.items():
        namespace, name, claim = entry["namespace"], entry["name"], entry["claim"]
        deployment = kubectl_json("get", "deployment", name, "-n", namespace)
        if not deployment:
            raise ValueError(f"{key}: active deployment is missing")
        if deployment["spec"].get("replicas", 1) != 1 or deployment["spec"].get("strategy", {}).get("type") != "Recreate":
            raise ValueError(f"{key}: live topology is not one replica with Recreate")
        if journal_claim(deployment) != claim:
            raise ValueError(f"{key}: live journal PVC differs from rendered manifest")
        if deployment.get("status", {}).get("readyReplicas", 0) != 1:
            raise ValueError(f"{key}: deployment has no ready replica")
        pvc = kubectl_json("get", "pvc", claim, "-n", namespace)
        if pvc.get("status", {}).get("phase") != "Bound":
            raise ValueError(f"{namespace}/{claim}: PVC is not Bound")
        modes = pvc.get("spec", {}).get("accessModes", [])
        if not set(modes) & {"ReadWriteOnce", "ReadWriteOncePod"} or "ReadWriteMany" in modes:
            raise ValueError(f"{namespace}/{claim}: live PVC is not single-writer")
        live_request = pvc.get("spec", {}).get("resources", {}).get("requests", {}).get("storage", "0")
        if bytes_for(live_request) < bytes_for(entry["requested"]):
            raise ValueError(f"{namespace}/{claim}: live storage request is below the manifest")
        if bytes_for(pvc.get("status", {}).get("capacity", {}).get("storage", "0")) < bytes_for(entry["requested"]):
            raise ValueError(f"{namespace}/{claim}: bound capacity is below the request")
        old = snapshot.get(key)
        if old and (old["claim_uid"] != pvc["metadata"]["uid"]
                    or (old["volume_name"] and old["volume_name"] != pvc["spec"].get("volumeName"))):
            raise ValueError(f"{namespace}/{claim}: PVC or backing volume changed during rollout")
        labels = deployment["spec"]["selector"].get("matchLabels", {})
        if not labels:
            raise ValueError(f"{key}: selector has no matchLabels")
        selector = ",".join(f"{field}={value}" for field, value in sorted(labels.items()))
        pods = kubectl_json("get", "pods", "-n", namespace, "-l", selector)["items"]
        ready = [pod for pod in pods if pod.get("status", {}).get("phase") == "Running"
                 and any(condition.get("type") == "Ready" and condition.get("status") == "True"
                         for condition in pod.get("status", {}).get("conditions", []))]
        if len(ready) != 1 or journal_claim({"metadata": {"name": name},
                                            "spec": {"template": {"spec": ready[0]["spec"]}}}) != claim:
            raise ValueError(f"{key}: expected one ready pod mounting {claim}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--overlay", action="append", required=True)
    parser.add_argument("--capture-before")
    parser.add_argument("--check-live", action="store_true")
    parser.add_argument("--compare-before")
    args = parser.parse_args()
    try:
        expected = expected_topology(args.overlay)
        if args.capture_before:
            capture_before(expected, args.capture_before)
        if args.check_live:
            check_live(expected, args.compare_before)
    except (OSError, KeyError, TypeError, ValueError, subprocess.CalledProcessError, yaml.YAMLError) as exc:
        print(f"ERROR: runtime topology gate: {exc}", file=sys.stderr)
        return 1
    print(f"Runtime topology gate: {len(expected)} isolated journal consumers checked"
          + (" against the cluster" if args.check_live else " in rendered manifests"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
