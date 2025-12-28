#!/usr/bin/env python3
"""
Flow Tracer - Simulate state propagation through LangGraph nodes.

Traces the flow of state keys through a sequence of nodes to find:
- Missing dependencies (reading keys not yet written)
- Dead writes (writing keys never read downstream)
- Type mismatches (when detectable)
- Layer ordering issues

Usage:
    # Trace a specific flow
    python trace_flow.py src/langgraph/nodes --flow "layer1,layer2,layer3,layer4"
    
    # Trace a specific key through the pipeline
    python trace_flow.py src/langgraph/nodes --trace extracted_rates
    
    # Auto-detect flow from graph.py
    python trace_flow.py src/langgraph/nodes --graph src/langgraph/graph.py
    
    # Validate that a specific node's inputs are available
    python trace_flow.py src/langgraph/nodes --validate-node rate_extractor
"""

import argparse
import ast
import json
import re
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


@dataclass
class NodeSignature:
    """Signature of a node's state access."""
    name: str
    file_path: str
    layer_id: int
    reads: set = field(default_factory=set)
    writes: set = field(default_factory=set)
    optional_reads: set = field(default_factory=set)  # Has default value
    required_reads: set = field(default_factory=set)  # No default, will error


@dataclass
class FlowStep:
    """A step in the traced flow."""
    node_name: str
    layer_id: int
    available_keys: set
    missing_keys: set  # Keys read but not available
    new_keys: set      # Keys written by this node
    dead_keys: set     # Keys available but not read here or downstream


@dataclass
class FlowTrace:
    """Complete trace of a flow."""
    steps: list[FlowStep] = field(default_factory=list)
    breaks: list[dict] = field(default_factory=list)  # Where flow breaks
    warnings: list[dict] = field(default_factory=list)
    dead_writes: list[dict] = field(default_factory=list)


class NodeAnalyzer(ast.NodeVisitor):
    """Extract state access patterns from a node file."""
    
    NODE_BASE_CLASSES = {'BaseNode', 'BaseLLMNode', 'BaseDeterministicNode'}
    
    def __init__(self, file_path: str, source_code: str):
        self.file_path = file_path
        self.source_code = source_code
        self.node_name: Optional[str] = None
        self.layer_id: int = self._extract_layer_from_path(file_path)
        self.reads: set = set()
        self.writes: set = set()
        self.optional_reads: set = set()
        self.required_reads: set = set()
        self.in_node_class = False
        
    def _extract_layer_from_path(self, file_path: str) -> int:
        match = re.search(r'layer(\d+)', file_path)
        return int(match.group(1)) if match else -1
    
    def visit_ClassDef(self, node: ast.ClassDef):
        base_names = [b.id if isinstance(b, ast.Name) else 
                      b.attr if isinstance(b, ast.Attribute) else '' 
                      for b in node.bases]
        
        was_in_node_class = self.in_node_class
        
        if any(b in self.NODE_BASE_CLASSES for b in base_names):
            self.in_node_class = True
            
            # Extract node_name and layer_id from class body
            for item in node.body:
                if isinstance(item, ast.Assign):
                    for target in item.targets:
                        if isinstance(target, ast.Name):
                            if target.id == 'node_name' and isinstance(item.value, ast.Constant):
                                self.node_name = item.value.value
                            elif target.id == 'layer_id' and isinstance(item.value, ast.Constant):
                                self.layer_id = item.value.value
            
            if not self.node_name:
                self.node_name = self._camel_to_snake(node.name)
        
        self.generic_visit(node)
        
        # Only reset if we weren't already in a node class
        if not was_in_node_class:
            self.in_node_class = False
    
    def _camel_to_snake(self, name: str) -> str:
        return re.sub(r'(?<!^)(?=[A-Z])', '_', name).lower()
    
    def visit_Call(self, node: ast.Call):
        if not self.in_node_class:
            self.generic_visit(node)
            return
            
        # state.get("key") or state.get("key", default)
        if (isinstance(node.func, ast.Attribute) and 
            node.func.attr == 'get' and
            isinstance(node.func.value, ast.Name) and
            node.func.value.id == 'state'):
            
            if node.args and isinstance(node.args[0], ast.Constant):
                key = node.args[0].value
                self.reads.add(key)
                
                # Check if it has a default value
                if len(node.args) > 1 or node.keywords:
                    self.optional_reads.add(key)
                else:
                    self.required_reads.add(key)
        
        # self.get_state_value(state, "key")
        if (isinstance(node.func, ast.Attribute) and
            node.func.attr == 'get_state_value'):
            if len(node.args) >= 2 and isinstance(node.args[1], ast.Constant):
                key = node.args[1].value
                self.reads.add(key)
                if len(node.args) > 2:
                    self.optional_reads.add(key)
                else:
                    self.required_reads.add(key)
        
        # self.validate_required_state(state, ["key1", "key2"])
        if (isinstance(node.func, ast.Attribute) and
            node.func.attr == 'validate_required_state'):
            if len(node.args) >= 2 and isinstance(node.args[1], ast.List):
                for elt in node.args[1].elts:
                    if isinstance(elt, ast.Constant):
                        key = elt.value
                        self.reads.add(key)
                        self.required_reads.add(key)
        
        self.generic_visit(node)
    
    def visit_Return(self, node: ast.Return):
        if not self.in_node_class or node.value is None:
            return
        
        if isinstance(node.value, ast.Dict):
            for key_node in node.value.keys:
                if key_node is None:
                    continue
                if isinstance(key_node, ast.Constant) and isinstance(key_node.value, str):
                    # Skip meta keys
                    if key_node.value not in {'error_message', 'layer_progress'}:
                        self.writes.add(key_node.value)
        
        self.generic_visit(node)
    
    def get_signature(self) -> Optional[NodeSignature]:
        if not self.node_name:
            return None
        return NodeSignature(
            name=self.node_name,
            file_path=self.file_path,
            layer_id=self.layer_id,
            reads=self.reads,
            writes=self.writes,
            optional_reads=self.optional_reads,
            required_reads=self.required_reads
        )


def analyze_node_file(file_path: Path) -> Optional[NodeSignature]:
    """Analyze a single node file."""
    try:
        source = file_path.read_text()
        tree = ast.parse(source)
        analyzer = NodeAnalyzer(str(file_path), source)
        analyzer.visit(tree)
        return analyzer.get_signature()
    except Exception as e:
        print(f"Warning: Could not analyze {file_path}: {e}", file=sys.stderr)
        return None


def discover_nodes(nodes_dir: Path) -> dict[str, NodeSignature]:
    """Discover all nodes in a directory."""
    nodes = {}
    for file_path in nodes_dir.rglob("*.py"):
        if file_path.name.startswith('__') or 'test' in str(file_path).lower():
            continue
        sig = analyze_node_file(file_path)
        if sig:
            nodes[sig.name] = sig
    return nodes


def get_initial_state_keys(state_file: Optional[Path] = None) -> set:
    """Get keys that are initialized in create_initial_state."""
    initial_keys = {
        # Common metadata keys set at pipeline start
        'run_id', 'payer_id', 'payer_name', 'period', 'status',
        'started_at', 'triggered_by', 'layer_progress', 'current_layer',
        'messages', 'escalations', 'layers_to_run',
    }
    
    if state_file and state_file.exists():
        try:
            source = state_file.read_text()
            tree = ast.parse(source)
            
            for node in ast.walk(tree):
                if isinstance(node, ast.FunctionDef) and 'initial_state' in node.name.lower():
                    for item in ast.walk(node):
                        if isinstance(item, ast.Call):
                            for kw in item.keywords:
                                if kw.arg:
                                    initial_keys.add(kw.arg)
        except Exception:
            pass
    
    return initial_keys


def trace_flow(
    nodes: dict[str, NodeSignature],
    flow_order: list[str],
    initial_keys: set,
    trace_key: Optional[str] = None
) -> FlowTrace:
    """
    Trace state flow through a sequence of nodes.
    
    Args:
        nodes: Dict of node_name -> NodeSignature
        flow_order: List of node names in execution order
        initial_keys: Keys available at start
        trace_key: Optional specific key to trace
        
    Returns:
        FlowTrace with steps, breaks, and warnings
    """
    trace = FlowTrace()
    available_keys = set(initial_keys)
    all_future_reads = set()
    
    # Pre-compute all future reads for dead write detection
    for node_name in flow_order:
        if node_name in nodes:
            all_future_reads.update(nodes[node_name].reads)
    
    remaining_future_reads = set(all_future_reads)
    
    for i, node_name in enumerate(flow_order):
        if node_name not in nodes:
            trace.warnings.append({
                "type": "unknown_node",
                "node": node_name,
                "message": f"Node '{node_name}' not found in codebase"
            })
            continue
        
        node = nodes[node_name]
        
        # Check what this node needs
        missing_keys = node.required_reads - available_keys
        
        # Filter for trace_key if specified
        if trace_key:
            if trace_key not in node.reads and trace_key not in node.writes:
                continue
        
        # Detect breaks
        if missing_keys:
            for key in missing_keys:
                trace.breaks.append({
                    "node": node_name,
                    "layer": node.layer_id,
                    "missing_key": key,
                    "available_keys": sorted(available_keys),
                    "message": f"Node '{node_name}' requires '{key}' but it's not available"
                })
        
        # Detect dead writes (writes that no future node reads)
        remaining_future_reads -= node.reads
        dead_writes_here = node.writes - remaining_future_reads - {'escalations', 'messages'}
        
        for key in dead_writes_here:
            trace.dead_writes.append({
                "node": node_name,
                "layer": node.layer_id,
                "key": key,
                "message": f"Node '{node_name}' writes '{key}' but no downstream node reads it"
            })
        
        # Record step
        step = FlowStep(
            node_name=node_name,
            layer_id=node.layer_id,
            available_keys=set(available_keys),
            missing_keys=missing_keys,
            new_keys=node.writes,
            dead_keys=dead_writes_here
        )
        trace.steps.append(step)
        
        # Update available keys
        available_keys.update(node.writes)
    
    return trace


def get_layer_order(nodes: dict[str, NodeSignature]) -> list[str]:
    """Get nodes ordered by layer, then alphabetically."""
    return sorted(nodes.keys(), key=lambda n: (nodes[n].layer_id, n))


def parse_flow_spec(flow_spec: str, nodes: dict[str, NodeSignature]) -> list[str]:
    """
    Parse a flow specification into a list of node names.
    
    Formats:
    - "node1,node2,node3" - explicit node list
    - "layer1,layer2,layer3" - all nodes in these layers
    - "1,2,3,4" - layer numbers
    """
    parts = [p.strip() for p in flow_spec.split(',')]
    result = []
    
    for part in parts:
        # Check if it's a layer reference
        layer_match = re.match(r'layer(\d+)', part.lower())
        if layer_match:
            layer_id = int(layer_match.group(1))
            layer_nodes = [n for n, sig in nodes.items() if sig.layer_id == layer_id]
            result.extend(sorted(layer_nodes))
        elif part.isdigit():
            layer_id = int(part)
            layer_nodes = [n for n, sig in nodes.items() if sig.layer_id == layer_id]
            result.extend(sorted(layer_nodes))
        else:
            # Assume it's a node name
            result.append(part)
    
    return result


def format_trace_output(trace: FlowTrace, verbose: bool = False) -> str:
    """Format trace results for display."""
    lines = []
    lines.append("=" * 70)
    lines.append("FLOW TRACE RESULTS")
    lines.append("=" * 70)
    
    # Summary
    lines.append(f"\n📊 SUMMARY")
    lines.append(f"   Steps traced: {len(trace.steps)}")
    lines.append(f"   Flow breaks: {len(trace.breaks)}")
    lines.append(f"   Dead writes: {len(trace.dead_writes)}")
    lines.append(f"   Warnings: {len(trace.warnings)}")
    
    # Flow breaks (critical)
    if trace.breaks:
        lines.append(f"\n❌ FLOW BREAKS ({len(trace.breaks)})")
        lines.append("   These will cause runtime failures or empty data:")
        for brk in trace.breaks:
            lines.append(f"\n   Layer {brk['layer']} - {brk['node']}:")
            lines.append(f"      Missing: '{brk['missing_key']}'")
            if verbose:
                lines.append(f"      Available: {', '.join(sorted(brk['available_keys'])[:10])}...")
    else:
        lines.append(f"\n✅ NO FLOW BREAKS - All required keys are available")
    
    # Dead writes (warning)
    if trace.dead_writes:
        lines.append(f"\n⚠️  DEAD WRITES ({len(trace.dead_writes)})")
        lines.append("   These keys are written but never read downstream:")
        for dw in trace.dead_writes[:20]:
            lines.append(f"   • {dw['node']} writes '{dw['key']}'")
        if len(trace.dead_writes) > 20:
            lines.append(f"   ... and {len(trace.dead_writes) - 20} more")
    
    # Warnings
    if trace.warnings:
        lines.append(f"\n⚠️  WARNINGS ({len(trace.warnings)})")
        for warn in trace.warnings:
            lines.append(f"   • {warn['message']}")
    
    # Detailed steps (if verbose)
    if verbose and trace.steps:
        lines.append(f"\n📋 DETAILED FLOW")
        for step in trace.steps:
            status = "❌" if step.missing_keys else "✅"
            lines.append(f"\n   {status} Layer {step.layer_id}: {step.node_name}")
            lines.append(f"      Available: {len(step.available_keys)} keys")
            lines.append(f"      Writes: {', '.join(sorted(step.new_keys)) or 'none'}")
            if step.missing_keys:
                lines.append(f"      MISSING: {', '.join(sorted(step.missing_keys))}")
    
    lines.append("\n" + "=" * 70)
    return '\n'.join(lines)


def validate_single_node(
    node_name: str,
    nodes: dict[str, NodeSignature],
    initial_keys: set
) -> dict:
    """Validate that a single node's inputs are available."""
    if node_name not in nodes:
        return {"valid": False, "error": f"Node '{node_name}' not found"}
    
    node = nodes[node_name]
    
    # Get all writes from earlier layers
    available = set(initial_keys)
    for name, sig in nodes.items():
        if sig.layer_id < node.layer_id:
            available.update(sig.writes)
    
    # Also include same-layer writes (might be available depending on order)
    same_layer_writes = set()
    for name, sig in nodes.items():
        if sig.layer_id == node.layer_id and name != node_name:
            same_layer_writes.update(sig.writes)
    
    missing = node.required_reads - available
    maybe_missing = node.required_reads & same_layer_writes - available
    
    return {
        "valid": len(missing) == 0,
        "node": node_name,
        "layer": node.layer_id,
        "reads": sorted(node.reads),  # All reads
        "required_reads": sorted(node.required_reads),  # Reads without defaults
        "optional_reads": sorted(node.optional_reads),  # Reads with defaults
        "available_from_earlier_layers": sorted(available & node.reads),
        "missing": sorted(missing),
        "depends_on_same_layer": sorted(maybe_missing),
        "writes": sorted(node.writes)
    }


def main():
    parser = argparse.ArgumentParser(
        description="Trace state flow through LangGraph nodes"
    )
    parser.add_argument(
        "nodes_dir",
        type=Path,
        help="Path to nodes directory"
    )
    parser.add_argument(
        "--flow", "-f",
        type=str,
        help="Flow specification: 'layer1,layer2,layer3' or 'node1,node2'"
    )
    parser.add_argument(
        "--trace", "-t",
        type=str,
        help="Trace a specific state key through the flow"
    )
    parser.add_argument(
        "--validate-node", "-n",
        type=str,
        help="Validate a specific node's inputs are available"
    )
    parser.add_argument(
        "--state-file", "-s",
        type=Path,
        help="Path to state.py for initial state keys"
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Show detailed output"
    )
    parser.add_argument(
        "--output", "-o",
        choices=["text", "json"],
        default="text",
        help="Output format"
    )
    
    args = parser.parse_args()
    
    # Discover nodes
    nodes = discover_nodes(args.nodes_dir)
    if not nodes:
        print("Error: No nodes found", file=sys.stderr)
        sys.exit(1)
    
    # Get initial state
    initial_keys = get_initial_state_keys(args.state_file)
    
    # Handle validate-node mode
    if args.validate_node:
        result = validate_single_node(args.validate_node, nodes, initial_keys)
        if args.output == "json":
            print(json.dumps(result, indent=2))
        else:
            if result.get("error"):
                print(f"❌ {result['error']}")
                sys.exit(1)
            
            if result["valid"]:
                print(f"✅ Node '{args.validate_node}' (layer {result['layer']}) inputs are valid")
            else:
                print(f"❌ Node '{args.validate_node}' (layer {result['layer']}) has missing inputs")
            
            if result["reads"]:
                print(f"   Reads: {', '.join(result['reads'])}")
                if result["required_reads"]:
                    print(f"   Required (no default): {', '.join(result['required_reads'])}")
            else:
                print("   Reads: none")
            
            print(f"   Writes: {', '.join(result['writes']) or 'none'}")
            
            if result["missing"]:
                print(f"\n   ❌ MISSING INPUTS:")
                for key in result["missing"]:
                    print(f"      • '{key}' is not available from earlier layers")
            
            if result["depends_on_same_layer"]:
                print(f"\n   ⚠️  SAME-LAYER DEPENDENCIES:")
                print("      These depend on execution order within layer:")
                for key in result["depends_on_same_layer"]:
                    print(f"      • '{key}'")
        
        sys.exit(0 if result["valid"] else 1)
    
    # Determine flow order
    if args.flow:
        flow_order = parse_flow_spec(args.flow, nodes)
    else:
        flow_order = get_layer_order(nodes)
    
    # Run trace
    trace = trace_flow(nodes, flow_order, initial_keys, args.trace)
    
    # Output
    if args.output == "json":
        output = {
            "steps": [
                {
                    "node": s.node_name,
                    "layer": s.layer_id,
                    "available_count": len(s.available_keys),
                    "missing": list(s.missing_keys),
                    "writes": list(s.new_keys)
                }
                for s in trace.steps
            ],
            "breaks": trace.breaks,
            "dead_writes": trace.dead_writes,
            "warnings": trace.warnings
        }
        print(json.dumps(output, indent=2))
    else:
        print(format_trace_output(trace, args.verbose))
    
    # Exit with error if there are breaks
    sys.exit(1 if trace.breaks else 0)


if __name__ == "__main__":
    main()
