#!/usr/bin/env python3
"""Generate the OpenClash overwrite module from Direct-Final.conf only."""
import argparse
import ipaddress
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "Direct-Final.conf"
OUTPUT = ROOT / "Shadowrocket-Rules.conf"
IP_TYPES = {"IP-CIDR", "IP-CIDR6", "GEOIP"}
SUPPORTED = IP_TYPES | {"DOMAIN", "DOMAIN-SUFFIX", "DOMAIN-KEYWORD", "FINAL"}


def convert(source: str) -> str:
    output = ["[YAML]", "rules!:"]
    active = found = final = False
    for number, raw in enumerate(source.lstrip("\ufeff").splitlines(), 1):
        line = raw.strip()
        if line.startswith("[") and line.endswith("]"):
            if line == "[Rule]":
                if found:
                    raise ValueError("Duplicate [Rule] section")
                found = active = True
            else:
                active = False
            continue
        if not active:
            continue
        if not line or line.startswith("#"):
            output.append("  " + raw if line else "")
            continue
        if final:
            raise ValueError(f"Line {number}: rule after FINAL")
        # Preserve whitespace-delimited inline comments outside the YAML scalar.
        parts = re.split(r"(\s+#.*)$", raw, maxsplit=1)
        fields = [value.strip() for value in parts[0].split(",")]
        kind = fields[0]
        if kind not in SUPPORTED or any(not value for value in fields):
            raise ValueError(f"Line {number}: unsupported or empty rule: {line}")
        policy_index = 1 if kind == "FINAL" else 2
        allowed_lengths = {2} if kind == "FINAL" else ({3, 4} if kind in IP_TYPES else {3})
        if len(fields) not in allowed_lengths:
            raise ValueError(f"Line {number}: unexpected fields: {line}")
        if len(fields) == 4 and fields[3] != "no-resolve":
            raise ValueError(f"Line {number}: unsupported option: {fields[3]}")
        if fields[policy_index] not in {"DIRECT", "REJECT", "PROXY"}:
            raise ValueError(f"Line {number}: unsupported policy: {fields[policy_index]}")
        if kind in {"IP-CIDR", "IP-CIDR6"}:
            network = ipaddress.ip_network(fields[1], strict=False)
            if network.version != (4 if kind == "IP-CIDR" else 6):
                raise ValueError(f"Line {number}: wrong IP version")
        if fields[policy_index] == "PROXY":
            fields[policy_index] = "Residential"
        if kind == "FINAL":
            fields[0] = "MATCH"
            final = True
        elif kind in IP_TYPES and fields[2] == "DIRECT" and len(fields) == 3:
            fields.append("no-resolve")
        # JSON strings are YAML-compatible and protect #, colon and quote values.
        output.append("  - " + json.dumps(",".join(fields), ensure_ascii=False)
                      + (parts[1] if len(parts) > 1 else ""))
    if not found or not final:
        raise ValueError("Expected one [Rule] section ending in FINAL")
    return "\n".join(output) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail if output is stale")
    args = parser.parse_args()
    generated = convert(SOURCE.read_text(encoding="utf-8"))
    if args.check:
        if not OUTPUT.exists() or OUTPUT.read_bytes() != generated.encode("utf-8"):
            parser.exit(1, "Shadowrocket-Rules.conf is stale; run scripts/generate_openclash.py\n")
    else:
        OUTPUT.write_bytes(generated.encode("utf-8"))
    print(f"Validated {sum(line.startswith('  - ') for line in generated.splitlines())} rules")


if __name__ == "__main__":
    main()
