#!/usr/bin/env python3

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


OPTIONS_FILE = Path("/data/options.json")
CONFIG_DIR = Path("/data/letsencrypt")
LIVE_DIR = CONFIG_DIR / "live"


def read_options():
    if not OPTIONS_FILE.is_file():
        raise SystemExit("Missing /data/options.json")
    with OPTIONS_FILE.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def add_certbot_argument(arguments, name, value):
    if value not in (None, "", False, [], {}):
        arguments.extend([name, str(value)])


def certificate_output_path(filename, ssl_directory, working_directory=None):
    value = str(filename).replace("\\", "/")
    path = Path(value)
    if not path.is_absolute() and path.parent == Path("."):
        path = Path(ssl_directory) / path
    elif not path.is_absolute():
        path = (working_directory or Path.cwd()) / path
    return path.resolve()


def find_certificate_lineage(domains, live_dir=LIVE_DIR):
    cert_name = domains[0].removeprefix("*.")
    preferred = live_dir / cert_name
    candidates = [preferred]
    candidates.extend(sorted(live_dir.glob(cert_name + "-[0-9]*")))

    for candidate in candidates:
        if (candidate / "fullchain.pem").is_file() and (candidate / "privkey.pem").is_file():
            return candidate

    raise FileNotFoundError(
        f"Certificate lineage for {domains[0]} was not found in {live_dir}"
    )


def copy_certificate_files(
    lineage_dir, keyfile, certfile, ssl_directory, working_directory=None
):
    outputs = (
        (
            lineage_dir / "privkey.pem",
            certificate_output_path(keyfile, ssl_directory, working_directory),
            0o600,
        ),
        (
            lineage_dir / "fullchain.pem",
            certificate_output_path(certfile, ssl_directory, working_directory),
            0o644,
        ),
    )

    for source, destination, mode in outputs:
        if not source.is_file():
            raise FileNotFoundError(f"Certificate output source is missing: {source}")

        destination.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as temporary:
            temporary_path = Path(temporary.name)

        try:
            shutil.copyfile(source, temporary_path)
            os.chmod(temporary_path, mode)
            os.replace(temporary_path, destination)
        finally:
            temporary_path.unlink(missing_ok=True)

        print(f"Copied certificate file to {destination}", flush=True)


def main():
    options = read_options()
    domains = options.get("domains") or []
    if not domains:
        raise SystemExit("At least one domain is required")

    arguments = [
        "certbot",
        "certonly",
        "--non-interactive",
        "--agree-tos",
        "--keep-until-expiring",
    ]

    add_certbot_argument(arguments, "--email", options.get("email"))
    add_certbot_argument(arguments, "--server", options.get("acme_server"))
    add_certbot_argument(arguments, "--preferred-chain", "ISRG Root X1")

    for domain in domains:
        arguments.extend(["--domain", domain])

    key_type = options.get("key_type")
    if key_type:
        arguments.extend(["--key-type", key_type])
    elliptic_curve = options.get("elliptic_curve")
    if elliptic_curve:
        arguments.extend(["--elliptic-curve", elliptic_curve])

    if options.get("verbose"):
        arguments.append("--verbose")
    if options.get("dry_run"):
        arguments.append("--dry-run")
    if options.get("test_cert"):
        arguments.append("--test-cert")
    if options.get("force_renew"):
        arguments.append("--force-renewal")

    add_certbot_argument(arguments, "--eab-kid", options.get("eab_kid"))
    add_certbot_argument(arguments, "--eab-hmac-key", options.get("eab_hmac_key"))

    challenge = options.get("challenge", "http")
    if challenge == "http":
        arguments.extend(["--authenticator", "standalone", "--preferred-challenges", "http"])
    else:
        dns = options.get("dns") or {}
        provider = dns.get("provider")
        if not provider:
            raise SystemExit("dns.provider is required for DNS challenges")

        if provider == "dns-azure":
            credential_file = dns.get("azure_config")
            if not credential_file:
                raise SystemExit("dns.azure_config is required for dns-azure")
            if not os.path.isabs(credential_file):
                credential_file = "/share/" + credential_file
            arguments.extend([
                "--authenticator",
                "dns-azure",
                "--dns-azure-credentials",
                credential_file,
            ])
        else:
            lego_provider = provider[4:] if provider.startswith("dns-") else provider
            credentials = ["dns_multi_provider = " + lego_provider]

            if lego_provider == "lego" and dns.get("lego_provider"):
                credentials[0] = "dns_multi_provider = " + dns["lego_provider"]

            azure_values = {
                "azure_auth_method": "AZURE_AUTH_METHOD",
                "azure_client_certificate_path": "AZURE_CLIENT_CERTIFICATE_PATH",
                "azure_client_id": "AZURE_CLIENT_ID",
                "azure_client_secret": "AZURE_CLIENT_SECRET",
                "azure_environment": "AZURE_ENVIRONMENT",
                "azure_resource_group": "AZURE_RESOURCE_GROUP",
                "azure_subscription_id": "AZURE_SUBSCRIPTION_ID",
                "azure_tenant_id": "AZURE_TENANT_ID",
                "azure_zone_name": "AZURE_ZONE_NAME",
            }
            if lego_provider == "azuredns":
                for option_name, environment_name in azure_values.items():
                    value = dns.get(option_name)
                    if value not in (None, "", False):
                        credentials.append(
                            environment_name + '="' + str(value).replace('"', '\\"') + '"'
                        )
                if dns.get("azure_private_zone"):
                    credentials.append('AZURE_PRIVATE_ZONE="true"')
            elif lego_provider == "lego" and dns.get("lego_env"):
                credentials.extend(str(item) for item in dns["lego_env"])
            else:
                for name, value in dns.items():
                    if name in ("provider", "lego_provider", "lego_env", "propagation_seconds"):
                        continue
                    if value not in (None, "", False, [], {}):
                        environment_name = name.upper()
                        credentials.append(
                            environment_name + '="' + str(value).replace('"', '\\"') + '"'
                        )

            propagation_seconds = dns.get("propagation_seconds")
            if propagation_seconds:
                prefix = dns.get("lego_provider", lego_provider).upper().replace("-", "_")
                credentials.append(
                    prefix + "_PROPAGATION_TIMEOUT=" + '"' + str(propagation_seconds) + '"'
                )

            credentials_file = Path("/data/dns-multi.ini")
            credentials_file.write_text("\n".join(credentials) + "\n", encoding="utf-8")
            os.chmod(credentials_file, 0o600)
            arguments.extend([
                "--authenticator",
                "dns-multi",
                "--dns-multi-credentials",
                str(credentials_file),
            ])

    root_ca = options.get("acme_root_ca_cert")
    if root_ca:
        ca_file = Path("/data/acme-root-ca.pem")
        ca_file.write_text(root_ca, encoding="utf-8")

    keyfile = options.get("keyfile", "privkey.pem")
    certfile = options.get("certfile", "fullchain.pem")
    ssl_directory = options.get("ssl_directory", "/ssl")
    arguments.extend([
        "--config-dir", str(CONFIG_DIR),
        "--work-dir", "/data/work",
        "--logs-dir", "/data/log",
    ])

    print("Starting certificate operation", flush=True)
    result = subprocess.run(arguments, check=False)
    if result.returncode != 0:
        return result.returncode

    if not options.get("dry_run"):
        lineage = find_certificate_lineage(domains)
        copy_certificate_files(lineage, keyfile, certfile, ssl_directory)
    return 0


if __name__ == "__main__":
    sys.exit(main())
