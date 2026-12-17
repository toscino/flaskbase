"""Deploy script for Google App Engine."""

import os
import re
import subprocess
import sys
from pathlib import Path

# Try to load python-dotenv if available
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


def resolve_deploy_yaml(explicit_path: str | None = None) -> str:
    """
    Choose App Engine config for deploy.

    Uses explicit_path if given, else app.production.yaml when present, else app.yaml.
    """
    if explicit_path:
        return explicit_path
    prod = Path("app.production.yaml")
    if prod.is_file():
        return str(prod)
    return "app.yaml"


def _strip_yaml_scalar(raw: str) -> str:
    """Strip inline YAML comments and surrounding quotes from a scalar value."""
    value = raw.strip()
    if value and value[0] in ("'", '"'):
        quote = value[0]
        end = value.find(quote, 1)
        if end != -1:
            return value[1:end].strip()
    if "#" in value:
        value = value.split("#", 1)[0].strip()
    return value.strip("'\" ")


def read_service_name(yaml_path: Path) -> str | None:
    """Read top-level `service:` from an App Engine yaml file, or None if unset."""
    text = yaml_path.read_text(encoding="utf-8")
    for line in text.splitlines():
        if not line or line[0].isspace() or line.startswith("#"):
            continue
        match = re.match(r"^service\s*:\s*(.+)$", line)
        if match:
            value = _strip_yaml_scalar(match.group(1))
            return value or None
    return None


def read_yaml_project_id(yaml_path: Path) -> str | None:
    """Read `GOOGLE_CLOUD_PROJECT` under `env_variables:` in an App Engine yaml file."""
    text = yaml_path.read_text(encoding="utf-8")
    in_env_vars = False
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if not line[0].isspace():
            in_env_vars = bool(re.match(r"^env_variables\s*:\s*(#.*)?$", line))
            continue
        if in_env_vars:
            match = re.match(r"^\s+GOOGLE_CLOUD_PROJECT\s*:\s*(.+)$", line)
            if match:
                value = _strip_yaml_scalar(match.group(1))
                return value or None
    return None


def format_app_url(project_id: str, service: str | None = None) -> str:
    """Return the App Engine URL for a project and optional non-default service."""
    if service and service != "default":
        return f"https://{service}-dot-{project_id}.appspot.com"
    return f"https://{project_id}.appspot.com"


def set_gcloud_project(required: bool = True, project_id: str | None = None) -> None:
    """Set the gcloud active project from explicit project_id or GOOGLE_CLOUD_PROJECT."""
    resolved = project_id or os.environ.get("GOOGLE_CLOUD_PROJECT")
    if not resolved:
        if required:
            print("ERROR: GOOGLE_CLOUD_PROJECT environment variable is required")
            sys.exit(1)
        return

    print(f"Setting project to: {resolved}")
    try:
        result = subprocess.run(
            f"gcloud config set project {resolved}",
            capture_output=True,
            text=True,
            check=False,
            shell=True  # Use shell=True on Windows
        )
        # Only print stderr if there's an actual error
        if result.returncode != 0:
            for line in result.stderr.splitlines():
                if "quota" not in line.lower():
                    print(line)
    except FileNotFoundError:
        print("ERROR: gcloud CLI not found. Please install Google Cloud SDK.")
        sys.exit(1)


def main(yaml_path: str | None = None, allow_default: bool = False) -> None:
    """Main entry point for deploy script."""
    chosen = resolve_deploy_yaml(yaml_path)
    deploy_file = Path(chosen)
    if not deploy_file.is_file():
        print(f"ERROR: App Engine config not found: {deploy_file}")
        sys.exit(1)

    # Prefer GOOGLE_CLOUD_PROJECT from deploy yaml, fall back to environment (.env)
    project_id = read_yaml_project_id(deploy_file) or os.environ.get("GOOGLE_CLOUD_PROJECT")
    if not project_id:
        print(f"ERROR: GOOGLE_CLOUD_PROJECT must be set in {deploy_file} (env_variables) or .env")
        sys.exit(1)

    service = read_service_name(deploy_file)
    is_default_service = not service or service == "default"
    if is_default_service and not allow_default:
        print(f"ERROR: Refusing to deploy to the 'default' App Engine service ({deploy_file}).")
        print("  Add 'service: <name>' to your deploy yaml to deploy as a named service,")
        print("  or re-run with --allow-default if you intentionally want to deploy 'default'.")
        sys.exit(1)

    service_label = service or "default"

    print("\n" + "=" * 60)
    print("   Flask App - Deployment")
    print("=" * 60 + "\n")

    # Set the correct project
    set_gcloud_project(required=True, project_id=project_id)

    print(f"\nDeploying service '{service_label}' to project '{project_id}' ({deploy_file})...\n")

    # Deploy to App Engine
    try:
        subprocess.run(
            f"gcloud app deploy {deploy_file} --quiet",
            check=True,
            shell=True  # Use shell=True on Windows
        )

        live_url = format_app_url(project_id, service)
        print("\n" + "=" * 60)
        print("   Deployment Complete!")
        print("=" * 60 + "\n")
        print(f"Your app is live at: {live_url}\n")

    except subprocess.CalledProcessError:
        print("\nERROR: Deployment failed.")
        sys.exit(1)
