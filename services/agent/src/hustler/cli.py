"""Headless CLI: run a brief through the workflow and drive the HITL gates from the terminal.

Mirrors the API flow for dev/automation. Example:

    uv run hustler run --channel linkedin --request "Q3 enrollment push" --campaign C1
"""

from __future__ import annotations

import argparse
import json
import sys

from langgraph.types import Command

from .config import get_settings
from .graph.build import build_graph
from .graph.runtime import make_default_deps


def _config(thread_id: str) -> dict:
    return {"configurable": {"thread_id": thread_id}, "recursion_limit": get_settings().recursion_limit}


def _print_updates(graph, graph_input, config) -> dict | None:
    """Stream updates; return the interrupt payload if the run paused, else None."""
    interrupt_value = None
    for chunk in graph.stream(graph_input, config=config, stream_mode="updates"):
        if "__interrupt__" in chunk:
            payload = chunk["__interrupt__"]
            interrupt_value = payload[0].value if isinstance(payload, (list, tuple)) else payload
            break
        for node in chunk:
            print(f"  · {node}", file=sys.stderr)
    return interrupt_value


def _prompt_decision(bundle: dict) -> dict:
    kind = bundle.get("kind")
    print(json.dumps(bundle, indent=2, default=str))
    if kind == "crm_sync_confirm":
        ans = input("Confirm CRM writeback to Sterling? [y/N] ").strip().lower()
        return {"type": "approve" if ans == "y" else "reject"}
    ans = input("Decision [approve/reject/regenerate/refine] (default approve): ").strip().lower()
    decision: dict = {"type": ans or "approve"}
    if decision["type"] == "approve":
        sync = input("Also confirm CRM sync (email only)? [y/N] ").strip().lower()
        decision["confirm_crm_sync"] = sync == "y"
    return decision


def cmd_run(args: argparse.Namespace) -> int:
    settings = get_settings()
    deps = make_default_deps(settings, with_db=bool(settings.database_url))
    graph = build_graph(deps, checkpointer=deps.checkpointer)
    config = _config(args.thread_id)

    state = {
        "request": args.request,
        "channel": args.channel,
        "thread_id": args.thread_id,
        "persona": args.persona,
        "campaign_id": args.campaign,
        "company_id": args.company,
        "opportunity_id": args.opportunity,
        "marketplace_id": args.marketplace,
        "enterprise_code": args.enterprise_code,
    }

    graph_input: object = state
    while True:
        bundle = _print_updates(graph, graph_input, config)
        if bundle is None:
            break
        decision = _prompt_decision(bundle)
        graph_input = Command(resume=decision)

    final = graph.get_state(config).values
    print("\n=== FINAL ===")
    print(json.dumps({k: final.get(k) for k in ("channel", "approved", "crm_sync_status",
                                                 "content_asset_id", "tracking")},
                     indent=2, default=str))
    if final.get("draft"):
        print("\n--- DRAFT ---")
        if final["draft"].get("subject"):
            print("Subject:", final["draft"]["subject"])
        print(final["draft"].get("body", ""))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="hustler")
    sub = parser.add_subparsers(dest="cmd", required=True)

    run_p = sub.add_parser("run", help="Run a content brief through the workflow")
    run_p.add_argument("--channel", required=True, choices=["linkedin", "blog", "email", "marketplace"])
    run_p.add_argument("--request", required=True)
    run_p.add_argument("--thread-id", dest="thread_id", default="cli-run")
    run_p.add_argument("--persona", default=None)
    run_p.add_argument("--campaign", default=None)
    run_p.add_argument("--company", default=None)
    run_p.add_argument("--opportunity", default=None)
    run_p.add_argument("--marketplace", default=None)
    run_p.add_argument("--enterprise-code", dest="enterprise_code", default=None)
    run_p.set_defaults(func=cmd_run)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
