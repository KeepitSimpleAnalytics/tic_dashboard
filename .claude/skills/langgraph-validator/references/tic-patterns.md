# TiC Agent System LangGraph Patterns

Reference patterns for implementing the TiC agent system with LangGraph.

## Core State Schema

The master state that flows through the TiC pipeline:

```python
from typing import TypedDict, Annotated, Optional, Literal
from langgraph.graph import add_messages
from datetime import datetime

class TiCState(TypedDict):
    """Master state for TiC pipeline execution."""
    
    # Pipeline metadata
    run_id: str
    payer_id: str
    period: str  # e.g., "2025-Q4"
    started_at: datetime
    current_layer: int
    
    # File tracking
    source_urls: list[str]
    downloaded_files: list[str]
    validated_files: list[str]
    
    # Processing results
    toc_data: Optional[dict]
    mrf_data: Optional[dict]
    rates: list[dict]
    providers: list[dict]
    
    # Quality signals
    validation_results: list[dict]
    anomalies: list[dict]
    
    # Control flow
    errors: Annotated[list[str], lambda x, y: x + y]  # Reducer: append
    escalations: Annotated[list[dict], lambda x, y: x + y]
    status: Literal["running", "paused", "completed", "failed"]
    escalation_required: bool
    
    # Agent communication (for LLM agents)
    messages: Annotated[list, add_messages]
```

### State Key Contracts

| Key | Written By | Read By | Notes |
|-----|-----------|---------|-------|
| `source_urls` | URL Scout | Download Agent | List of validated URLs |
| `downloaded_files` | Download Agent | Integrity Checker | File paths in staging |
| `validated_files` | Integrity Checker | TOC Expert, MRF Expert | Only valid files |
| `toc_data` | TOC Expert | Plan Classifier, MRF Expert | Parsed TOC structure |
| `rates` | MRF Expert | Rate Intelligence layer | Extracted rate records |
| `errors` | Any agent | Pipeline Conductor | Accumulated errors |
| `escalations` | QA agents | Escalation Agent | Issues needing review |

## Layer Subgraph Pattern

Each layer is implemented as a subgraph:

```python
from langgraph.graph import StateGraph, END

def create_layer_1_subgraph():
    """Layer 1: Source Intelligence subgraph."""
    
    graph = StateGraph(TiCState)
    
    # Add nodes
    graph.add_node("payer_expert", payer_expert_node)
    graph.add_node("url_scout", url_scout_node)
    graph.add_node("change_detector", change_detector_node)
    graph.add_node("download_agent", download_agent_node)
    graph.add_node("integrity_checker", integrity_checker_node)
    
    # Define flow
    graph.set_entry_point("payer_expert")
    graph.add_edge("payer_expert", "url_scout")
    graph.add_edge("url_scout", "change_detector")
    graph.add_conditional_edges(
        "change_detector",
        route_on_change,
        {
            "changed": "download_agent",
            "unchanged": END,  # Skip download if no changes
        }
    )
    graph.add_edge("download_agent", "integrity_checker")
    graph.add_conditional_edges(
        "integrity_checker",
        route_on_integrity,
        {
            "valid": END,
            "invalid": "download_agent",  # Retry download
            "failed": END,  # Give up, errors in state
        }
    )
    
    return graph.compile()
```

## Node Implementation Patterns

### Deterministic Node (No LLM)

```python
def change_detector_node(state: TiCState) -> dict:
    """
    Change Detector - Deterministic agent.
    Checks ETags/hashes, no LLM needed.
    """
    urls = state["source_urls"]
    changed_urls = []
    
    for url in urls:
        # Pure algorithmic check
        current_etag = fetch_etag(url)
        previous_etag = get_stored_etag(state["payer_id"], url)
        
        if current_etag != previous_etag:
            changed_urls.append(url)
            store_etag(state["payer_id"], url, current_etag)
    
    return {
        "source_urls": changed_urls,  # Only changed URLs proceed
        "status": "running"
    }
```

### LLM Agent Node (With Tools)

```python
from langchain_ollama import ChatOllama
from langchain_core.tools import tool
from langgraph.prebuilt import create_react_agent

@tool
def lookup_payer_profile(payer_id: str) -> dict:
    """Look up known information about a payer's TiC file patterns."""
    # RAG retrieval from payer knowledge base
    return rag_retrieve(f"payer:{payer_id}")

@tool
def record_payer_anomaly(payer_id: str, anomaly: str) -> str:
    """Record an anomaly in payer behavior for human review."""
    store_anomaly(payer_id, anomaly)
    return f"Anomaly recorded: {anomaly}"

def create_payer_expert_agent():
    """Payer Expert - LLM agent with GPT-OSS-120B."""
    
    model = ChatOllama(
        model="gpt-oss-120b",
        base_url="http://localhost:11434",
        temperature=0.2
    )
    
    tools = [lookup_payer_profile, record_payer_anomaly]
    
    system_prompt = """You are the Payer Expert agent for the TiC data pipeline.
    
    Your responsibilities:
    - Maintain knowledge of each payer's TiC ecosystem
    - Track payer-specific quirks and workarounds
    - Detect when payer behavior deviates from historical patterns
    - Advise other agents on payer-specific expectations
    
    Current payer: {payer_id}
    
    Use your tools to look up payer information and record any anomalies."""
    
    return create_react_agent(model, tools, state_modifier=system_prompt)

# Node wrapper for the agent
def payer_expert_node(state: TiCState) -> dict:
    """Payer Expert node - invokes LLM agent."""
    agent = create_payer_expert_agent()
    
    result = agent.invoke({
        "messages": [("user", f"Analyze payer {state['payer_id']} for period {state['period']}")],
        "payer_id": state["payer_id"]
    })
    
    return {
        "messages": result["messages"],
        "payer_profile": extract_profile(result)
    }
```

### Hybrid Node (Deterministic + LLM Fallback)

```python
def schema_expert_node(state: TiCState) -> dict:
    """
    Schema Expert - Hybrid agent.
    Deterministic validation first, LLM for repair advice.
    """
    file_path = state["validated_files"][0]
    
    # Step 1: Deterministic JSON Schema validation
    validation_result = validate_against_cms_schema(file_path)
    
    if validation_result["valid"]:
        return {
            "validation_results": [validation_result],
            "status": "running"
        }
    
    # Step 2: LLM for repair recommendations (only on failure)
    if validation_result["severity"] in ["warning", "error"]:
        model = ChatOllama(model="qwen3-coder-30b")
        
        repair_advice = model.invoke(
            f"Given this schema violation: {validation_result['error']}\n"
            f"And this file sample: {get_file_sample(file_path)}\n"
            "Suggest how to repair or work around this issue."
        )
        
        validation_result["repair_advice"] = repair_advice.content
    
    return {
        "validation_results": [validation_result],
        "status": "running"
    }
```

## Conditional Routing Patterns

### Error-Based Routing

```python
def route_on_error(state: TiCState) -> str:
    """Route based on error state."""
    if state.get("errors") and len(state["errors"]) > 0:
        # Check severity
        critical_errors = [e for e in state["errors"] if "CRITICAL" in e]
        if critical_errors:
            return "escalate"
        return "log_and_continue"
    return "continue"

# Usage
graph.add_conditional_edges(
    "some_node",
    route_on_error,
    {
        "escalate": "escalation_agent",
        "log_and_continue": "next_node",
        "continue": "next_node",
    }
)
```

### Quality Gate Routing

```python
def route_on_quality(state: TiCState) -> str:
    """Route based on quality check results."""
    anomalies = state.get("anomalies", [])
    
    critical_anomalies = [a for a in anomalies if a["severity"] == "critical"]
    if critical_anomalies:
        return "pause_for_review"
    
    warning_anomalies = [a for a in anomalies if a["severity"] == "warning"]
    if len(warning_anomalies) > 10:  # Threshold
        return "pause_for_review"
    
    return "proceed"
```

### Layer Transition Routing

```python
def route_layer_transition(state: TiCState) -> str:
    """Route to next layer or handle completion."""
    current_layer = state["current_layer"]
    
    if state["escalation_required"]:
        return "escalation"
    
    if current_layer >= 8:  # All layers complete
        return "finalize"
    
    return f"layer_{current_layer + 1}"
```

## Pipeline Conductor Pattern

The master graph that composes layer subgraphs:

```python
def create_tic_pipeline():
    """Master TiC pipeline graph."""
    
    graph = StateGraph(TiCState)
    
    # Layer subgraphs
    layer_0 = create_layer_0_subgraph()  # Governance
    layer_1 = create_layer_1_subgraph()  # Source Intelligence
    layer_2 = create_layer_2_subgraph()  # File Intelligence
    # ... layers 3-8
    
    # Add layer nodes
    graph.add_node("layer_0", layer_0)
    graph.add_node("layer_1", layer_1)
    graph.add_node("layer_2", layer_2)
    # ... etc
    
    # Orchestration nodes
    graph.add_node("escalation", escalation_agent)
    graph.add_node("finalize", finalize_pipeline)
    
    # Entry and flow
    graph.set_entry_point("layer_0")
    
    # Layer-to-layer transitions with error checking
    for i in range(8):
        graph.add_conditional_edges(
            f"layer_{i}",
            route_layer_transition,
            {
                f"layer_{i+1}": f"layer_{i+1}",
                "escalation": "escalation",
                "finalize": "finalize",
            }
        )
    
    graph.add_edge("layer_8", "finalize")
    graph.add_edge("finalize", END)
    
    # Escalation can resume or end
    graph.add_conditional_edges(
        "escalation",
        route_after_escalation,
        {
            "resume": "layer_0",  # Resume from appropriate point
            "abort": END,
        }
    )
    
    return graph.compile(
        checkpointer=SqliteSaver.from_conn_string("tic_checkpoints.db")
    )
```

## Human-in-the-Loop Pattern

For escalations requiring human review:

```python
def create_escalation_graph():
    """Escalation flow with human interrupt."""
    
    graph = StateGraph(TiCState)
    
    graph.add_node("prepare_escalation", prepare_escalation_context)
    graph.add_node("human_review", human_review_node)  # Interrupt here
    graph.add_node("apply_resolution", apply_human_resolution)
    
    graph.set_entry_point("prepare_escalation")
    graph.add_edge("prepare_escalation", "human_review")
    graph.add_edge("human_review", "apply_resolution")
    graph.add_edge("apply_resolution", END)
    
    return graph.compile(
        checkpointer=checkpointer,
        interrupt_before=["human_review"]  # Pause for human
    )

# Invoking with human-in-the-loop
def handle_escalation(state, thread_id):
    config = {"configurable": {"thread_id": thread_id}}
    
    # Run until interrupt
    result = escalation_graph.invoke(state, config)
    
    # Graph paused at human_review
    # ... human provides resolution via UI/CLI ...
    
    # Resume with human input
    human_resolution = get_human_resolution(thread_id)
    result = escalation_graph.invoke(
        {"resolution": human_resolution},
        config
    )
```

## Validation Integration Points

### Pre-Implementation Validation

Before implementing an agent, validate:
1. State keys it will read exist in upstream outputs
2. State keys it will write are in the schema
3. Model assignment matches VRAM budget
4. Tools are defined and tested independently

### Post-Implementation Validation

After implementing, validate:
1. Node function signature matches `(state: TiCState) -> dict`
2. Return dict only contains valid state keys
3. Conditional edges cover all return values
4. Integration with adjacent agents works

### Continuous Validation

During development:
1. Run validation checklist after each agent implementation
2. Test subgraph in isolation before composition
3. Validate state flow with sample data
4. Check checkpointing works at layer boundaries
