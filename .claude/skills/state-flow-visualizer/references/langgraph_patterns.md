# LangGraph State Patterns Reference

Common patterns for state management in LangGraph pipelines.

## State Access Patterns

### Reading State

```python
# Direct get with default
value = state.get("key_name", [])

# Via base class helper
value = self.get_state_value(state, "key_name", default=[])

# Required state validation
missing = self.validate_required_state(state, ["key1", "key2"])
if missing:
    raise ValueError(f"Missing required state: {missing}")
```

### Writing State

```python
# Return dict merges into state
async def process(self, state: TiCPipelineState) -> dict:
    # ... processing logic ...
    return {
        "extracted_rates": rates,
        "extraction_statistics": stats,
    }

# Conditional updates
updates = {}
if rates:
    updates["extracted_rates"] = rates
if errors:
    updates["escalations"] = state.get("escalations", []) + errors
return updates
```

### Accumulating Lists

```python
# WRONG - overwrites previous values
return {"rates": new_rates}

# RIGHT - accumulate from previous state
existing = state.get("rates", [])
return {"rates": existing + new_rates}
```

## Common Anti-Patterns

### Silent Empty Returns
```python
# BAD - downstream nodes won't know why data is missing
if not input_data:
    return {}

# GOOD - explicit empty with metadata
if not input_data:
    return {
        "extracted_rates": [],
        "extraction_statistics": {"skipped": True, "reason": "no input data"}
    }
```

### Assuming State Exists
```python
# BAD - KeyError if missing
rates = state["extracted_rates"]

# GOOD - defensive access
rates = state.get("extracted_rates", [])
```

### Mutating State In-Place
```python
# BAD - mutates shared state
state["rates"].append(new_rate)

# GOOD - return new values
existing = list(state.get("rates", []))
existing.append(new_rate)
return {"rates": existing}
```

## Layer Dependencies

### Typical Flow
```
Layer 0 (Governance)
    └── Sets: execution_plan
    
Layer 1 (Source Intelligence)  
    └── Reads: execution_plan
    └── Sets: downloaded_files, validated_files
    
Layer 2 (File Intelligence)
    └── Reads: validated_files
    └── Sets: mrf_structures, toc_plans
    
Layer 3 (Identity Resolution)
    └── Reads: mrf_structures
    └── Sets: golden_dictionary, organization_hierarchies
    
Layer 4 (Procedure Intelligence)
    └── Reads: mrf_structures
    └── Sets: validated_codes, modifier_interpretations
    
Layer 5 (Rate Intelligence)
    └── Reads: golden_dictionary, validated_codes, mrf_structures
    └── Sets: extracted_rates, normalized_rates
    
Layer 6 (Quality Assurance)
    └── Reads: normalized_rates
    └── Sets: quality_violations, zombie_rates, outlier_rates
    
Layer 8 (Analytics)
    └── Reads: normalized_rates, quality_violations
    └── Sets: final_rates, pipeline_metrics
```

## Debugging State Issues

### Empty State Key
1. Run: `python analyze_state_flow.py --trace KEY_NAME`
2. Check which node should write the key
3. Verify that node's layer runs before consumers
4. Check node's error handling for silent returns

### Unexpected Values
1. Add logging to writer node
2. Check for multiple writers (shadow writes)
3. Verify list accumulation vs overwrite

### State Too Large
1. Use `provider_map_paths` pattern (store on disk, reference in state)
2. Summarize large datasets before storing
3. Clear intermediate state after layer completion
