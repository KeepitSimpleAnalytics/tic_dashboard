#!/usr/bin/env python3
"""
Generate node dependency graphs from state flow analysis.

Creates DOT format graphs showing which nodes depend on which other nodes
based on shared state keys.

Usage:
    python generate_dependency_graph.py /path/to/nodes [--output dot|png|svg]
"""

import argparse
import subprocess
import sys
from pathlib import Path
from collections import defaultdict
from dataclasses import dataclass

# Import from sibling script
from analyze_state_flow import analyze_directory, AnalysisResult


@dataclass
class DependencyEdge:
    """Represents a dependency between two nodes."""
    upstream: str
    downstream: str
    keys: list[str]
    is_cross_layer: bool
    upstream_layer: int
    downstream_layer: int


def build_dependency_graph(result: AnalysisResult) -> list[DependencyEdge]:
    """Build dependency edges from analysis result."""
    
    # Group dependencies by node pair
    pair_to_keys = defaultdict(list)
    for writer, reader, key in result.dependencies:
        pair_to_keys[(writer, reader)].append(key)
    
    # Build node to layer mapping
    node_to_layer = {n.name: n.layer_id for n in result.nodes}
    
    edges = []
    for (upstream, downstream), keys in pair_to_keys.items():
        up_layer = node_to_layer.get(upstream, -1)
        down_layer = node_to_layer.get(downstream, -1)
        
        edges.append(DependencyEdge(
            upstream=upstream,
            downstream=downstream,
            keys=keys,
            is_cross_layer=(up_layer != down_layer),
            upstream_layer=up_layer,
            downstream_layer=down_layer
        ))
    
    return edges


def generate_dot(result: AnalysisResult, edges: list[DependencyEdge]) -> str:
    """Generate DOT format graph."""
    lines = [
        'digraph StateFlow {',
        '    rankdir=LR;',
        '    node [shape=box, style=filled];',
        '    edge [fontsize=10];',
        ''
    ]
    
    # Color scheme for layers
    layer_colors = {
        0: '#E8F5E9',  # Green - Governance
        1: '#E3F2FD',  # Blue - Source Intelligence
        2: '#FFF3E0',  # Orange - File Intelligence
        3: '#F3E5F5',  # Purple - Identity Resolution
        4: '#E0F7FA',  # Cyan - Procedure Intelligence
        5: '#FFF8E1',  # Amber - Rate Intelligence
        6: '#FFEBEE',  # Red - Quality Assurance
        8: '#E8EAF6',  # Indigo - Analytics
    }
    
    # Group nodes by layer
    layers = defaultdict(list)
    for node in result.nodes:
        layers[node.layer_id].append(node)
    
    # Create subgraphs for layers
    for layer_id in sorted(layers.keys()):
        if layer_id < 0:
            continue
        
        color = layer_colors.get(layer_id, '#F5F5F5')
        lines.append(f'    subgraph cluster_layer{layer_id} {{')
        lines.append(f'        label="Layer {layer_id}";')
        lines.append(f'        style=filled;')
        lines.append(f'        color="{color}";')
        
        for node in layers[layer_id]:
            node_color = '#BBDEFB' if node.node_type == 'llm' else '#C8E6C9'
            lines.append(f'        {node.name} [fillcolor="{node_color}"];')
        
        lines.append('    }')
        lines.append('')
    
    # Add edges
    for edge in edges:
        key_label = ', '.join(edge.keys[:3])
        if len(edge.keys) > 3:
            key_label += f' (+{len(edge.keys) - 3})'
        
        style = 'dashed' if edge.is_cross_layer else 'solid'
        color = '#1976D2' if edge.is_cross_layer else '#424242'
        
        lines.append(
            f'    {edge.upstream} -> {edge.downstream} '
            f'[label="{key_label}", style={style}, color="{color}"];'
        )
    
    lines.append('}')
    return '\n'.join(lines)


def generate_summary(edges: list[DependencyEdge]) -> str:
    """Generate text summary of dependencies."""
    lines = [
        "=" * 60,
        "NODE DEPENDENCY SUMMARY",
        "=" * 60,
        ""
    ]
    
    # Group by downstream node
    deps_by_downstream = defaultdict(list)
    for edge in edges:
        deps_by_downstream[edge.downstream].append(edge)
    
    for downstream in sorted(deps_by_downstream.keys()):
        upstream_edges = deps_by_downstream[downstream]
        lines.append(f"📦 {downstream} depends on:")
        for edge in sorted(upstream_edges, key=lambda e: e.upstream):
            key_str = ', '.join(edge.keys)
            cross = " (cross-layer)" if edge.is_cross_layer else ""
            lines.append(f"   ← {edge.upstream} via [{key_str}]{cross}")
        lines.append("")
    
    # Nodes with no dependencies
    all_nodes = set()
    dependent_nodes = set(e.downstream for e in edges)
    upstream_nodes = set(e.upstream for e in edges)
    all_nodes = dependent_nodes | upstream_nodes
    
    roots = upstream_nodes - dependent_nodes
    if roots:
        lines.append("🌱 ROOT NODES (no dependencies):")
        for node in sorted(roots):
            lines.append(f"   • {node}")
        lines.append("")
    
    leaves = dependent_nodes - upstream_nodes
    if leaves:
        lines.append("🍂 LEAF NODES (nothing depends on them):")
        for node in sorted(leaves):
            lines.append(f"   • {node}")
    
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(
        description="Generate node dependency graphs"
    )
    parser.add_argument(
        "path",
        type=Path,
        help="Path to nodes directory"
    )
    parser.add_argument(
        "--output", "-o",
        choices=["dot", "summary", "png", "svg"],
        default="summary",
        help="Output format"
    )
    parser.add_argument(
        "--outfile", "-f",
        type=Path,
        help="Output file path (for png/svg)"
    )
    
    args = parser.parse_args()
    
    # Analyze
    result = analyze_directory(args.path)
    edges = build_dependency_graph(result)
    
    if args.output == "summary":
        print(generate_summary(edges))
    elif args.output == "dot":
        print(generate_dot(result, edges))
    elif args.output in ("png", "svg"):
        dot_content = generate_dot(result, edges)
        outfile = args.outfile or Path(f"dependency_graph.{args.output}")
        
        # Try to use graphviz
        try:
            process = subprocess.run(
                ["dot", f"-T{args.output}", "-o", str(outfile)],
                input=dot_content,
                text=True,
                capture_output=True
            )
            if process.returncode == 0:
                print(f"Generated: {outfile}")
            else:
                print(f"Graphviz error: {process.stderr}", file=sys.stderr)
                print("\nDOT output (install graphviz to render):")
                print(dot_content)
        except FileNotFoundError:
            print("Graphviz not installed. DOT output:", file=sys.stderr)
            print(dot_content)


if __name__ == "__main__":
    main()
