"""Noninteractive-by-default, one-task live acceptance runner."""
import argparse
import asyncio
import getpass
import os
import sys
import time
import uuid
from .live import ManusProvider, _result
from .provider import ProviderError, TaskRequest, TaskStatus

async def smoke(args):
    key = os.environ.get("MANUS_API_KEY")
    if not key and args.prompt_key and sys.stdin.isatty():
        key = getpass.getpass("Manus API key (hidden): ")
    provider = ManusProvider(enabled=args.live or getattr(args, "check_only", False), key=key)
    await provider.check()
    if getattr(args, "check_only", False):
        print("PASS: authorized read-only task listing; no task created; capabilities not verified")
        return 0
    nonce = uuid.uuid4().hex[:12]
    task = await provider.submit(TaskRequest(
        prompt=f"Reply only with MANUSASYNC-{nonce}. Do not use tools or external services.",
        model="lite", idempotency_key=nonce))
    print("Created one task; ID:", task.id, flush=True)
    deadline = time.monotonic() + args.timeout
    while time.monotonic() < deadline:
        task = await provider.get_task(task.id)
        print("Status:", task.status.value, flush=True)
        if task.status == TaskStatus.SUCCEEDED:
            messages = await provider.messages(task.id)
            results = [m["assistant_message"]["content"] for m in messages if _result(m)]
            if any(t.strip() == f"MANUSASYNC-{nonce}" for t in results):
                print("PASS: exact nonce matched in real result")
                return 0
            raise ProviderError("RESULT_MISMATCH", "Result does not match expected nonce")
        if task.status in (TaskStatus.NEEDS_INPUT, TaskStatus.FAILED, TaskStatus.CANCELLED):
            raise ProviderError("TASK_" + task.status.value.upper(), "Task did not complete successfully")
        await asyncio.sleep(5)
    raise ProviderError("TIMEOUT", "Polling stopped; inspect existing task, do not resubmit")

def main():
    p = argparse.ArgumentParser()
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--live", action="store_true", help="Explicit opt-in to ONE potentially billable task")
    mode.add_argument("--check-only", action="store_true", help="Authorized read-only API check; never submits a task")
    p.add_argument("--prompt-key", action="store_true")
    p.add_argument("--timeout", type=int, default=180, choices=range(15, 601), metavar="15..600")
    args = p.parse_args()
    if not (args.live or args.check_only):
        print("BLOCKED: live test disabled; no network calls.")
        return 2
    try:
        return asyncio.run(smoke(args))
    except ProviderError as exc:
        print("FAIL:", exc.code, file=sys.stderr)
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
