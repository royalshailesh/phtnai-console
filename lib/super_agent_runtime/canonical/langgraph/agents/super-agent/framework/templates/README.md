# System Prompt Templates

This directory contains Jinja2 templates for LLM system prompts used in the PHTN.AI framework.

## Structure

```
templates/
└── system_prompts/
    └── travel_booking_converter.j2  # Natural language to JSON-RPC converter
```

## Configuration

Templates are configured via YAML files in the `config/` directory:

- `config/prompt_templates.yaml` - Variables and examples for prompt templates

## Usage

Templates are automatically loaded at application startup:

```python
from jinja2 import Environment, FileSystemLoader
import yaml

# Load template
template_env = Environment(loader=FileSystemLoader('templates'))
template = template_env.get_template('system_prompts/travel_booking_converter.j2')

# Load configuration
with open('config/prompt_templates.yaml') as f:
    config = yaml.safe_load(f)

# Render with variables
system_prompt = template.render(**config)
```

## Benefits

### ✅ Maintainability
- Prompts separated from code
- Easy to update without code changes
- Version control friendly

### ✅ Configurability
- Variables defined in YAML
- Environment-specific configurations
- Schema-driven field validation

### ✅ Standards Compliance
- Jinja2 industry standard
- Template inheritance support
- Macro reusability

### ✅ Testing
- Easy A/B testing of prompts
- Version comparison
- Prompt optimization tracking

## Template Variables

See `config/prompt_templates.yaml` for all available variables:

- `system_name` - System identification
- `current_date` - Reference date for relative dates
- `supported_methods` - Available RPC methods
- `airport_codes` - City to IATA code mapping
- `cabin_classes` - Valid booking classes (from schema)
- `traveler_levels` - Valid user levels (from schema)
- `example_1`, `example_2` - Few-shot examples

## Adding New Templates

1. Create new `.j2` file in appropriate subdirectory
2. Add configuration in `config/prompt_templates.yaml`
3. Load and render in application code
4. Test with various inputs

## Best Practices

1. **Use comments** - Document template sections with `{# comments #}`
2. **Variable validation** - Define all variables in YAML config
3. **Schema alignment** - Sync with PHTNAI_ORCHESTRATION.json field definitions
4. **Version tracking** - Include version/date in template header
5. **Fallback handling** - Implement fallback prompts in code

## Example: Adding a New Prompt Template

```jinja2
{# New Agent System Prompt #}
{# Version: 1.0.0 #}

You are {{ agent_name }} specialized in {{ agent_role }}.

Your capabilities:
{% for capability in capabilities %}
- {{ capability }}
{% endfor %}

Output format: {{ output_format }}
```

```yaml
# In config/prompt_templates.yaml
agent_name: "Data Analysis Agent"
agent_role: "analyzing structured data"
capabilities:
  - "SQL query generation"
  - "Data visualization"
  - "Statistical analysis"
output_format: "JSON with results and metadata"
```

## Anti-Patterns to Avoid

❌ **Don't hardcode prompts in code files**
❌ **Don't duplicate configuration across templates**
❌ **Don't skip version tracking**
❌ **Don't ignore schema validation**

## Sample Prompts for Testing

### Basic Travel Booking Requests

```bash
# Simple round-trip booking
curl -X POST http://localhost:8080/prompt \
  -H "Content-Type: application/json" \
  -d '{"prompt": "Book a flight from New York to Los Angeles departing Feb 15 returning Feb 20"}'

# Business class with traveler details
curl -X POST http://localhost:8080/prompt \
  -H "Content-Type: application/json" \
  -d '{"prompt": "Book business class from JFK to LAX for John Doe (john.doe@company.com) departing Feb 15 returning Feb 20, 2026. He is a manager and needs a 4-star hotel."}'

# One-way flight
curl -X POST http://localhost:8080/prompt \
  -H "Content-Type: application/json" \
  -d '{"prompt": "One-way flight from Chicago to Miami tomorrow"}'

# Multiple passengers
curl -X POST http://localhost:8080/prompt \
  -H "Content-Type: application/json" \
  -d '{"prompt": "Book economy class from San Francisco to Boston next week for 3 passengers"}'
```

### Natural Language Date References

```bash
# Tomorrow
curl -X POST http://localhost:8080/prompt \
  -H "Content-Type: application/json" \
  -d '{"prompt": "Flight from Dallas to Seattle tomorrow"}'

# Next week
curl -X POST http://localhost:8080/prompt \
  -H "Content-Type: application/json" \
  -d '{"prompt": "Book a flight from Atlanta to Denver next week"}'

# Specific dates with month names
curl -X POST http://localhost:8080/prompt \
  -H "Content-Type: application/json" \
  -d '{"prompt": "Travel from Miami to Las Vegas on March 10 returning March 15"}'
```

### Complex Booking Scenarios

```bash
# Full details with preferences
curl -X POST http://localhost:8080/prompt \
  -H "Content-Type: application/json" \
  -d '{"prompt": "Book first class from Washington to Phoenix for Sarah Johnson (sarah.j@corp.com), executive level, departing Feb 20, returning Feb 25. She needs a 5-star hotel and luxury car rental."}'

# City names (auto-converted to airport codes)
curl -X POST http://localhost:8080/prompt \
  -H "Content-Type: application/json" \
  -d '{"prompt": "Premium economy from Los Angeles to Boston for 2 people departing next month"}'

# Minimal information
curl -X POST http://localhost:8080/prompt \
  -H "Content-Type: application/json" \
  -d '{"prompt": "Flight from LAX to JFK"}'
```

### Edge Cases & Validation Tests

```bash
# Missing return date (one-way)
curl -X POST http://localhost:8080/prompt \
  -H "Content-Type: application/json" \
  -d '{"prompt": "Book flight from Orlando to Houston departing Feb 18"}'

# Unspecified class (should be null)
curl -X POST http://localhost:8080/prompt \
  -H "Content-Type: application/json" \
  -d '{"prompt": "Flight from JFK to SFO for Alex Smith tomorrow"}'

# All optional fields present
curl -X POST http://localhost:8080/prompt \
  -H "Content-Type: application/json" \
  -d '{"prompt": "Book business class JFK to LAX for Jane Manager (jane@company.com), manager level, departing Feb 15 returning Feb 20, needs 4-star hotel"}'
```

### Expected Output Structure

All prompts should convert to this JSON-RPC format:

```json
{
  "jsonrpc": "2.0",
  "method": "agent.execute",
  "params": {
    "input": {
      "origin": "JFK",
      "destination": "LAX",
      "departure_date": "2026-02-15",
      "return_date": "2026-02-20",
      "passengers": 1,
      "traveler": {
        "name": "John Doe",
        "email": "john.doe@company.com",
        "level": "manager"
      },
      "preferences": {
        "class": "business",
        "hotel_stars": 4
      }
    }
  },
  "id": 1,
  "_metadata": {
    "original_prompt": "...",
    "converted_to": {...},
    "tokens_used": 245,
    "model": "gpt-4o"
  }
}
```

### Testing Anti-Hallucination

These prompts test if the system correctly uses `null` for missing information:

```bash
# Should NOT invent email
curl -X POST http://localhost:8080/prompt \
  -H "Content-Type: application/json" \
  -d '{"prompt": "Book flight for John Doe from NYC to LA Feb 15"}'

# Expected: "email": null (NOT hallucinated)

# Should NOT guess traveler level
curl -X POST http://localhost:8080/prompt \
  -H "Content-Type: application/json" \
  -d '{"prompt": "Flight from Boston to Miami for Sarah"}'

# Expected: "level": null (NOT assumed)

# Should NOT invent hotel preference
curl -X POST http://localhost:8080/prompt \
  -H "Content-Type: application/json" \
  -d '{"prompt": "Business class JFK to SFO tomorrow"}'

# Expected: "hotel_stars": null (NOT guessed)
```

### Python Testing Script

```python
import requests
import json

BASE_URL = "http://localhost:8080"

test_cases = [
    {
        "name": "Simple booking",
        "prompt": "Flight from New York to Los Angeles Feb 15",
        "expected_fields": ["origin", "destination", "departure_date"]
    },
    {
        "name": "Full details",
        "prompt": "Book business class JFK to LAX for John Doe (john@company.com), manager, Feb 15-20, 4-star hotel",
        "expected_fields": ["origin", "destination", "departure_date", "return_date", "traveler", "preferences"]
    },
    {
        "name": "Minimal info",
        "prompt": "Flight tomorrow LAX to JFK",
        "expected_fields": ["origin", "destination", "departure_date"]
    }
]

for test in test_cases:
    print(f"\n🧪 Testing: {test['name']}")
    print(f"📝 Prompt: {test['prompt']}")
    
    response = requests.post(
        f"{BASE_URL}/prompt",
        json={"prompt": test["prompt"]},
        headers={"Content-Type": "application/json"}
    )
    
    result = response.json()
    
    if response.status_code == 200:
        print("✅ Success")
        input_data = result.get("result", {}).get("input", {})
        
        # Verify expected fields
        for field in test["expected_fields"]:
            if field in input_data:
                print(f"  ✓ {field}: {input_data[field]}")
            else:
                print(f"  ✗ Missing: {field}")
    else:
        print(f"❌ Failed: {result.get('error', 'Unknown error')}")
```

## Performance Benchmarks

Expected response times (with OpenAI GPT-4o):
- Simple prompt: ~1-2 seconds
- Complex prompt: ~2-3 seconds
- Token usage: 150-300 tokens average

## References

- [Jinja2 Documentation](https://jinja.palletsprojects.com/)
- [PHTNAI_ORCHESTRATION.json](../.phtnai/PHTNAI_ORCHESTRATION.json)
- [Prompt Engineering Best Practices](../docs/PROMPT_ENGINEERING.md)
