#!/usr/bin/env python3
"""
State Flow Analyzer for LangGraph Pipelines

Analyzes Python files to extract state access patterns and generate
visualizations of data flow between nodes.

Usage:
    python analyze_state_flow.py /path/to/nodes [options]

Options:
    --output {mermaid,json,summary}  Output format (default: summary)
    --trace KEY                       Trace specific state key
    --layer N                         Filter to specific layer
    --detect-orphans                  Find unused state keys
    --detect-cycles                   Find circular dependencies
    --state-file PATH                 Path to state.py for validation
"""

import ast
import argparse
import json
import re
import sys
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Optional
from collections import defaultdict


@dataclass
class StateAccess:
    """Represents a single state read or write operation."""
    node_name: str
    node_file: str
    layer_id: int
    line_number: int
    operation: str  # "read" or "write"
    key: str
    context: str = ""  # surrounding code for debugging


@dataclass
class NodeInfo:
    """Information about a LangGraph node."""
    name: str
    file_path: str
    layer_id: int
    node_type: str  # "llm" or "deterministic"
    reads: list[str] = field(default_factory=list)
    writes: list[str] = field(default_factory=list)


@dataclass
class AnalysisResult:
    """Complete analysis of state flow."""
    nodes: list[NodeInfo] = field(default_factory=list)
    accesses: list[StateAccess] = field(default_factory=list)
    orphan_writes: list[str] = field(default_factory=list)  # written, never read
    orphan_reads: list[str] = field(default_factory=list)   # read, never written
    shadow_writes: dict = field(default_factory=dict)       # key -> [nodes that write it]
    dependencies: list[tuple] = field(default_factory=list) # (upstream_node, downstream_node, key)
    cycles: list[list] = field(default_factory=list)        # circular dependency chains


class StateFlowAnalyzer(ast.NodeVisitor):
    """AST visitor that extracts state access patterns from Python code."""
    
    # Patterns for state.get() calls
    STATE_GET_PATTERN = re.compile(r'state\.get\(["\'](\w+)["\']')
    
    # Patterns for identifying node classes
    NODE_BASE_CLASSES = {'BaseNode', 'BaseLLMNode', 'BaseDeterministicNode'}
    
    def __init__(self, file_path: str, source_code: str):
        self.file_path = file_path
        self.source_code = source_code
        self.source_lines = source_code.splitlines()
        self.accesses: list[StateAccess] = []
        self.current_class: Optional[str] = None
        self.current_function: Optional[str] = None
        self.node_name: Optional[str] = None
        self.layer_id: int = self._extract_layer_from_path(file_path)
        self.node_type: str = "unknown"
        self.class_attributes: dict = {}
        
    def _extract_layer_from_path(self, file_path: str) -> int:
        """Extract layer ID from file path like 'nodes/layer3/npi_expert.py'."""
        match = re.search(r'layer(\d+)', file_path)
        return int(match.group(1)) if match else -1
    
    def _get_context(self, lineno: int, context_lines: int = 2) -> str:
        """Get surrounding code context for a line."""
        start = max(0, lineno - context_lines - 1)
        end = min(len(self.source_lines), lineno + context_lines)
        return '\n'.join(self.source_lines[start:end])
    
    def visit_ClassDef(self, node: ast.ClassDef):
        """Track class definitions to identify node classes."""
        # Check if this is a node class
        base_names = []
        for base in node.bases:
            if isinstance(base, ast.Name):
                base_names.append(base.id)
            elif isinstance(base, ast.Attribute):
                base_names.append(base.attr)
        
        is_node_class = any(b in self.NODE_BASE_CLASSES for b in base_names)
        
        if is_node_class:
            self.current_class = node.name
            
            # Determine node type from base class
            if 'BaseLLMNode' in base_names:
                self.node_type = 'llm'
            elif 'BaseDeterministicNode' in base_names:
                self.node_type = 'deterministic'
            else:
                self.node_type = 'base'
            
            # Extract class attributes (node_name, layer_id)
            for item in node.body:
                if isinstance(item, ast.Assign):
                    for target in item.targets:
                        if isinstance(target, ast.Name):
                            if target.id == 'node_name' and isinstance(item.value, ast.Constant):
                                self.node_name = item.value.value
                            elif target.id == 'layer_id' and isinstance(item.value, ast.Constant):
                                self.layer_id = item.value.value
            
            # If node_name not found, use class name
            if not self.node_name:
                self.node_name = self._camel_to_snake(node.name)
        
        self.generic_visit(node)
        
        # Reset current_class but keep node_name for the file-level result
        if is_node_class:
            self.current_class = None
            # Don't reset node_name - we want to return it from analyze_file
    
    def _camel_to_snake(self, name: str) -> str:
        """Convert CamelCase to snake_case."""
        return re.sub(r'(?<!^)(?=[A-Z])', '_', name).lower()
    
    def visit_Call(self, node: ast.Call):
        """Detect state.get() and state[key] access patterns."""
        # Pattern: state.get("key") or state.get("key", default)
        if (isinstance(node.func, ast.Attribute) and 
            node.func.attr == 'get' and
            isinstance(node.func.value, ast.Name) and
            node.func.value.id == 'state'):
            
            if node.args and isinstance(node.args[0], ast.Constant):
                key = node.args[0].value
                self._record_access("read", key, node.lineno)
        
        # Pattern: self.get_state_value(state, "key")
        if (isinstance(node.func, ast.Attribute) and
            node.func.attr == 'get_state_value'):
            
            if len(node.args) >= 2 and isinstance(node.args[1], ast.Constant):
                key = node.args[1].value
                self._record_access("read", key, node.lineno)
        
        # Pattern: self.validate_required_state(state, ["key1", "key2"])
        if (isinstance(node.func, ast.Attribute) and
            node.func.attr == 'validate_required_state'):
            
            if len(node.args) >= 2 and isinstance(node.args[1], ast.List):
                for elt in node.args[1].elts:
                    if isinstance(elt, ast.Constant):
                        self._record_access("read", elt.value, node.lineno)
        
        self.generic_visit(node)
    
    def visit_Subscript(self, node: ast.Subscript):
        """Detect state["key"] access patterns."""
        if (isinstance(node.value, ast.Name) and 
            node.value.id == 'state' and
            isinstance(node.slice, ast.Constant)):
            
            key = node.slice.value
            # Determine if read or write based on context
            # This is a simplification - in practice, we'd need more context
            self._record_access("read", key, node.lineno)
        
        self.generic_visit(node)
    
    def visit_Return(self, node: ast.Return):
        """Detect state writes in return statements."""
        if node.value is None:
            return
        
        # Pattern: return {"key": value, ...}
        if isinstance(node.value, ast.Dict):
            self._extract_dict_keys(node.value, node.lineno)
        
        # Pattern: return {**status_update, **result}
        elif isinstance(node.value, ast.Call):
            # Could be dict() constructor or similar
            pass
        
        self.generic_visit(node)
    
    def _extract_dict_keys(self, dict_node: ast.Dict, lineno: int):
        """Extract keys from a dict literal as state writes."""
        for key_node in dict_node.keys:
            if key_node is None:
                # **spread operator, skip
                continue
            if isinstance(key_node, ast.Constant) and isinstance(key_node.value, str):
                # Skip internal/meta keys
                if key_node.value not in {'error_message', 'layer_progress'}:
                    self._record_access("write", key_node.value, lineno)
    
    def _record_access(self, operation: str, key: str, lineno: int):
        """Record a state access."""
        if self.current_class and self.node_name:
            access = StateAccess(
                node_name=self.node_name,
                node_file=self.file_path,
                layer_id=self.layer_id,
                line_number=lineno,
                operation=operation,
                key=key,
                context=self._get_context(lineno)
            )
            self.accesses.append(access)


def analyze_file(file_path: Path) -> tuple[Optional[NodeInfo], list[StateAccess]]:
    """Analyze a single Python file for state access patterns."""
    try:
        source = file_path.read_text()
        tree = ast.parse(source)
    except (SyntaxError, UnicodeDecodeError) as e:
        print(f"Warning: Could not parse {file_path}: {e}", file=sys.stderr)
        return None, []
    
    analyzer = StateFlowAnalyzer(str(file_path), source)
    analyzer.visit(tree)
    
    if analyzer.node_name:
        node_info = NodeInfo(
            name=analyzer.node_name,
            file_path=str(file_path),
            layer_id=analyzer.layer_id,
            node_type=analyzer.node_type,
            reads=list(set(a.key for a in analyzer.accesses if a.operation == "read")),
            writes=list(set(a.key for a in analyzer.accesses if a.operation == "write"))
        )
        return node_info, analyzer.accesses
    
    return None, analyzer.accesses


def analyze_directory(dir_path: Path, layer_filter: Optional[int] = None) -> AnalysisResult:
    """Analyze all Python files in a directory tree."""
    result = AnalysisResult()
    
    # Find all Python files
    python_files = list(dir_path.rglob("*.py"))
    
    # Skip __init__.py and test files
    python_files = [
        f for f in python_files 
        if not f.name.startswith('__') and 'test' not in str(f).lower()
    ]
    
    for file_path in python_files:
        node_info, accesses = analyze_file(file_path)
        
        # Apply layer filter
        if layer_filter is not None:
            if node_info and node_info.layer_id != layer_filter:
                continue
            accesses = [a for a in accesses if a.layer_id == layer_filter]
        
        if node_info:
            result.nodes.append(node_info)
        result.accesses.extend(accesses)
    
    # Compute derived analysis
    result = compute_derived_analysis(result)
    
    return result


def compute_derived_analysis(result: AnalysisResult) -> AnalysisResult:
    """Compute orphans, shadow writes, dependencies, and cycles."""
    
    # Collect all reads and writes by key
    reads_by_key = defaultdict(list)
    writes_by_key = defaultdict(list)
    
    for access in result.accesses:
        if access.operation == "read":
            reads_by_key[access.key].append(access.node_name)
        else:
            writes_by_key[access.key].append(access.node_name)
    
    # Find orphans
    all_read_keys = set(reads_by_key.keys())
    all_write_keys = set(writes_by_key.keys())
    
    result.orphan_writes = list(all_write_keys - all_read_keys)
    result.orphan_reads = list(all_read_keys - all_write_keys)
    
    # Find shadow writes (multiple nodes writing same key)
    result.shadow_writes = {
        key: list(set(nodes)) 
        for key, nodes in writes_by_key.items() 
        if len(set(nodes)) > 1
    }
    
    # Build dependencies (node A writes key X, node B reads key X -> B depends on A)
    for key in all_read_keys & all_write_keys:
        writers = set(writes_by_key[key])
        readers = set(reads_by_key[key])
        for writer in writers:
            for reader in readers:
                if writer != reader:
                    result.dependencies.append((writer, reader, key))
    
    # Detect cycles (simplified - just direct cycles)
    node_to_layer = {n.name: n.layer_id for n in result.nodes}
    for writer, reader, key in result.dependencies:
        writer_layer = node_to_layer.get(writer, -1)
        reader_layer = node_to_layer.get(reader, -1)
        # Potential cycle if reader is in earlier or same layer as writer
        if reader_layer != -1 and writer_layer != -1 and reader_layer <= writer_layer:
            # Check if there's a reverse dependency
            for w2, r2, k2 in result.dependencies:
                if w2 == reader and r2 == writer:
                    result.cycles.append([writer, reader, key, k2])
    
    return result


def generate_mermaid(result: AnalysisResult, trace_key: Optional[str] = None) -> str:
    """Generate a Mermaid flowchart from analysis results."""
    lines = ["flowchart LR"]
    
    # Group nodes by layer
    layers = defaultdict(list)
    for node in result.nodes:
        layers[node.layer_id].append(node)
    
    # Create subgraphs for layers
    for layer_id in sorted(layers.keys()):
        if layer_id < 0:
            continue
        layer_nodes = layers[layer_id]
        layer_name = f"Layer {layer_id}"
        lines.append(f'    subgraph L{layer_id}["{layer_name}"]')
        for node in layer_nodes:
            lines.append(f'        {node.name}["{node.name}"]')
        lines.append("    end")
    
    # Collect all state keys
    all_keys = set()
    for access in result.accesses:
        if trace_key is None or access.key == trace_key:
            all_keys.add(access.key)
    
    # Create state key nodes
    if all_keys:
        lines.append('    subgraph State["State Keys"]')
        for key in sorted(all_keys):
            # Use different shapes for orphans
            if key in result.orphan_writes:
                lines.append(f'        {key}[/"{key}" ⚠️/]')
            elif key in result.orphan_reads:
                lines.append(f'        {key}[\\"{key}" ⚠️\\]')
            else:
                lines.append(f'        {key}(["{key}"])')
        lines.append("    end")
    
    # Create edges
    seen_edges = set()
    for access in result.accesses:
        if trace_key is not None and access.key != trace_key:
            continue
        
        if access.operation == "write":
            edge = f'{access.node_name} -->|writes| {access.key}'
        else:
            edge = f'{access.key} -->|reads| {access.node_name}'
        
        if edge not in seen_edges:
            lines.append(f'    {edge}')
            seen_edges.add(edge)
    
    return '\n'.join(lines)


def generate_summary(result: AnalysisResult, trace_key: Optional[str] = None) -> str:
    """Generate a human-readable summary."""
    lines = []
    
    lines.append("=" * 60)
    lines.append("STATE FLOW ANALYSIS REPORT")
    lines.append("=" * 60)
    
    # Node summary
    lines.append(f"\n📦 NODES ANALYZED: {len(result.nodes)}")
    for node in sorted(result.nodes, key=lambda n: (n.layer_id, n.name)):
        layer_str = f"Layer {node.layer_id}" if node.layer_id >= 0 else "Unknown"
        lines.append(f"  • {node.name} ({layer_str}, {node.node_type})")
        if node.reads:
            lines.append(f"    Reads: {', '.join(sorted(node.reads))}")
        if node.writes:
            lines.append(f"    Writes: {', '.join(sorted(node.writes))}")
    
    # Key trace if requested
    if trace_key:
        lines.append(f"\n🔍 TRACING KEY: {trace_key}")
        key_accesses = [a for a in result.accesses if a.key == trace_key]
        
        writes = [a for a in key_accesses if a.operation == "write"]
        reads = [a for a in key_accesses if a.operation == "read"]
        
        if writes:
            lines.append(f"\n  Writers ({len(writes)}):")
            for a in sorted(writes, key=lambda x: (x.layer_id, x.node_name)):
                lines.append(f"    • {a.node_name} (Layer {a.layer_id}, line {a.line_number})")
        else:
            lines.append(f"\n  ⚠️  NO WRITERS FOUND for '{trace_key}'")
        
        if reads:
            lines.append(f"\n  Readers ({len(reads)}):")
            for a in sorted(reads, key=lambda x: (x.layer_id, x.node_name)):
                lines.append(f"    • {a.node_name} (Layer {a.layer_id}, line {a.line_number})")
        else:
            lines.append(f"\n  ⚠️  NO READERS FOUND for '{trace_key}'")
    
    # Orphan detection
    if result.orphan_writes:
        lines.append(f"\n⚠️  ORPHAN WRITES (written but never read):")
        for key in sorted(result.orphan_writes):
            lines.append(f"  • {key}")
    
    if result.orphan_reads:
        lines.append(f"\n⚠️  ORPHAN READS (read but never written by nodes):")
        for key in sorted(result.orphan_reads):
            lines.append(f"  • {key}")
    
    # Shadow writes
    if result.shadow_writes:
        lines.append(f"\n⚠️  SHADOW WRITES (multiple nodes write same key):")
        for key, nodes in sorted(result.shadow_writes.items()):
            lines.append(f"  • {key}: {', '.join(sorted(nodes))}")
    
    # Cycles
    if result.cycles:
        lines.append(f"\n🔄 POTENTIAL CYCLES DETECTED:")
        for cycle in result.cycles:
            lines.append(f"  • {' <-> '.join(cycle[:2])} via keys {cycle[2:]}")
    
    # Dependencies summary
    lines.append(f"\n🔗 DEPENDENCIES: {len(result.dependencies)} edges")
    
    lines.append("\n" + "=" * 60)
    
    return '\n'.join(lines)


def generate_json(result: AnalysisResult) -> str:
    """Generate JSON output."""
    output = {
        "nodes": [asdict(n) for n in result.nodes],
        "accesses": [asdict(a) for a in result.accesses],
        "orphan_writes": result.orphan_writes,
        "orphan_reads": result.orphan_reads,
        "shadow_writes": result.shadow_writes,
        "dependencies": [
            {"writer": w, "reader": r, "key": k} 
            for w, r, k in result.dependencies
        ],
        "cycles": result.cycles
    }
    return json.dumps(output, indent=2)


def main():
    parser = argparse.ArgumentParser(
        description="Analyze state flow in LangGraph pipelines"
    )
    parser.add_argument(
        "path",
        type=Path,
        help="Path to nodes directory or specific Python file"
    )
    parser.add_argument(
        "--output", "-o",
        choices=["summary", "mermaid", "json"],
        default="summary",
        help="Output format (default: summary)"
    )
    parser.add_argument(
        "--trace", "-t",
        type=str,
        help="Trace a specific state key through the pipeline"
    )
    parser.add_argument(
        "--layer", "-l",
        type=int,
        help="Filter analysis to specific layer"
    )
    parser.add_argument(
        "--detect-orphans",
        action="store_true",
        help="Focus on orphan detection"
    )
    parser.add_argument(
        "--detect-cycles",
        action="store_true",
        help="Focus on cycle detection"
    )
    parser.add_argument(
        "--state-file",
        type=Path,
        help="Path to state.py for validation against defined keys"
    )
    
    args = parser.parse_args()
    
    # Analyze
    if args.path.is_file():
        node_info, accesses = analyze_file(args.path)
        result = AnalysisResult(
            nodes=[node_info] if node_info else [],
            accesses=accesses
        )
        result = compute_derived_analysis(result)
    else:
        result = analyze_directory(args.path, args.layer)
    
    # Generate output
    if args.output == "mermaid":
        print(generate_mermaid(result, args.trace))
    elif args.output == "json":
        print(generate_json(result))
    else:
        print(generate_summary(result, args.trace))


if __name__ == "__main__":
    main()
