# Common LangGraph Mistakes and Fixes

This reference documents the most common implementation errors in LangGraph nodes and how to fix them.

## State Key Errors

### Typo in State Key (Silent Failure)

**Problem:**
```python
# Node A writes
return {"extracted_rates": rates}

# Node B reads - TYPO!
rates = state.get("extracted_rate", [])  # Returns [] silently
```

**Why it's bad:** No error raised. Node B silently gets empty list. Debugging nightmare.

**Fix:**
1. Use the `lint_node.py` script to catch typos against TypedDict
2. Always copy-paste key names from state.py
3. Run `trace_flow.py --trace extracted_rates` to verify the chain

---

### Missing Default Value

**Problem:**
```python
rates = state.get("extracted_rates")  # Returns None if not set
for rate in rates:  # TypeError: 'NoneType' is not iterable
    ...
```

**Fix:**
```python
rates = state.get("extracted_rates", [])  # Always returns list
```

---

### Reading from Wrong Layer

**Problem:**
```python
# Layer 3 node tries to read layer 4 output
class NPIExpert(BaseLLMNode):
    layer_id = 3
    
    async def process(self, state):
        # extracted_rates is written by stream_surgeon in layer 4!
        rates = state.get("extracted_rates", [])
```

**Why it's bad:** At layer 3, `extracted_rates` hasn't been written yet.

**Fix:**
1. Run `trace_flow.py --validate-node npi_expert` before implementing
2. Check the layer order in AGENTS.md or graph.py

---

## Error Handling Errors

### Silent Empty Return

**Problem:**
```python
async def process(self, state):
    try:
        ...
    except Exception:
        return {}  # Downstream nodes don't know this failed!
```

**Fix:**
```python
async def process(self, state):
    try:
        ...
    except Exception as e:
        self.logger.error(f"Processing failed: {e}")
        return {
            "extracted_rates": [],  # Explicit empty
            "extraction_statistics": {"error": str(e), "count": 0},
            "escalations": state.get("escalations", []) + [{
                "type": "node_error",
                "node": self.node_name,
                "error": str(e),
                "severity": "critical"
            }]
        }
```

---

### Bare Except

**Problem:**
```python
try:
    ...
except:  # Catches EVERYTHING including KeyboardInterrupt, SystemExit
    pass
```

**Fix:**
```python
try:
    ...
except Exception as e:  # Only catches normal exceptions
    self.logger.error(f"Error: {e}")
```

---

### No Error Recovery in Loops

**Problem:**
```python
for file in files:
    result = process_file(file)  # If one fails, whole batch fails
    results.append(result)
```

**Fix:**
```python
for file in files:
    try:
        result = process_file(file)
        results.append(result)
    except Exception as e:
        self.logger.warning(f"Skipping {file}: {e}")
        errors.append({"file": file, "error": str(e)})
```

---

## List Accumulation Errors

### Overwriting Instead of Accumulating

**Problem:**
```python
# Node A in layer 4
return {"rates": new_rates}

# Node B also in layer 4 - OVERWRITES Node A's work!
return {"rates": other_rates}
```

**Fix:**
```python
# Node B should accumulate
existing = state.get("rates", [])
return {"rates": existing + other_rates}
```

---

### Mutating State In-Place

**Problem:**
```python
rates = state.get("rates", [])
rates.append(new_rate)  # Mutates shared state!
return {}  # Doesn't return the change
```

**Fix:**
```python
rates = list(state.get("rates", []))  # Make a copy
rates.append(new_rate)
return {"rates": rates}  # Return the new value
```

---

## Async/Await Errors

### Missing Await

**Problem:**
```python
async def process(self, state):
    result = self.invoke_llm(messages)  # Missing await!
    # result is a coroutine object, not the response
```

**Fix:**
```python
result = await self.invoke_llm(messages)
```

---

### Blocking Call in Async Context

**Problem:**
```python
async def process(self, state):
    with open(file_path, 'rb') as f:  # Blocks the event loop!
        data = f.read()
```

**Fix:**
```python
import aiofiles

async def process(self, state):
    async with aiofiles.open(file_path, 'rb') as f:
        data = await f.read()
```

---

## Naming Inconsistencies

### Singular vs Plural

**Problem:**
```python
# Node A writes singular
return {"provider_map": data}

# Node B reads plural
maps = state.get("provider_maps", {})  # Different key!
```

**Convention:** Use plural for collections:
- `extracted_rates` (list of rates)
- `mrf_structures` (list of structures)
- `golden_dictionary` (exception - it's a single dict)

---

### Underscore Variations

**Problem:**
```python
# Some nodes use
state.get("provider_reference_map")

# Others use
state.get("provider_reference_maps")

# Others use
state.get("providerReferenceMap")  # camelCase doesn't match!
```

**Convention:** Always use `snake_case` with consistent pluralization.

---

## Copy-Paste Drift

### Outdated Node Template

**Problem:** New node copied from old node still has:
- Old node_name
- Old layer_id
- Old state keys
- Old docstrings

**Fix Checklist:**
- [ ] Update `node_name` to match filename
- [ ] Update `layer_id` to match directory
- [ ] Update `description`
- [ ] Update all state.get() keys
- [ ] Update all return keys
- [ ] Update docstrings
- [ ] Run `lint_node.py` to verify

---

## Memory/Performance Errors

### Loading Large File into Memory

**Problem:**
```python
with open("10gb_file.json") as f:
    data = json.load(f)  # OOM!
```

**Fix:**
```python
import ijson

with open("10gb_file.json", "rb") as f:
    for item in ijson.items(f, "in_network.item"):
        process(item)
```

---

### Not Checkpointing Long Operations

**Problem:**
```python
for i, item in enumerate(million_items):
    results.append(process(item))
# If it fails at 999,999, lose all progress
```

**Fix:**
```python
BATCH_SIZE = 10000
for i, item in enumerate(million_items):
    results.append(process(item))
    if i % BATCH_SIZE == 0:
        save_checkpoint(results)
        self.logger.info(f"Progress: {i}/{len(million_items)}")
```

---

## Debugging Tips

### Finding Where a Key Goes Empty

```bash
# 1. Trace the key through all layers
python trace_flow.py nodes/ --trace extracted_rates

# 2. Check if writer node is in flow
python trace_flow.py nodes/ --validate-node stream_surgeon

# 3. Lint the writer node
python lint_node.py nodes/layer4/stream_surgeon.py --state-file state.py
```

### Finding Typos

```bash
# Compare your node against state.py keys
python lint_node.py nodes/layer4/rate_extractor.py --state-file state.py

# Look for "Unknown state key" errors with suggestions
```

### Verifying Layer Order

```bash
# See what keys are available at each layer
python trace_flow.py nodes/ --flow "layer0,layer1,layer2,layer3,layer4" --verbose
```
