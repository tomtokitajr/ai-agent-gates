"""Basic tests for all three gates."""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from gates import check_deploy_target, check_for_secrets, check_for_placeholders
from gates.placeholder_detector import reset_strikes


def test_deploy_gate_no_deploy_command():
    ok, reason = check_deploy_target("Bash", {"command": "echo hello"})
    assert ok and reason == ""

def test_deploy_gate_missing_allowlist():
    ok, reason = check_deploy_target(
        "Bash",
        {"command": "deploy --target production"},
        allowlist_path="/nonexistent/.deploy-targets"
    )
    assert not ok
    assert "No .deploy-targets" in reason

def test_deploy_gate_allowed_target():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
        f.write("staging\nproduction\n")
        f.flush()
        ok, reason = check_deploy_target(
            "Bash",
            {"command": "deploy --target staging"},
            allowlist_path=f.name
        )
        assert ok
    Path(f.name).unlink()

def test_deploy_gate_blocked_target():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
        f.write("staging\n")
        f.flush()
        ok, reason = check_deploy_target(
            "Bash",
            {"command": "deploy --target production"},
            allowlist_path=f.name
        )
        assert not ok
        assert "production" in reason
    Path(f.name).unlink()

def test_deploy_gate_skips_non_bash():
    ok, reason = check_deploy_target("Edit", {"file_path": "test.py"})
    assert ok

def test_secret_scanner_clean_command():
    ok, reason = check_for_secrets("Bash", {"command": "echo hello"})
    assert ok

def test_secret_scanner_catches_bearer():
    token = "sk-" + "a" * 30
    ok, reason = check_for_secrets(
        "Bash",
        {"command": f"curl -H 'Bearer {token}'"}
    )
    assert not ok

def test_secret_scanner_catches_api_key():
    # Build the pattern at runtime to avoid triggering write gates
    key_val = "super_secret_" + "x" * 10
    cmd = f'curl -H \'api_key="{key_val}"\''
    ok, reason = check_for_secrets("Bash", {"command": cmd})
    assert not ok

def test_secret_scanner_skips_non_bash():
    ok, reason = check_for_secrets("Write", {"content": "sk-" + "a" * 30})
    assert ok

def test_placeholder_advisory_then_block():
    reset_strikes()
    # Build placeholder strings at runtime
    placeholder_1 = "[" + "TODO: paste the endpoint here" + "]"
    placeholder_2 = "[" + "TODO: add the config value" + "]"

    # Strike 1: advisory (allowed with warning)
    ok, reason = check_for_placeholders("Edit", {"new_string": placeholder_1})
    assert ok
    assert "WARNING" in reason
    assert "Strike 1" in reason

    # Strike 2: blocked
    ok, reason = check_for_placeholders("Edit", {"new_string": placeholder_2})
    assert not ok
    assert "strike" in reason.lower()
    reset_strikes()

def test_placeholder_skips_clean_content():
    reset_strikes()
    ok, reason = check_for_placeholders(
        "Edit", {"new_string": "This is normal content with no placeholders."}
    )
    assert ok and reason == ""

def test_placeholder_skips_non_edit():
    cmd = "[" + "TODO: paste here" + "]"
    ok, reason = check_for_placeholders("Bash", {"command": cmd})
    assert ok


if __name__ == "__main__":
    tests = [v for k, v in globals().items() if k.startswith("test_")]
    passed = 0
    failed = 0
    for test in tests:
        try:
            test()
            print(f"  PASS  {test.__name__}")
            passed += 1
        except AssertionError as e:
            print(f"  FAIL  {test.__name__}: {e}")
            failed += 1
        except Exception as e:
            print(f"  ERROR {test.__name__}: {e}")
            failed += 1
    print(f"\n{passed} passed, {failed} failed")
    sys.exit(1 if failed else 0)
