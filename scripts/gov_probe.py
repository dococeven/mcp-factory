#!/usr/bin/env python3
"""Runs the governance observability probe and checks its answer (ADR-0013; documentation/process/GOVERNANCE_TOOLING.md).

Usage: gov_probe.py [--timeout SECONDS] -- COMMAND [ARGS...]

The caller, not the tooling, generates the ``probe_id``. The command is run as
``COMMAND [ARGS...] --probe-id <uuid>`` under an outer timeout (default 75 s,
``GOV_OBS_TIMEOUT``), longer than the probe's own 60 s. Success requires exit 0
**and** the exact line ``event=governance_probe result=found probe_id=<the same uuid>``.
Anything else is refused with exit 2 and ``event=gov_refused capability=obs-check``.
Only ``event=`` lines of the command's output are passed on. Standard library only.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import uuid

DEFAULT_TIMEOUT = float(os.environ.get("GOV_OBS_TIMEOUT", "75"))
EVENT_LINE = re.compile(r"^event=[a-z_]+( [a-z_]+=[A-Za-z0-9_.:-]+)*$")


def refuse(reason: str, probe_id: str) -> int:
    print(f"event=gov_refused capability=obs-check reason={reason} probe_id={probe_id}", file=sys.stderr)
    return 2


def probe(command: list[str], timeout: float, probe_id: str | None = None) -> int:
    probe_id = probe_id or str(uuid.uuid4())
    if not command:
        return refuse("capability_not_configured", probe_id)
    try:
        proc = subprocess.run(
            [*command, "--probe-id", probe_id],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return refuse("timeout", probe_id)
    except OSError:
        return refuse("command_not_runnable", probe_id)
    # Only structured event lines are passed on; any other output of the private
    # tooling (addresses, queries, payloads) stays out of the caller's terminal.
    for line in proc.stdout.splitlines():
        if EVENT_LINE.match(line):
            print(line)
    for line in proc.stderr.splitlines():
        if EVENT_LINE.match(line):
            print(line, file=sys.stderr)
    if proc.returncode != 0:
        return refuse(f"probe_failed_exit_{proc.returncode}", probe_id)
    expected = f"event=governance_probe result=found probe_id={probe_id}"
    if expected not in (line.strip() for line in proc.stdout.splitlines()):
        return refuse("probe_not_confirmed", probe_id)
    print(f"event=obs_check result=pass probe_id={probe_id}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    return probe(command, args.timeout)


if __name__ == "__main__":
    sys.exit(main())
