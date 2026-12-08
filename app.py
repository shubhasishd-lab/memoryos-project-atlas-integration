"""MemoryOS Project Atlas demo.

Modes:
  python app.py --mode mock
  python app.py --mode live --action write
  python app.py --mode live --action retrieve
  python app.py --mode live --action correction

Mock mode is local-only and never contacts MemoryOS.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from dataclasses import dataclass
from typing import Any

OWNER = os.getenv("MEMORYOS_TEST_OWNER", "synthetic-atlas-user-001")
PROJECT = "project-atlas"
PROPERTY = "response.layout"


def _field(value: Any, name: str, default=None):
    """Read an SDK object or dictionary without assuming its representation."""
    return value.get(name, default) if isinstance(value, dict) else getattr(value, name, default)


def memory_gate(result: Any) -> str:
    """Apply MemoryOS visibility and decision signals before any LLM call."""
    if _field(result, "memory_visibility") is not None:
        return "held"
    if _field(result, "preference_scope_request") is not None:
        return "scope_required"
    if _field(result, "preference_decisions"):
        return "choice_required"
    if _field(result, "is_passthrough", False):
        return "bypassed"
    return "available" if _field(result, "items") else "empty"


def fallback_reply(question: str, reason: str) -> dict:
    """Safe fallback: do not reuse cached or historical memory after a read error."""
    return {
        "status": "memory_unavailable",
        "reason": reason,
        "reply": (
            "I can help, but I cannot verify your current saved Project Atlas "
            "preference right now. Please try again shortly."
            if "preference" in question.lower() or "atlas" in question.lower()
            else "I can answer this without saved memory: please provide the relevant details."
        ),
    }


class MockResult:
    def __init__(self, items=None, visibility=None, scope=None, decisions=None, passthrough=False):
        self.items = items or []
        self.memory_visibility = visibility
        self.preference_scope_request = scope
        self.preference_decisions = decisions or []
        self.is_passthrough = passthrough
        self.system_prompt_addition = "\n".join(x["content"] for x in self.items)


class MockMemory:
    """Deterministic local fixture; not a MemoryOS backend."""
    def __init__(self):
        self.records = []
        self.job_counter = 0
        self.fail_retrieve = False
        self.visibility_hold = False

    def add(self, **kwargs):
        self.job_counter += 1
        self.records.append({
            "id": f"mock-memory-{len(self.records)+1}",
            "external_user_id": kwargs["external_user_id"],
            "content": kwargs["messages"][0]["content"],
            "preference_claims": kwargs.get("preference_claims", []),
            "version": len(self.records) + 1,
        })
        return type("Admission", (), {"status": "queued", "job_id": f"mock-job-{self.job_counter}"})()

    def wait_for_job(self, job_id, timeout=120):
        return type("Job", (), {
            "status": "completed", "memories_created": 1,
            "pending_candidates_buffered": 0, "job_id": job_id
        })()

    def get(self, query, external_user_id, preference_context=None):
        if self.fail_retrieve:
            raise TimeoutError("SIMULATED retrieval timeout")
        if self.visibility_hold:
            return MockResult(visibility={"state": "processing"})
        matching = [r for r in self.records if r["external_user_id"] == external_user_id]
        if preference_context:
            requested = preference_context.get("applicability", {})
            matching = [
                r for r in matching
                if any(c.get("applicability") == requested for c in r.get("preference_claims", []))
            ]
        return MockResult(items=matching[-1:])


def load_live_client():
    required = ["MEMORYOS_API_KEY", "MEMORYOS_API_URL", "MEMORYOS_TEST_OWNER"]
    missing = [k for k in required if not os.getenv(k)]
    if missing:
        raise RuntimeError("Missing environment variables: " + ", ".join(missing))
    try:
        from memoryos import Memory
    except ImportError as exc:
        raise RuntimeError("Install the documented SDK: pip install memoryo-sdk==0.1.2") from exc
    return Memory(
        api_key=os.environ["MEMORYOS_API_KEY"],
        base_url=os.environ["MEMORYOS_API_URL"],
    )


def do_write(memory, owner: str):
    statement = "For Project Atlas, give status updates in bullet points."
    admission = memory.add(
        external_user_id=owner,
        messages=[{"role": "user", "content": statement}],
        idempotency_key=str(uuid.uuid4()),
        preference_claims=[{
            "property_key": PROPERTY,
            "value": "bullet points",
            "applicability": {"kind": "context", "namespace": "project", "key": PROJECT},
            "turn_index": 0,
            "quote": statement,
            "commitment": "asserted",
        }],
    )
    print("WRITE_ADMISSION", json.dumps({
        "status": admission.status,
        "job_id": admission.job_id,
    }))
    if admission.status != "queued" or not admission.job_id:
        raise RuntimeError("Write was not queued; inspect status/blocked_reason.")
    job = memory.wait_for_job(admission.job_id, timeout=120)
    print("WRITE_JOB", json.dumps({
        "status": job.status,
        "memories_created": getattr(job, "memories_created", None),
        "pending_candidates_buffered": getattr(job, "pending_candidates_buffered", None),
    }))
    if job.status != "completed":
        raise RuntimeError("Write processing did not complete; preserve the original job ID.")
    return admission.job_id


def do_retrieve(memory, owner: str):
    result = memory.get(
        query="What is the preferred format for Project Atlas status updates?",
        external_user_id=owner,
        preference_context={
            "applicability": {"kind": "context", "namespace": "project", "key": PROJECT},
            "property_keys": [PROPERTY],
        },
    )
    gate = memory_gate(result)
    print("MEMORY_GATE", gate)
    if gate != "available":
        return fallback_reply("Project Atlas preference", gate)
    print("RETRIEVED_ITEMS", json.dumps([
        {"id": _field(item, "id"), "content": _field(item, "content", str(item))}
        for item in result.items
    ], default=str))
    return {"status": "context_available", "context": result.system_prompt_addition}


def do_correction(memory, owner: str, current_memory_id: str, current_version: str):
    """Requires a verified current record ID + opaque provenance.preference_version."""
    statement = "For Project Atlas, use a short paragraph."
    admission = memory.add(
        external_user_id=owner,
        messages=[{"role": "user", "content": statement}],
        idempotency_key=str(uuid.uuid4()),
        preference_claims=[{
            "property_key": PROPERTY,
            "value": "short paragraph",
            "applicability": {"kind": "context", "namespace": "project", "key": PROJECT},
            "turn_index": 0,
            "quote": statement,
            "commitment": "replacement",
            "replaces_memory_id": current_memory_id,
            "replaces_version": current_version,
        }],
    )
    print("CORRECTION_ADMISSION", json.dumps({
        "status": admission.status, "job_id": admission.job_id
    }))
    if admission.status != "queued" or not admission.job_id:
        raise RuntimeError("Correction not queued; inspect backend response.")
    job = memory.wait_for_job(admission.job_id, timeout=120)
    print("CORRECTION_JOB", json.dumps({"status": job.status}))
    if job.status != "completed":
        raise RuntimeError("Correction processing did not complete.")
    # A completed job is not proof of current state; caller must retrieve again.
    return do_retrieve(memory, owner)


def run_mock(action: str):
    memory = MockMemory()
    owner = OWNER
    if action in ("all", "write"):
        do_write(memory, owner)
    if action in ("all", "retrieve"):
        print("RETRIEVE_RESULT", json.dumps(do_retrieve(memory, owner), default=str))
    if action == "fallback":
        memory.fail_retrieve = True
        try:
            memory.get(query="Project Atlas preference", external_user_id=owner)
        except Exception as exc:
            print("FALLBACK_RESULT", json.dumps(fallback_reply("Project Atlas preference", str(exc))))
        memory.fail_retrieve = False
        memory.visibility_hold = True
        print("VISIBILITY_HOLD_GATE", memory_gate(memory.get(
            query="Project Atlas preference", external_user_id=owner
        )))
    if action == "correction":
        print("CORRECTION_STATUS: BLOCKED_IN_MOCK")
        print("Reason: explicit replacement requires a verified live memory ID and opaque version binding.")
    print("MODE=MOCK_ONLY; no MemoryOS API was contacted.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["mock", "live"], default="mock")
    parser.add_argument("--action", choices=["all", "write", "retrieve", "correction", "fallback"], default="all")
    parser.add_argument("--current-memory-id")
    parser.add_argument("--current-version")
    args = parser.parse_args()

    if args.mode == "mock":
        run_mock(args.action)
        return

    # Validate configuration before indexing any individual environment value.
    # Match the SDK quickstart's supported lifecycle/context-manager pattern.
    with load_live_client() as memory:
        owner = os.environ["MEMORYOS_TEST_OWNER"]
        if args.action in ("all", "write"):
            do_write(memory, owner)
        if args.action in ("all", "retrieve"):
            print("RETRIEVE_RESULT", json.dumps(do_retrieve(memory, owner), default=str))
        if args.action == "correction":
            if not args.current_memory_id or not args.current_version:
                raise RuntimeError(
                    "Correction requires a verified current memory ID and "
                    "provenance.preference_version; do not guess these values."
                )
            print("CORRECTION_RESULT", json.dumps(
                do_correction(memory, owner, args.current_memory_id, args.current_version),
                default=str
            ))


if __name__ == "__main__":
    main()
