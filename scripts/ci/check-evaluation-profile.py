#!/usr/bin/env python3
"""Check that a rendered deployment profile reaches every selected consumer."""

import argparse
import subprocess
import sys

import yaml


def render(overlay):
    result = subprocess.run(
        ["kubectl", "kustomize", "--load-restrictor", "LoadRestrictionsNone", overlay],
        check=True, capture_output=True, text=True,
    )
    return list(yaml.safe_load_all(result.stdout))


def check(runtime_overlay, consumer_overlays, *, configmap, key, value):
    runtime = [resource for resource in render(runtime_overlay)
               if resource and resource.get("kind") == "ConfigMap"
               and resource.get("metadata", {}).get("name") == configmap]
    if len(runtime) != 1 or runtime[0].get("data", {}).get(key) != value:
        raise ValueError(f"{runtime_overlay}: {configmap} must set {key}={value}")

    for overlay in consumer_overlays:
        deployments = [resource for resource in render(overlay)
                       if resource and resource.get("kind") == "Deployment"]
        if not deployments:
            raise ValueError(f"{overlay}: no Deployment was rendered")
        for deployment in deployments:
            name = deployment["metadata"]["name"]
            containers = deployment["spec"]["template"]["spec"]["containers"]
            consumers = []
            for container in containers:
                refs = [source.get("configMapRef", {}).get("name")
                        for source in container.get("envFrom", [])]
                if configmap not in refs:
                    continue
                consumers.append(container["name"])
                if any(env.get("name") == key for env in container.get("env", [])):
                    raise ValueError(f"{overlay}: {name}/{container['name']} overrides {key}")
            if not consumers:
                raise ValueError(f"{overlay}: {name} has no container loading {configmap}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime-overlay", required=True)
    parser.add_argument("--consumer-overlay", action="append", required=True)
    parser.add_argument("--configmap", default="s03-runtime")
    parser.add_argument("--key", default="EVALUATION_POLICY_PROFILE")
    parser.add_argument("--value", default="prod")
    args = parser.parse_args()
    try:
        check(args.runtime_overlay, args.consumer_overlay,
              configmap=args.configmap, key=args.key, value=args.value)
    except (OSError, subprocess.CalledProcessError, ValueError, yaml.YAMLError) as exc:
        print(f"ERROR: evaluation profile CI gate: {exc}", file=sys.stderr)
        return 1
    print(f"Evaluation profile CI gate: {args.key}={args.value} reaches all selected deployments")
    return 0


if __name__ == "__main__":
    sys.exit(main())
