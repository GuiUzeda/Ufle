#!/usr/bin/env python3
"""
MCP stdio compatibility proxy for Konnect v0.15.0.

Fixes three protocol compliance issues between Konnect v0.15.0 and strict MCP clients:
  1. Negotiates `protocolVersion` cleanly (echoes client's requested version instead of
     unconditionally replying with "2025-06-18").
  2. Handles `resources/templates/list` with an empty list instead of Konnect's -32603 error.
  3. Ensures tool inputSchema properties always declare a valid JSON Schema `type`.
"""

import json
import os
import subprocess
import sys
import threading

KONNECT_BIN = os.environ.get(
    "KONNECT_BIN",
    os.path.expanduser(
        "~/.local/share/kicad/10.0/3rdparty/plugins/com_github_mixelpixx_konnect/bin/konnect"
    ),
)


def sanitize_schema(node):
    """Ensure every JSON Schema property has a valid `type` and no unsupported bare nodes."""
    if not isinstance(node, dict):
        return node
    out = {}
    for k, v in node.items():
        if k == "additionalProperties":
            continue
        if k == "properties" and isinstance(v, dict):
            props = {}
            for pk, pv in v.items():
                sp = sanitize_schema(pv)
                if isinstance(sp, dict) and "type" not in sp and "anyOf" not in sp:
                    sp["type"] = "string"
                if isinstance(sp, dict) and "anyOf" in sp and "type" not in sp:
                    # Collapse simple string|array union (e.g. load_toolset.name) to string
                    types = [opt.get("type") for opt in sp["anyOf"] if isinstance(opt, dict)]
                    if "string" in types:
                        sp = {
                            "type": "string",
                            "description": sp.get("description", ""),
                        }
                props[pk] = sp
            out[k] = props
        elif isinstance(v, dict):
            out[k] = sanitize_schema(v)
        elif isinstance(v, list):
            out[k] = [sanitize_schema(x) for x in v]
        else:
            out[k] = v
    return out


def main():
    proc = subprocess.Popen(
        [KONNECT_BIN] + sys.argv[1:],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=sys.stderr,
        text=True,
        bufsize=1,
    )

    state = {"init_id": None, "client_proto": None, "tools_list_ids": set()}
    lock = threading.Lock()
    write_lock = threading.Lock()

    def send_to_client(obj):
        with write_lock:
            sys.stdout.write(json.dumps(obj, separators=(",", ":")) + "\n")
            sys.stdout.flush()

    def forward_stdout():
        for raw in proc.stdout:
            line = raw.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except json.JSONDecodeError:
                continue
            msg_id = msg.get("id")
            with lock:
                is_init = msg_id is not None and msg_id == state["init_id"]
                client_proto = state["client_proto"]
                is_tools = msg_id in state["tools_list_ids"]
                if is_tools:
                    state["tools_list_ids"].discard(msg_id)
            if is_init and isinstance(msg.get("result"), dict) and client_proto:
                msg["result"]["protocolVersion"] = client_proto
            if is_tools and isinstance(msg.get("result"), dict) and isinstance(msg["result"].get("tools"), list):
                for tool in msg["result"]["tools"]:
                    if isinstance(tool.get("inputSchema"), dict):
                        tool["inputSchema"] = sanitize_schema(tool["inputSchema"])
            send_to_client(msg)

    t = threading.Thread(target=forward_stdout, daemon=True)
    t.start()

    try:
        for raw in sys.stdin:
            line = raw.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except json.JSONDecodeError:
                continue
            method = msg.get("method")
            msg_id = msg.get("id")
            if method == "initialize":
                with lock:
                    state["init_id"] = msg_id
                    params = msg.get("params") or {}
                    state["client_proto"] = params.get("protocolVersion")
            elif method == "tools/list":
                with lock:
                    if msg_id is not None:
                        state["tools_list_ids"].add(msg_id)
            elif method == "resources/templates/list":
                send_to_client({"jsonrpc": "2.0", "id": msg_id, "result": {"resourceTemplates": []}})
                continue
            proc.stdin.write(json.dumps(msg, separators=(",", ":")) + "\n")
            proc.stdin.flush()
    finally:
        if proc.stdin:
            proc.stdin.close()
        t.join(timeout=2)
        proc.wait(timeout=2)


if __name__ == "__main__":
    main()
