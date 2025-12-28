# LangGraph Validation Checklists

Detailed checklists for validating specific LangGraph patterns and structures.

## StateGraph Checklist

```
### Basic StateGraph Validation

Definition:
- [ ] State class defined with TypedDict
- [ ] All state keys have type annotations
- [ ] Reducer annotations for list/append keys: `Annotated[list, add]`
- [ ] No Optional types without explicit None handling

Graph Construction:
- [ ] `StateGraph(StateClass)` uses correct state class
- [ ] `add_node(name, function)` - name is string, function is callable
- [ ] `set_entry_point(name)` - name matches existing node
- [ ] `add_edge(from, to)` - both nodes exist
- [ ] `compile()` called before invocation

Entry/Exit:
- [ ] Exactly one entry point
- [ ] END reachable from all non-terminal nodes
- [ ] No dead-end nodes (except END)
```

## Conditional Edge Checklist

```
### Conditional Edge Validation

Condition Function:
- [ ] Returns string (not None, not int, not bool)
- [ ] Return values are exhaustive (cover all cases)
- [ ] Pure function (no side effects)
- [ ] Handles edge cases / invalid state gracefully

Path Map:
- [ ] Every possible return value has a mapping
- [ ] Keys exactly match condition function returns
- [ ] Values are valid node names or END
- [ ] Consider adding "__default__" for safety

Example Validation:
```python
# Condition function
def route_decision(state: State) -> str:
    if state["error"]:
        return "handle_error"  # Must be in path_map
    if state["done"]:
        return "finish"        # Must be in path_map
    return "continue"          # Must be in path_map

# Path map must cover: "handle_error", "finish", "continue"
path_map = {
    "handle_error": "error_node",
    "finish": END,
    "continue": "process_node",
    # Optional: "__default__": "fallback_node"
}
```

Validation:
- [ ] Traced all code paths in condition function
- [ ] All return statements identified
- [ ] All returns present in path_map
- [ ] No string literals that don't match
```

## Tool Node Checklist

```
### Tool-Calling Node Validation

Model Configuration:
- [ ] Model supports tool calling (not all do)
- [ ] Tools bound: `model.bind_tools([tool1, tool2])`
- [ ] Tool schemas are valid JSON Schema

Tool Definition:
- [ ] `@tool` decorator applied
- [ ] Docstring present (used for tool description)
- [ ] Type hints on all parameters
- [ ] Return type annotated

Tool Node Pattern:
- [ ] ToolNode created: `tool_node = ToolNode([tool1, tool2])`
- [ ] Added to graph: `graph.add_node("tools", tool_node)`
- [ ] Conditional routing after agent: agent → should_continue → tools/end
- [ ] Edge back from tools to agent for multi-step

State for Tools:
- [ ] `messages` key in state (usually required)
- [ ] Messages reducer handles ToolMessage
- [ ] Tool results properly formatted
```

## Subgraph Composition Checklist

```
### Subgraph Validation

Subgraph Definition:
- [ ] Subgraph has its own StateGraph
- [ ] Subgraph state is subset of parent state (or mapped)
- [ ] Subgraph compiled before adding to parent

Adding Subgraph:
- [ ] `parent.add_node("subgraph_name", subgraph.compile())`
- [ ] Entry/exit state keys align with parent

State Mapping (if different):
```python
# If subgraph uses different state keys
def enter_subgraph(state: ParentState) -> SubgraphState:
    return {"sub_key": state["parent_key"]}

def exit_subgraph(state: SubgraphState) -> ParentState:
    return {"parent_key": state["sub_key"]}
```

Validation:
- [ ] Input mapping covers all required subgraph keys
- [ ] Output mapping covers all parent expectations
- [ ] Types compatible at boundaries
```

## Checkpointing Checklist

```
### Persistence/Checkpointing Validation

Checkpointer Setup:
- [ ] Checkpointer instantiated: `SqliteSaver.from_conn_string(":memory:")`
- [ ] Passed to compile: `graph.compile(checkpointer=checkpointer)`
- [ ] Thread ID provided at runtime: `config = {"configurable": {"thread_id": "1"}}`

State Serializability:
- [ ] No lambda functions in state
- [ ] No open file handles in state
- [ ] No generator objects in state
- [ ] No unpicklable objects
- [ ] Custom objects have __getstate__/__setstate__ if needed

Resume Testing:
- [ ] Run graph partially
- [ ] Kill/interrupt execution
- [ ] Resume with same thread_id
- [ ] Verify state restored correctly
- [ ] Verify execution continues from checkpoint

Human-in-the-Loop:
- [ ] `interrupt_before` or `interrupt_after` configured
- [ ] Interrupt points are valid node names
- [ ] Resume logic handles user input
```

## Multi-Agent Composition Checklist

```
### Multi-Agent Graph Validation

Agent Definitions:
For each agent:
- [ ] Agent has clear responsibility
- [ ] Agent has bound tools (if needed)
- [ ] Agent system prompt defines role
- [ ] Agent output format is consistent

Routing Between Agents:
- [ ] Router/supervisor determines next agent
- [ ] Routing logic covers all agents
- [ ] Termination condition defined
- [ ] Maximum iterations/turns limited

Shared State:
- [ ] Message history shared appropriately
- [ ] Agent-specific state isolated if needed
- [ ] Handoff state (what agent needs to know from prior)

Coordination Pattern:
Identify which pattern:
- [ ] Supervisor (one agent routes to others)
- [ ] Round-robin (fixed order)
- [ ] Hierarchical (nested supervisors)
- [ ] Collaborative (agents negotiate)

Pattern validated against implementation.
```

## TiC-Specific Validation Checklist

```
### TiC Agent Implementation Validation

Layer Compliance:
- [ ] Agent belongs to correct layer (0-8)
- [ ] Agent only depends on lower layers (no upward deps)
- [ ] Agent outputs feed appropriate next layer

Model Assignment:
- [ ] LLM matches spec (GPT-OSS-120B, DeepSeek-R1-32B, etc.)
- [ ] Deterministic agents have NO LLM calls
- [ ] Model endpoint configured correctly

State Keys for TiC:
Common state keys to validate:
- [ ] payer_id: str
- [ ] file_path: str
- [ ] validation_results: dict
- [ ] escalation_required: bool
- [ ] errors: list[str]

Pipeline Integration:
- [ ] Pipeline Conductor can invoke agent
- [ ] Agent reports status back to conductor
- [ ] Escalation path to Escalation Agent works
- [ ] Checkpointing enables resume on failure

CLI Mapping:
- [ ] CLI command exists per spec
- [ ] CLI invokes correct graph entry point
- [ ] CLI passes arguments to state correctly
- [ ] CLI outputs match spec (JSON, report, etc.)
```

## Error Handling Checklist

```
### Error Handling Validation

Within Nodes:
- [ ] Try/catch around external calls
- [ ] Errors captured in state (not just logged)
- [ ] Partial results preserved on error
- [ ] Error type/message captured for debugging

Error Routing:
- [ ] Conditional edge checks for errors
- [ ] Error path leads to error handler node
- [ ] Error handler can escalate or retry
- [ ] Fatal errors reach END cleanly

Recovery:
- [ ] Retry logic for transient failures
- [ ] Exponential backoff if retrying
- [ ] Maximum retry limit defined
- [ ] Circuit breaker for repeated failures

State After Error:
- [ ] State is consistent (no partial updates)
- [ ] Error flag set: `state["error"] = True`
- [ ] Error details captured: `state["error_message"] = str(e)`
- [ ] Subsequent nodes check error flag
```

## Performance Validation Checklist

```
### Performance Validation

Node Efficiency:
- [ ] No redundant LLM calls
- [ ] Batch operations where possible
- [ ] Caching for repeated lookups
- [ ] Async where I/O bound

Memory:
- [ ] State doesn't grow unbounded
- [ ] Large data moved to external storage
- [ ] Message history trimmed if too long
- [ ] No memory leaks in long-running graphs

Parallelization:
- [ ] Independent nodes can run parallel
- [ ] Fan-out/fan-in pattern where applicable
- [ ] No unnecessary sequential dependencies

Timeouts:
- [ ] LLM call timeouts configured
- [ ] External API timeouts configured
- [ ] Overall graph timeout (if needed)
- [ ] Timeout handling doesn't corrupt state
```

## Validation Report Template

```markdown
# LangGraph Validation Report

**Component**: [Agent/Subgraph name]
**Spec Reference**: [Link to spec if applicable]
**Validator**: [Claude/Human]
**Date**: [YYYY-MM-DD]

## Summary
- **Status**: PASS / FAIL / WARNINGS
- **Critical Issues**: [count]
- **Warnings**: [count]
- **Checks Passed**: [count]/[total]

## Graph Structure
[Checklist results]

## State Schema
[Checklist results]

## Spec Compliance
[Checklist results - if applicable]

## Integration Points
[Checklist results - if applicable]

## Runtime Readiness
[Checklist results]

## Issues Detail

### Critical (Block deployment)
| ID | Issue | Location | Fix |
|----|-------|----------|-----|
| C1 | [desc] | [loc] | [fix] |

### Warnings (Should fix)
| ID | Issue | Location | Recommendation |
|----|-------|----------|----------------|
| W1 | [desc] | [loc] | [rec] |

## Sign-off
- [ ] All critical issues resolved
- [ ] Warnings acknowledged or fixed
- [ ] Ready for integration testing
```
