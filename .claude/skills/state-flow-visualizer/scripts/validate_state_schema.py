#!/usr/bin/env python3
"""
Validate state usage against TypedDict definition.

Compares actual state key usage in nodes against the keys defined
in the TiCPipelineState TypedDict to find:
- Undeclared keys (used but not in TypedDict)
- Unused keys (in TypedDict but never accessed)
- Type mismatches (when detectable)

Usage:
    python validate_state_schema.py /path/to/nodes --state-file /path/to/state.py
"""

import argparse
import ast
import re
import sys
from pathlib import Path
from dataclasses import dataclass
from typing import Optional

from analyze_state_flow import analyze_directory


@dataclass
class StateKeyDefinition:
    """A key defined in the state TypedDict."""
    name: str
    type_annotation: str
    line_number: int
    is_optional: bool
    default_value: Optional[str] = None


def parse_state_file(state_path: Path) -> dict[str, StateKeyDefinition]:
    """Parse state.py to extract TypedDict key definitions."""
    source = state_path.read_text()
    tree = ast.parse(source)
    
    definitions = {}
    
    for node in ast.walk(tree):
        # Find the TypedDict class definition
        if isinstance(node, ast.ClassDef):
            # Check if it's a TypedDict
            is_typed_dict = False
            for base in node.bases:
                if isinstance(base, ast.Name) and base.id == 'TypedDict':
                    is_typed_dict = True
                elif isinstance(base, ast.Subscript):
                    # Handle TypedDict[...] syntax
                    if isinstance(base.value, ast.Name) and base.value.id == 'TypedDict':
                        is_typed_dict = True
            
            # Also check keywords for total=False pattern
            for keyword in node.keywords:
                if keyword.arg == 'total':
                    pass  # TypedDict with total=False
            
            if is_typed_dict or 'State' in node.name:
                # Extract annotated assignments
                for item in node.body:
                    if isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name):
                        key_name = item.target.id
                        type_str = ast.unparse(item.annotation) if hasattr(ast, 'unparse') else str(item.annotation)
                        
                        is_optional = 'Optional' in type_str or type_str.startswith('list') or type_str.startswith('dict')
                        
                        definitions[key_name] = StateKeyDefinition(
                            name=key_name,
                            type_annotation=type_str,
                            line_number=item.lineno,
                            is_optional=is_optional
                        )
    
    # Also look for create_initial_state function to find default values
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and 'initial_state' in node.name.lower():
            # Look for the return statement with dict
            for item in ast.walk(node):
                if isinstance(item, ast.Call):
                    # Look for keyword arguments
                    for kw in item.keywords:
                        if kw.arg and kw.arg in definitions:
                            try:
                                definitions[kw.arg].default_value = ast.unparse(kw.value)
                            except:
                                pass
    
    return definitions


def validate_state_usage(
    nodes_path: Path,
    state_path: Path
) -> tuple[list[str], list[str], list[str]]:
    """
    Validate state usage against schema.
    
    Returns:
        Tuple of (undeclared_keys, unused_keys, warnings)
    """
    # Get defined keys
    definitions = parse_state_file(state_path)
    defined_keys = set(definitions.keys())
    
    # Get used keys
    result = analyze_directory(nodes_path)
    
    read_keys = set()
    write_keys = set()
    for access in result.accesses:
        if access.operation == "read":
            read_keys.add(access.key)
        else:
            write_keys.add(access.key)
    
    used_keys = read_keys | write_keys
    
    # Find discrepancies
    undeclared = used_keys - defined_keys
    unused = defined_keys - used_keys
    
    # Generate warnings
    warnings = []
    
    # Keys that are read but never written (might be set in initial state)
    read_only = read_keys - write_keys
    for key in read_only:
        if key in definitions:
            defn = definitions[key]
            if defn.default_value:
                warnings.append(
                    f"'{key}' is read but only initialized in create_initial_state()"
                )
            elif not defn.is_optional:
                warnings.append(
                    f"'{key}' is read but never written and has no default - may cause KeyError"
                )
    
    # Keys that are written but never read
    write_only = write_keys - read_keys
    for key in write_only:
        warnings.append(f"'{key}' is written but never read - potential orphan")
    
    return list(undeclared), list(unused), warnings


def main():
    parser = argparse.ArgumentParser(
        description="Validate state usage against TypedDict schema"
    )
    parser.add_argument(
        "nodes_path",
        type=Path,
        help="Path to nodes directory"
    )
    parser.add_argument(
        "--state-file", "-s",
        type=Path,
        required=True,
        help="Path to state.py file"
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Treat warnings as errors"
    )
    
    args = parser.parse_args()
    
    if not args.state_file.exists():
        print(f"Error: State file not found: {args.state_file}", file=sys.stderr)
        sys.exit(1)
    
    undeclared, unused, warnings = validate_state_usage(
        args.nodes_path,
        args.state_file
    )
    
    # Print results
    print("=" * 60)
    print("STATE SCHEMA VALIDATION")
    print("=" * 60)
    
    exit_code = 0
    
    if undeclared:
        print(f"\n❌ UNDECLARED KEYS ({len(undeclared)}):")
        print("   These keys are used in nodes but not defined in TypedDict:")
        for key in sorted(undeclared):
            print(f"   • {key}")
        exit_code = 1
    else:
        print("\n✅ All used keys are declared in TypedDict")
    
    if unused:
        print(f"\n⚠️  UNUSED KEYS ({len(unused)}):")
        print("   These keys are defined but never accessed by nodes:")
        for key in sorted(unused):
            print(f"   • {key}")
        # Don't fail on unused keys (might be used by external code)
    else:
        print("\n✅ All declared keys are used")
    
    if warnings:
        print(f"\n⚠️  WARNINGS ({len(warnings)}):")
        for warning in warnings:
            print(f"   • {warning}")
        if args.strict:
            exit_code = 1
    
    print("\n" + "=" * 60)
    
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
