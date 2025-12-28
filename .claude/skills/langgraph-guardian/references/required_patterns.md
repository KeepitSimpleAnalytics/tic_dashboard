# Required Patterns for LangGraph Nodes

Every node in the TiC pipeline must follow these patterns for reliability and debuggability.

## Node Class Structure

```python
from src.langgraph.nodes.base import BaseLLMNode, register_node
from src.langgraph.state import TiCPipelineState


@register_node
class MyExpertNode(BaseLLMNode):  # or BaseDeterministicNode
    """
    Brief description of what this node does.
    
    Inputs:
        - input_key_1: Description
        - input_key_2: Description
    
    Outputs:
        - output_key_1: Description
        - output_key_2: Description
    """
    
    # Required metadata
    node_name = "my_expert"  # Must match filename
    layer_id = 4             # Must match directory
    description = "Brief description for logging"
    
    async def process(self, state: TiCPipelineState) -> dict:
        """Main processing logic."""
        # Implementation here
        pass
```

---

## Required: Input Validation

Always validate that required inputs exist before processing.

```python
async def process(self, state: TiCPipelineState) -> dict:
    # Option 1: Use base class helper
    missing = self.validate_required_state(state, [
        "extracted_rates",
        "golden_dictionary"
    ])
    if missing:
        self.logger.error(f"Missing required state: {missing}")
        return self._error_return(f"Missing: {missing}")
    
    # Option 2: Manual with defaults
    rates = state.get("extracted_rates", [])
    if not rates:
        self.logger.warning("No extracted_rates to process")
        return {"normalized_rates": [], "normalization_stats": {"skipped": True}}
```

---

## Required: Error Handling

Every process() method must have try/except with proper error handling.

```python
async def process(self, state: TiCPipelineState) -> dict:
    try:
        # Main processing logic
        result = await self._do_processing(state)
        return result
        
    except Exception as e:
        self.logger.exception(f"Error in {self.node_name}: {e}")
        
        # Create escalation
        escalations = list(state.get("escalations", []))
        escalations.append({
            "type": "node_error",
            "node": self.node_name,
            "layer": self.layer_id,
            "error": str(e),
            "timestamp": datetime.utcnow().isoformat(),
            "severity": "critical"
        })
        
        # Return explicit empty + error info
        return {
            "my_output": [],  # Explicit empty for main output
            "my_stats": {"error": str(e), "count": 0},
            "escalations": escalations
        }
```

---

## Required: Logging

Log at key points for observability.

```python
async def process(self, state: TiCPipelineState) -> dict:
    # Log start with context
    self.logger.info(
        f"Starting {self.node_name} with "
        f"{len(state.get('input_key', []))} items"
    )
    
    # Log progress for long operations
    for i, item in enumerate(items):
        if i % 1000 == 0:
            self.logger.info(f"Progress: {i}/{len(items)}")
        process(item)
    
    # Log completion with stats
    self.logger.info(
        f"Completed {self.node_name}: "
        f"processed={len(results)}, errors={error_count}"
    )
```

---

## Required: Return Structure

Always return a dict with explicit keys, never empty `{}`.

```python
# ❌ BAD - downstream nodes won't know what happened
return {}

# ✅ GOOD - explicit output
return {
    "normalized_rates": normalized,
    "normalization_stats": {
        "input_count": len(rates),
        "output_count": len(normalized),
        "filtered_count": filtered,
        "error_count": errors
    }
}

# ✅ GOOD - empty case is explicit
return {
    "normalized_rates": [],
    "normalization_stats": {
        "skipped": True,
        "reason": "no input rates"
    }
}
```

---

## Required: List Accumulation (When Applicable)

If multiple nodes write to the same key, accumulate don't overwrite.

```python
# ✅ GOOD - accumulate
existing = state.get("escalations", [])
new_escalations = [...create new ones...]
return {"escalations": existing + new_escalations}

# ❌ BAD - overwrites previous escalations
return {"escalations": new_escalations}
```

---

## Required: State Key Consistency

State keys must match TypedDict exactly.

```python
# In state.py:
class TiCPipelineState(TypedDict):
    extracted_rates: list[dict]
    provider_reference_maps: dict  # Note: plural with 's'

# In node:
# ✅ GOOD - matches exactly
rates = state.get("extracted_rates", [])
maps = state.get("provider_reference_maps", {})

# ❌ BAD - typo/wrong case
rates = state.get("extractedRates", [])  # camelCase
maps = state.get("provider_reference_map", {})  # missing 's'
```

---

## Pattern: LLM Node with Structured Output

For nodes that use LLM with Pydantic models:

```python
class MyAnalysis(BaseModel):
    """Structured output from LLM."""
    items: list[str]
    confidence: float
    notes: str


@register_node
class MyAnalystNode(BaseLLMNode):
    node_name = "my_analyst"
    layer_id = 5
    
    SYSTEM_PROMPT = """You are an expert analyst..."""
    
    async def process(self, state: TiCPipelineState) -> dict:
        input_data = state.get("input_key", [])
        if not input_data:
            return {"analysis": [], "analysis_stats": {"skipped": True}}
        
        try:
            result = await self.invoke_llm_structured(
                messages=[{
                    "role": "user",
                    "content": f"Analyze this data: {json.dumps(input_data)}"
                }],
                output_model=MyAnalysis,
                system_prompt=self.SYSTEM_PROMPT
            )
            
            return {
                "analysis": result.model_dump(),
                "analysis_stats": {
                    "confidence": result.confidence,
                    "item_count": len(result.items)
                }
            }
            
        except Exception as e:
            return self._handle_error(state, e)
```

---

## Pattern: Deterministic Node with Batch Processing

For nodes that process large datasets:

```python
@register_node
class BatchProcessorNode(BaseDeterministicNode):
    node_name = "batch_processor"
    layer_id = 4
    
    BATCH_SIZE = 10000
    
    async def process(self, state: TiCPipelineState) -> dict:
        items = state.get("input_items", [])
        total = len(items)
        
        if not items:
            return {"output_items": [], "stats": {"skipped": True}}
        
        results = []
        errors = []
        
        for i, item in enumerate(items):
            try:
                result = self._process_item(item)
                results.append(result)
            except Exception as e:
                errors.append({"item_id": i, "error": str(e)})
            
            # Progress logging
            if (i + 1) % self.BATCH_SIZE == 0:
                self.logger.info(f"Progress: {i+1}/{total}")
        
        return {
            "output_items": results,
            "processing_errors": errors,
            "stats": {
                "total": total,
                "success": len(results),
                "errors": len(errors)
            }
        }
```

---

## Pre-Implementation Checklist

Before writing a new node:

- [ ] Verify input keys exist in TiCPipelineState
- [ ] Verify output keys exist in TiCPipelineState  
- [ ] Confirm input keys are written by earlier layers
- [ ] Confirm layer_id matches target directory
- [ ] Choose base class (BaseLLMNode vs BaseDeterministicNode)

After writing:

- [ ] Run `lint_node.py` on the file
- [ ] Run `trace_flow.py --validate-node NODE_NAME`
- [ ] Run `preflight.py` before commit

---

## Template: New Node

Copy this template when creating a new node:

```python
"""
{Node Name} Node

Layer {N} - {Layer Purpose}

{Detailed description of what this node does and why.}

Model: {ModelName if LLM node}
"""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from src.langgraph.nodes.base import BaseLLMNode, register_node
from src.langgraph.state import TiCPipelineState


# Pydantic models for structured output (if LLM node)
class {NodeName}Result(BaseModel):
    """Result of {node_name} processing."""
    items: list[dict] = Field(default_factory=list)
    stats: dict = Field(default_factory=dict)


@register_node
class {NodeName}Node(BaseLLMNode):  # or BaseDeterministicNode
    """
    {Brief description}.
    
    Inputs:
        - {input_key}: {description}
    
    Outputs:
        - {output_key}: {description}
    """
    
    node_name = "{node_name}"
    layer_id = {N}
    description = "{Brief description}"
    
    # For LLM nodes
    SYSTEM_PROMPT = """{System prompt if LLM node}"""
    
    async def process(self, state: TiCPipelineState) -> dict[str, Any]:
        """Main processing logic."""
        self.logger.info(f"Starting {self.node_name}")
        
        # Get inputs with validation
        input_data = state.get("{input_key}", [])
        if not input_data:
            self.logger.warning("No input data")
            return {
                "{output_key}": [],
                "{output_key}_stats": {"skipped": True, "reason": "no input"}
            }
        
        try:
            # Main processing
            results = await self._process(input_data)
            
            self.logger.info(
                f"Completed {self.node_name}: {len(results)} results"
            )
            
            return {
                "{output_key}": results,
                "{output_key}_stats": {
                    "input_count": len(input_data),
                    "output_count": len(results)
                }
            }
            
        except Exception as e:
            self.logger.exception(f"Error in {self.node_name}: {e}")
            
            escalations = list(state.get("escalations", []))
            escalations.append({
                "type": "node_error",
                "node": self.node_name,
                "error": str(e),
                "timestamp": datetime.utcnow().isoformat(),
                "severity": "critical"
            })
            
            return {
                "{output_key}": [],
                "{output_key}_stats": {"error": str(e)},
                "escalations": escalations
            }
    
    async def _process(self, input_data: list) -> list:
        """Internal processing implementation."""
        # TODO: Implement
        pass
```
