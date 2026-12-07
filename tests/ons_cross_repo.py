"""Compare SDK casing implementations with an explicit independent ONS checkout.

Run after ``npm run build``: ``python tests/ons_cross_repo.py C:/dev/ons``.
This is a test-only integration; the SDK does not require a sibling checkout.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import yaml

from governance_commons.ons import CASING_RULES, ONS_SPEC_VERSION, validate_name

EXPECTED_SPEC_SHA256 = "98b308dc77d907b5f7c40ea0bb5f46dbaa6a384e7631e7c0850a8a0e6bf72e8b"


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: python tests/ons_cross_repo.py PATH_TO_ONS_REPO")
    spec_path = Path(sys.argv[1]).resolve() / "ons.yaml"
    source = spec_path.read_bytes()
    digest = hashlib.sha256(source).hexdigest()
    assert digest == EXPECTED_SPEC_SHA256, (digest, EXPECTED_SPEC_SHA256)
    spec = yaml.safe_load(source)
    version = spec["specification"]["version"]
    assert version == ONS_SPEC_VERSION, (version, ONS_SPEC_VERSION)
    canonical = {rule["domain"]: rule for rule in spec["casing_rules"]}
    python_rules = {rule.domain: rule for rule in CASING_RULES}
    assert canonical.keys() == python_rules.keys(), (canonical.keys(), python_rules.keys())

    sdk_root = Path(__file__).resolve().parents[1]
    node_code = (
        "import('./dist/esm/ons.js').then(m => "
        "console.log(JSON.stringify({version:m.ONS_SPEC_VERSION,"
        "rules:m.CASING_RULES.map(r=>({domain:r.domain,pattern:r.pattern.source,rule:r.rule}))})))"
    )
    js = json.loads(subprocess.check_output(
        ["node", "--input-type=module", "-e", node_code], cwd=sdk_root, text=True
    ))
    assert js["version"] == version, (js["version"], version)
    js_rules = {rule["domain"]: rule for rule in js["rules"]}
    assert canonical.keys() == js_rules.keys(), (canonical.keys(), js_rules.keys())

    for domain, rule in canonical.items():
        assert python_rules[domain].rule == js_rules[domain]["rule"] == rule["rule"], domain
        assert python_rules[domain].pattern.pattern == js_rules[domain]["pattern"] == rule["pattern"], domain
        for candidate in rule["examples"]["valid"]:
            assert validate_name(domain, candidate).valid, (domain, candidate)
        for candidate in rule["examples"]["invalid"]:
            assert not validate_name(domain, candidate).valid, (domain, candidate)

    print(f"ONS {version}: {len(canonical)} casing domains match SDK Python and TypeScript; ons.yaml sha256={digest}")


if __name__ == "__main__":
    main()
