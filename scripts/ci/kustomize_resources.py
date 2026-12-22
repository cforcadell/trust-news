"""Read rendered Kubernetes resources using the repository's Kustomize settings."""

import subprocess

import yaml


def render(overlay):
    result = subprocess.run(
        ["kubectl", "kustomize", "--load-restrictor", "LoadRestrictionsNone", overlay],
        check=True, capture_output=True, text=True,
    )
    return [resource for resource in yaml.safe_load_all(result.stdout) if resource]
