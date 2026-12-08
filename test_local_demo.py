import importlib.util
from pathlib import Path
import subprocess
import sys

spec = importlib.util.spec_from_file_location("app", Path(__file__).parents[1] / "app.py")
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)


def test_gate_available_empty_and_dict_response():
    assert app.memory_gate(app.MockResult(items=[{"content": "x"}])) == "available"
    assert app.memory_gate(app.MockResult()) == "empty"
    assert app.memory_gate({"items": [{"content": "x"}]}) == "available"


def test_gate_visibility_precedes_records():
    result = app.MockResult(items=[{"content": "old"}], visibility={"state": "processing"})
    assert app.memory_gate(result) == "held"


def test_gate_scope_and_decision_and_passthrough():
    assert app.memory_gate(app.MockResult(scope={"needed": True})) == "scope_required"
    assert app.memory_gate(app.MockResult(decisions=[{"choice": "A"}])) == "choice_required"
    assert app.memory_gate(app.MockResult(passthrough=True)) == "bypassed"


def test_mock_write_and_retrieve_is_scoped_to_owner():
    memory = app.MockMemory()
    app.do_write(memory, "synthetic-atlas-user-001")
    result = app.do_retrieve(memory, "synthetic-atlas-user-001")
    assert result["status"] == "context_available"
    assert "bullet points" in result["context"]
    other_owner = app.do_retrieve(memory, "different-synthetic-user")
    assert other_owner["status"] == "memory_unavailable"


def test_mock_timeout_fallback_does_not_reuse_memory():
    memory = app.MockMemory()
    app.do_write(memory, "synthetic-atlas-user-001")
    memory.fail_retrieve = True
    try:
        memory.get(query="Project Atlas preference", external_user_id="synthetic-atlas-user-001")
    except TimeoutError as exc:
        result = app.fallback_reply("Project Atlas preference", str(exc))
    assert result["status"] == "memory_unavailable"
    assert "bullet points" not in result["reply"]


def test_mock_fallback_cli_completes_and_labels_simulation():
    app_path = Path(__file__).parents[1] / "app.py"
    completed = subprocess.run(
        [sys.executable, str(app_path), "--mode", "mock", "--action", "fallback"],
        capture_output=True, text=True, check=False,
    )
    assert completed.returncode == 0, completed.stderr
    assert '"status": "memory_unavailable"' in completed.stdout
    assert "VISIBILITY_HOLD_GATE held" in completed.stdout
    assert "MODE=MOCK_ONLY" in completed.stdout


def test_live_mode_reports_missing_environment_cleanly():
    app_path = Path(__file__).parents[1] / "app.py"
    env = {k: v for k, v in __import__("os").environ.items()
           if not k.startswith("MEMORYOS_")}
    completed = subprocess.run(
        [sys.executable, str(app_path), "--mode", "live", "--action", "retrieve"],
        capture_output=True, text=True, check=False, env=env,
    )
    assert completed.returncode != 0
    assert "Missing environment variables:" in completed.stderr
    assert "MEMORYOS_TEST_OWNER" in completed.stderr
