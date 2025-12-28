#!/usr/bin/env python3
"""
Node Linter - Validate LangGraph node implementations for common errors.

Checks for:
- State key typos (against TypedDict definition)
- Incomplete error handling
- Missing required patterns
- Inconsistent naming
- Silent failure patterns

Usage:
    python lint_node.py path/to/node.py --state-file path/to/state.py
    python lint_node.py path/to/nodes/ --state-file path/to/state.py
"""

import argparse
import ast
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional
from difflib import get_close_matches


@dataclass
class LintIssue:
    """A linting issue found in the code."""
    severity: str  # "error", "warning", "info"
    category: str
    message: str
    file: str
    line: int
    suggestion: Optional[str] = None


@dataclass
class LintResult:
    """Complete lint results for a file."""
    file_path: str
    node_name: Optional[str]
    issues: list[LintIssue] = field(default_factory=list)
    
    @property
    def error_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == "error")
    
    @property
    def warning_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == "warning")


class NodeLinter(ast.NodeVisitor):
    """AST visitor that lints a node file."""
    
    REQUIRED_BASE_CLASSES = {'BaseNode', 'BaseLLMNode', 'BaseDeterministicNode'}
    
    # Patterns that should be present
    REQUIRED_PATTERNS = {
        'error_handling': r'except\s+\w+',
        'logging': r'self\.logger\.',
        'state_read': r'state\.get\(',
    }
    
    # Anti-patterns to detect
    ANTI_PATTERNS = {
        'bare_except': (r'except\s*:', 'Bare except catches all exceptions including KeyboardInterrupt'),
        'silent_return': (r'return\s*\{\s*\}', 'Empty return may cause silent failures'),
        'json_load_large': (r'json\.load\(', 'json.load() may cause OOM on large files - use streaming'),
    }
    
    def __init__(self, file_path: str, source_code: str, valid_state_keys: set):
        self.file_path = file_path
        self.source_code = source_code
        self.source_lines = source_code.splitlines()
        self.valid_state_keys = valid_state_keys
        self.issues: list[LintIssue] = []
        self.node_name: Optional[str] = None
        self.layer_id: int = -1
        self.in_node_class = False
        self.in_process_method = False
        self.has_error_handling = False
        self.has_escalation = False
        self.return_keys: set = set()
        self.read_keys: set = set()
        
    def add_issue(self, severity: str, category: str, message: str, 
                  line: int, suggestion: Optional[str] = None):
        self.issues.append(LintIssue(
            severity=severity,
            category=category,
            message=message,
            file=self.file_path,
            line=line,
            suggestion=suggestion
        ))
    
    def visit_ClassDef(self, node: ast.ClassDef):
        base_names = [b.id if isinstance(b, ast.Name) else 
                      b.attr if isinstance(b, ast.Attribute) else '' 
                      for b in node.bases]
        
        if any(b in self.REQUIRED_BASE_CLASSES for b in base_names):
            self.in_node_class = True
            self.node_name = None
            self.layer_id = -1
            
            # Extract metadata
            for item in node.body:
                if isinstance(item, ast.Assign):
                    for target in item.targets:
                        if isinstance(target, ast.Name):
                            if target.id == 'node_name' and isinstance(item.value, ast.Constant):
                                self.node_name = item.value.value
                            elif target.id == 'layer_id' and isinstance(item.value, ast.Constant):
                                self.layer_id = item.value.value
            
            # Check node_name matches filename
            expected_name = Path(self.file_path).stem
            if self.node_name and self.node_name != expected_name:
                # Allow for slight variations
                if self.node_name.replace('_', '') != expected_name.replace('_', ''):
                    self.add_issue(
                        "warning", "naming",
                        f"node_name '{self.node_name}' doesn't match filename '{expected_name}'",
                        node.lineno,
                        f"Consider renaming to '{expected_name}'"
                    )
            
            # Check layer_id matches directory
            path_layer = self._extract_layer_from_path()
            if path_layer >= 0 and self.layer_id >= 0 and path_layer != self.layer_id:
                self.add_issue(
                    "error", "structure",
                    f"layer_id={self.layer_id} doesn't match directory layer{path_layer}",
                    node.lineno
                )
        
        self.generic_visit(node)
        self.in_node_class = False
    
    def _extract_layer_from_path(self) -> int:
        match = re.search(r'layer(\d+)', self.file_path)
        return int(match.group(1)) if match else -1
    
    def visit_FunctionDef(self, node: ast.FunctionDef):
        if self.in_node_class and node.name == 'process':
            self.in_process_method = True
            self.generic_visit(node)
            self.in_process_method = False
            
            # Check completeness after visiting process method
            self._check_process_completeness(node)
        else:
            self.generic_visit(node)
    
    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef):
        self.visit_FunctionDef(node)
    
    def visit_Call(self, node: ast.Call):
        if not self.in_node_class:
            self.generic_visit(node)
            return
        
        # Check state.get() calls
        if (isinstance(node.func, ast.Attribute) and 
            node.func.attr == 'get' and
            isinstance(node.func.value, ast.Name) and
            node.func.value.id == 'state'):
            
            if node.args and isinstance(node.args[0], ast.Constant):
                key = node.args[0].value
                self.read_keys.add(key)
                self._validate_state_key(key, node.lineno, "read")
                
                # Check for missing default on required keys
                if len(node.args) == 1 and not node.keywords:
                    self.add_issue(
                        "warning", "robustness",
                        f"state.get('{key}') without default - may return None",
                        node.lineno,
                        f"Use state.get('{key}', []) or similar"
                    )
        
        # Check for escalation creation
        if (isinstance(node.func, ast.Attribute) and 
            'escalation' in node.func.attr.lower()):
            self.has_escalation = True
        
        self.generic_visit(node)
    
    def visit_ExceptHandler(self, node: ast.ExceptHandler):
        self.has_error_handling = True
        
        # Check for bare except
        if node.type is None:
            self.add_issue(
                "warning", "error_handling",
                "Bare 'except:' catches all exceptions including KeyboardInterrupt",
                node.lineno,
                "Use 'except Exception:' or more specific exceptions"
            )
        
        self.generic_visit(node)
    
    def visit_Return(self, node: ast.Return):
        if not self.in_process_method:
            self.generic_visit(node)
            return
        
        if node.value is None:
            self.add_issue(
                "warning", "completeness",
                "Return without value in process() - should return state update dict",
                node.lineno
            )
            return
        
        # Check for empty return
        if isinstance(node.value, ast.Dict) and len(node.value.keys) == 0:
            self.add_issue(
                "warning", "completeness",
                "Empty dict return - downstream nodes won't know this ran",
                node.lineno,
                "Consider returning status or processing info"
            )
        
        # Extract return keys
        if isinstance(node.value, ast.Dict):
            for key_node in node.value.keys:
                if key_node is None:
                    continue
                if isinstance(key_node, ast.Constant) and isinstance(key_node.value, str):
                    key = key_node.value
                    self.return_keys.add(key)
                    self._validate_state_key(key, node.lineno, "write")
        
        self.generic_visit(node)
    
    def _validate_state_key(self, key: str, line: int, operation: str):
        """Validate a state key against known valid keys."""
        if not self.valid_state_keys:
            return
        
        # Skip meta keys
        if key in {'error_message', 'layer_progress', 'escalations', 'messages'}:
            return
        
        if key not in self.valid_state_keys:
            # Find similar keys
            close_matches = get_close_matches(key, self.valid_state_keys, n=3, cutoff=0.6)
            
            if close_matches:
                self.add_issue(
                    "error", "state_key",
                    f"Unknown state key '{key}' in {operation} operation",
                    line,
                    f"Did you mean: {', '.join(close_matches)}?"
                )
            else:
                self.add_issue(
                    "warning", "state_key",
                    f"State key '{key}' not in TypedDict definition",
                    line,
                    "Add to TiCPipelineState if intentional"
                )
    
    def _check_process_completeness(self, node: ast.FunctionDef):
        """Check process method for completeness."""
        # Must have error handling
        if not self.has_error_handling:
            self.add_issue(
                "warning", "completeness",
                "process() has no try/except - errors will crash pipeline",
                node.lineno,
                "Add try/except with escalation creation"
            )
        
        # Check for logging
        source_segment = ast.get_source_segment(self.source_code, node) or ""
        if 'self.logger' not in source_segment:
            self.add_issue(
                "info", "observability",
                "process() has no logging - debugging will be difficult",
                node.lineno
            )
    
    def check_anti_patterns(self):
        """Check for anti-patterns in the source code."""
        for name, (pattern, message) in self.ANTI_PATTERNS.items():
            for i, line in enumerate(self.source_lines, 1):
                if re.search(pattern, line):
                    # Skip comments
                    if line.strip().startswith('#'):
                        continue
                    self.add_issue(
                        "warning", "anti_pattern",
                        message,
                        i
                    )


def parse_state_file(state_path: Path) -> set:
    """Extract valid state keys from state.py."""
    if not state_path.exists():
        return set()
    
    try:
        source = state_path.read_text()
        tree = ast.parse(source)
        
        keys = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef) and 'State' in node.name:
                for item in node.body:
                    if isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name):
                        keys.add(item.target.id)
        
        return keys
    except Exception:
        return set()


def lint_file(file_path: Path, valid_state_keys: set) -> LintResult:
    """Lint a single file."""
    result = LintResult(file_path=str(file_path), node_name=None)
    
    try:
        source = file_path.read_text()
        tree = ast.parse(source)
    except SyntaxError as e:
        result.issues.append(LintIssue(
            severity="error",
            category="syntax",
            message=f"Syntax error: {e}",
            file=str(file_path),
            line=e.lineno or 0
        ))
        return result
    except Exception as e:
        result.issues.append(LintIssue(
            severity="error",
            category="parse",
            message=f"Could not parse: {e}",
            file=str(file_path),
            line=0
        ))
        return result
    
    linter = NodeLinter(str(file_path), source, valid_state_keys)
    linter.visit(tree)
    linter.check_anti_patterns()
    
    result.node_name = linter.node_name
    result.issues = linter.issues
    
    return result


def format_results(results: list[LintResult], verbose: bool = False) -> str:
    """Format lint results for display."""
    lines = []
    total_errors = sum(r.error_count for r in results)
    total_warnings = sum(r.warning_count for r in results)
    
    lines.append("=" * 70)
    lines.append("LANGGRAPH NODE LINT RESULTS")
    lines.append("=" * 70)
    
    for result in results:
        if not result.issues and not verbose:
            continue
        
        node_display = result.node_name or Path(result.file_path).stem
        status = "❌" if result.error_count else ("⚠️" if result.warning_count else "✅")
        
        lines.append(f"\n{status} {node_display}")
        lines.append(f"   File: {result.file_path}")
        
        if not result.issues:
            lines.append("   No issues found")
            continue
        
        # Group by severity
        for severity in ["error", "warning", "info"]:
            severity_issues = [i for i in result.issues if i.severity == severity]
            if not severity_issues:
                continue
            
            icon = {"error": "❌", "warning": "⚠️", "info": "ℹ️"}[severity]
            for issue in severity_issues:
                lines.append(f"   {icon} Line {issue.line}: [{issue.category}] {issue.message}")
                if issue.suggestion:
                    lines.append(f"      💡 {issue.suggestion}")
    
    # Summary
    lines.append("\n" + "-" * 70)
    lines.append(f"SUMMARY: {len(results)} files, {total_errors} errors, {total_warnings} warnings")
    
    if total_errors:
        lines.append("❌ FAILED - Fix errors before proceeding")
    elif total_warnings:
        lines.append("⚠️  PASSED WITH WARNINGS - Review suggested")
    else:
        lines.append("✅ PASSED - All checks passed")
    
    lines.append("=" * 70)
    
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(
        description="Lint LangGraph node files for common errors"
    )
    parser.add_argument(
        "path",
        type=Path,
        help="Path to node file or directory"
    )
    parser.add_argument(
        "--state-file", "-s",
        type=Path,
        help="Path to state.py for key validation"
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Show all files, not just those with issues"
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Treat warnings as errors"
    )
    
    args = parser.parse_args()
    
    # Get valid state keys
    valid_state_keys = set()
    if args.state_file:
        valid_state_keys = parse_state_file(args.state_file)
    
    # Collect files to lint
    if args.path.is_file():
        files = [args.path]
    else:
        files = [f for f in args.path.rglob("*.py") 
                 if not f.name.startswith('__') and 'test' not in str(f).lower()]
    
    # Lint files
    results = [lint_file(f, valid_state_keys) for f in files]
    
    # Output
    print(format_results(results, args.verbose))
    
    # Exit code
    total_errors = sum(r.error_count for r in results)
    total_warnings = sum(r.warning_count for r in results)
    
    if total_errors:
        sys.exit(1)
    elif args.strict and total_warnings:
        sys.exit(1)
    else:
        sys.exit(0)


if __name__ == "__main__":
    main()
