#!/usr/bin/env python3
"""
Pre-flight Check - Run all validations before committing LangGraph code.

Combines:
- Node linting (lint_node.py)
- Flow tracing (trace_flow.py)
- State schema validation

Usage:
    python preflight.py src/langgraph/nodes --state-file src/langgraph/state.py
    python preflight.py src/langgraph/nodes --state-file src/langgraph/state.py --strict
"""

import argparse
import sys
from pathlib import Path
from datetime import datetime

# Import from sibling modules
from lint_node import lint_file, parse_state_file, LintResult
from trace_flow import discover_nodes, trace_flow, get_layer_order, get_initial_state_keys


def run_preflight(
    nodes_dir: Path,
    state_file: Path,
    strict: bool = False,
    verbose: bool = False
) -> tuple[bool, str]:
    """
    Run all pre-flight checks.
    
    Returns:
        Tuple of (passed, report_text)
    """
    lines = []
    lines.append("=" * 70)
    lines.append("PRE-FLIGHT CHECK REPORT")
    lines.append(f"Generated: {datetime.now().isoformat()}")
    lines.append("=" * 70)
    
    passed = True
    
    # Phase 1: Collect valid state keys
    lines.append("\n📋 PHASE 1: State Schema Analysis")
    lines.append("-" * 40)
    
    valid_state_keys = parse_state_file(state_file) if state_file.exists() else set()
    if valid_state_keys:
        lines.append(f"✅ Found {len(valid_state_keys)} state keys in TypedDict")
    else:
        lines.append("⚠️  Could not parse state.py - key validation disabled")
    
    # Phase 2: Discover nodes
    lines.append("\n📋 PHASE 2: Node Discovery")
    lines.append("-" * 40)
    
    nodes = discover_nodes(nodes_dir)
    if nodes:
        lines.append(f"✅ Discovered {len(nodes)} nodes")
        
        # Show by layer
        by_layer = {}
        for name, sig in nodes.items():
            by_layer.setdefault(sig.layer_id, []).append(name)
        for layer_id in sorted(by_layer.keys()):
            if layer_id >= 0:
                lines.append(f"   Layer {layer_id}: {len(by_layer[layer_id])} nodes")
    else:
        lines.append("❌ No nodes discovered")
        passed = False
    
    # Phase 3: Lint all nodes
    lines.append("\n📋 PHASE 3: Node Linting")
    lines.append("-" * 40)
    
    python_files = [f for f in nodes_dir.rglob("*.py") 
                    if not f.name.startswith('__') and 'test' not in str(f).lower()]
    
    lint_results = [lint_file(f, valid_state_keys) for f in python_files]
    
    total_errors = sum(r.error_count for r in lint_results)
    total_warnings = sum(r.warning_count for r in lint_results)
    
    if total_errors:
        lines.append(f"❌ {total_errors} errors found")
        passed = False
    elif total_warnings:
        lines.append(f"⚠️  {total_warnings} warnings found")
        if strict:
            passed = False
    else:
        lines.append("✅ All nodes pass lint checks")
    
    # Show issues
    for result in lint_results:
        if result.issues:
            node_name = result.node_name or Path(result.file_path).stem
            for issue in result.issues:
                icon = {"error": "❌", "warning": "⚠️", "info": "ℹ️"}[issue.severity]
                lines.append(f"   {icon} {node_name}:{issue.line} - {issue.message}")
    
    # Phase 4: Flow Tracing
    lines.append("\n📋 PHASE 4: Flow Tracing")
    lines.append("-" * 40)
    
    initial_keys = get_initial_state_keys(state_file)
    flow_order = get_layer_order(nodes)
    trace_result = trace_flow(nodes, flow_order, initial_keys)
    
    if trace_result.breaks:
        lines.append(f"❌ {len(trace_result.breaks)} flow breaks detected")
        passed = False
        for brk in trace_result.breaks[:10]:
            lines.append(f"   • {brk['node']}: missing '{brk['missing_key']}'")
        if len(trace_result.breaks) > 10:
            lines.append(f"   ... and {len(trace_result.breaks) - 10} more")
    else:
        lines.append("✅ No flow breaks detected")
    
    if trace_result.dead_writes:
        lines.append(f"⚠️  {len(trace_result.dead_writes)} dead writes detected")
        if verbose:
            for dw in trace_result.dead_writes[:5]:
                lines.append(f"   • {dw['node']} writes unused '{dw['key']}'")
    
    # Phase 5: Naming Consistency
    lines.append("\n📋 PHASE 5: Naming Consistency")
    lines.append("-" * 40)
    
    naming_issues = check_naming_consistency(nodes, valid_state_keys)
    if naming_issues:
        lines.append(f"⚠️  {len(naming_issues)} naming inconsistencies")
        for issue in naming_issues[:5]:
            lines.append(f"   • {issue}")
    else:
        lines.append("✅ Naming is consistent")
    
    # Summary
    lines.append("\n" + "=" * 70)
    lines.append("SUMMARY")
    lines.append("=" * 70)
    
    checks = [
        ("State Schema", bool(valid_state_keys)),
        ("Node Discovery", bool(nodes)),
        ("Lint Errors", total_errors == 0),
        ("Flow Breaks", len(trace_result.breaks) == 0),
    ]
    
    for name, check_passed in checks:
        icon = "✅" if check_passed else "❌"
        lines.append(f"   {icon} {name}")
    
    if passed:
        lines.append("\n✅ PRE-FLIGHT CHECK PASSED")
    else:
        lines.append("\n❌ PRE-FLIGHT CHECK FAILED")
        lines.append("   Fix the issues above before proceeding")
    
    lines.append("=" * 70)
    
    return passed, '\n'.join(lines)


def check_naming_consistency(nodes: dict, valid_state_keys: set) -> list[str]:
    """Check for naming inconsistencies across nodes."""
    issues = []
    
    # Collect all keys used
    all_reads = set()
    all_writes = set()
    for sig in nodes.values():
        all_reads.update(sig.reads)
        all_writes.update(sig.writes)
    
    # Check for singular/plural mismatches
    for key in all_reads | all_writes:
        # Check if both singular and plural exist
        if key.endswith('s'):
            singular = key[:-1]
            if singular in (all_reads | all_writes):
                issues.append(f"Both '{key}' and '{singular}' are used - pick one")
        
        # Check for underscore variants
        no_underscore = key.replace('_', '')
        for other_key in all_reads | all_writes:
            if other_key != key and other_key.replace('_', '') == no_underscore:
                issues.append(f"'{key}' and '{other_key}' differ only in underscores")
    
    return list(set(issues))  # Dedupe


def main():
    parser = argparse.ArgumentParser(
        description="Run pre-flight checks on LangGraph nodes"
    )
    parser.add_argument(
        "nodes_dir",
        type=Path,
        help="Path to nodes directory"
    )
    parser.add_argument(
        "--state-file", "-s",
        type=Path,
        required=True,
        help="Path to state.py"
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Treat warnings as errors"
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Show detailed output"
    )
    parser.add_argument(
        "--output", "-o",
        type=Path,
        help="Write report to file"
    )
    
    args = parser.parse_args()
    
    passed, report = run_preflight(
        args.nodes_dir,
        args.state_file,
        args.strict,
        args.verbose
    )
    
    if args.output:
        args.output.write_text(report)
        print(f"Report written to {args.output}")
    else:
        print(report)
    
    sys.exit(0 if passed else 1)


if __name__ == "__main__":
    main()
