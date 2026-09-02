"""Tests for all gates."""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from gates import check_deploy_target, check_for_secrets, check_for_placeholders
from gates.placeholder_detector import reset_strikes


# --- Deploy Gate ---

def test_deploy_gate_no_deploy_command():
    ok, reason = check_deploy_target("Bash", {"command": "echo hello"})
    assert ok and reason == ""

def test_deploy_gate_missing_allowlist():
    ok, reason = check_deploy_target(
        "Bash",
        {"command": "deploy --target production"},
        allowlist_path="/nonexistent/.deploy-targets",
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
            allowlist_path=f.name,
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
            allowlist_path=f.name,
        )
        assert not ok
        assert "production" in reason
    Path(f.name).unlink()

def test_deploy_gate_skips_non_bash():
    ok, reason = check_deploy_target("Edit", {"file_path": "test.py"})
    assert ok

def test_deploy_gate_blocks_no_target_flag():
    ok, reason = check_deploy_target(
        "Bash", {"command": "deploy --source-dir app/"})
    assert not ok
    assert "no target flag" in reason.lower()

def test_deploy_gate_catches_equals_form():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
        f.write("staging\n")
        f.flush()
        ok, _ = check_deploy_target(
            "Bash",
            {"command": "deploy --target=production"},
            allowlist_path=f.name,
        )
        assert not ok
    Path(f.name).unlink()

def test_deploy_gate_checks_all_targets_in_chain():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
        f.write("staging\n")
        f.flush()
        ok, _ = check_deploy_target(
            "Bash",
            {"command": "deploy --target staging && deploy --target prod"},
            allowlist_path=f.name,
        )
        assert not ok
    Path(f.name).unlink()

def test_deploy_gate_ignores_git_push():
    ok, reason = check_deploy_target("Bash", {"command": "git push origin main"})
    assert ok and reason == ""

def test_deploy_gate_chained_git_push_does_not_exempt_deploy():
    ok, reason = check_deploy_target(
        "Bash",
        {"command": "git push origin main && deploy --source-dir app/"})
    assert not ok

def test_deploy_gate_pipe_does_not_exempt_deploy():
    ok, _ = check_deploy_target(
        "Bash",
        {"command": "git push origin main | deploy --target production"})
    assert not ok

def test_deploy_gate_background_does_not_exempt_deploy():
    ok, _ = check_deploy_target(
        "Bash",
        {"command": "git push origin main & deploy --target production"})
    assert not ok

def test_deploy_gate_allows_commit_mentioning_deploy():
    ok, _ = check_deploy_target(
        "Bash", {"command": 'git commit -m "fix deploy script"'})
    assert ok


# --- Secret Scanner ---

def test_secret_scanner_clean_command():
    ok, reason = check_for_secrets("Bash", {"command": "echo hello"})
    assert ok

def test_secret_scanner_catches_bearer():
    token = "sk-" + "a" * 30
    ok, reason = check_for_secrets(
        "Bash",
        {"command": f"curl -H 'Authorization: Bearer {token}'"},
    )
    assert not ok

def test_secret_scanner_catches_api_key():
    key_val = "super_secret_" + "x" * 10
    cmd = f'curl -H \'api_key="{key_val}"\''
    ok, reason = check_for_secrets("Bash", {"command": cmd})
    assert not ok

def test_secret_scanner_catches_unquoted_assignment():
    ok, _ = check_for_secrets(
        "Bash", {"command": "export API_KEY=8f3a9c2b1d4e6f7a8b9c0d1e2f3a4b5c"})
    assert not ok

def test_secret_scanner_catches_anthropic_key():
    ok, _ = check_for_secrets(
        "Bash", {"command": "export KEY=sk-ant-api03-" + "A" * 40})
    assert not ok

def test_secret_scanner_catches_openai_project_key():
    ok, _ = check_for_secrets(
        "Bash", {"command": "export KEY=sk-proj-" + "a" * 30})
    assert not ok

def test_secret_scanner_allows_env_ref():
    ok, reason = check_for_secrets(
        "Bash", {"command": 'password="${DB_PASSWORD}"'})
    assert ok

def test_secret_scanner_allows_powershell_env():
    ok, reason = check_for_secrets(
        "Bash", {"command": 'token="$env:API_TOKEN"'})
    assert ok

def test_secret_scanner_allows_os_environ_get():
    ok, _ = check_for_secrets(
        "Write", {"content": 'api_key = os.environ.get("API_KEY")'})
    assert ok

def test_secret_scanner_blocks_literal_with_dollar():
    ok, reason = check_for_secrets(
        "Bash", {"command": 'password="Xy$abc90123456"'})
    assert not ok

def test_secret_scanner_scans_file_writes():
    secret = "sk-" + "a" * 30
    ok, reason = check_for_secrets(
        "Write", {"content": f"key = '{secret}'"})
    assert not ok

def test_secret_scanner_no_secret_echo():
    token = "sk-" + "a" * 30
    ok, reason = check_for_secrets(
        "Bash", {"command": f"curl -H 'Bearer {token}'"})
    assert not ok
    assert token not in reason

def test_secret_scanner_catches_aws_key():
    ok, reason = check_for_secrets(
        "Bash", {"command": "export AWS_KEY=AKIAIOSFODNN7EXAMPLE"})
    assert not ok

def test_secret_scanner_catches_private_key():
    ok, reason = check_for_secrets(
        "Write", {"content": "-----BEGIN RSA PRIVATE KEY-----"})
    assert not ok

def test_secret_scanner_scans_multi_edit():
    secret = "sk-" + "a" * 30
    ok, reason = check_for_secrets(
        "MultiEdit", {"edits": [{"new_string": f"key = '{secret}'"}]})
    assert not ok


# --- Placeholder Detector ---

def test_placeholder_advisory_then_block():
    reset_strikes()
    placeholder_1 = "[" + "TODO: paste the endpoint here" + "]"
    placeholder_2 = "[" + "TODO: add the config value" + "]"

    ok, reason = check_for_placeholders("Edit", {"new_string": placeholder_1})
    assert ok
    assert "WARNING" in reason
    assert "Strike 1" in reason

    ok, reason = check_for_placeholders("Edit", {"new_string": placeholder_2})
    assert not ok
    assert "strike" in reason.lower()
    reset_strikes()

def test_placeholder_skips_clean_content():
    reset_strikes()
    ok, reason = check_for_placeholders(
        "Edit", {"new_string": "This is normal content with no placeholders."})
    assert ok and reason == ""

def test_placeholder_skips_non_edit():
    cmd = "[" + "TODO: paste here" + "]"
    ok, reason = check_for_placeholders("Bash", {"command": cmd})
    assert ok

def test_placeholder_skips_exempt_paths():
    reset_strikes()
    placeholder = "[" + "TODO: paste the value here" + "]"
    ok, reason = check_for_placeholders(
        "Edit", {"file_path": "/project/tests/test_data.py",
                 "new_string": placeholder})
    assert ok and reason == ""
    reset_strikes()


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
