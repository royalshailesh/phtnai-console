# Dashboard Error Fix

## Issue
The dashboard was showing an error:
```
Failed to load orchestration config: TypeError: Cannot read properties of undefined (reading 'replace')
```

## Root Cause
The `formatAgentName()` function was receiving `undefined` or `null` values when trying to format agent names from the orchestration config.

## Fixes Applied

### 1. Added Null Check to `formatAgentName()` Function
**File**: `dashboard/build/index.html` (line ~1987)

**Before**:
```javascript
function formatAgentName(name) {
    return name
        .replace(/_/g, ' ')
        .replace(/\b\w/g, c => c.toUpperCase())
        .replace(/ Agent$/, ' Agent');
}
```

**After**:
```javascript
function formatAgentName(name) {
    if (!name) return 'Unknown Agent';
    return name
        .replace(/_/g, ' ')
        .replace(/\b\w/g, c => c.toUpperCase())
        .replace(/ Agent$/, ' Agent');
}
```

### 2. Added Debug Logging
**File**: `dashboard/build/index.html` (line ~1690)

Added console logging to help debug the issue:
```javascript
console.log('📋 Orchestration config response:', data);
console.log('📋 Config object:', config);
console.log('📋 Super agent:', config.super_agent);
console.log('📋 Super agent details:', { superAgentId, superAgentName, superPort });
```

### 3. Improved Error Handling
**File**: `dashboard/build/index.html` (line ~1887)

Added user-friendly error alert:
```javascript
} catch (error) {
    console.error('❌ Failed to load orchestration config:', error);
    console.error('❌ Error stack:', error.stack);
    alert(`Failed to load orchestration config: ${error.message}\n\nCheck browser console for details.`);
}
```

## How to Test

1. **Restart the super-agent framework**:
   ```bash
   # Stop the service
   pkill -f "uvicorn.*app:app"
   
   # Start the service
   cd framework
   python app.py
   ```

2. **Open the dashboard**:
   ```
   http://localhost:5001/dashboard
   ```

3. **Check browser console**:
   - Open Developer Tools (F12)
   - Go to Console tab
   - Look for the debug logs starting with 📋
   - This will show what data the API is returning

4. **Expected behavior**:
   - If the API returns proper data, you should see agent names displayed correctly
   - If there's still an issue, the console logs will show exactly what's missing

## Troubleshooting

### If you still see the error:

1. **Check the API endpoint**:
   ```bash
   curl http://localhost:5001/api/orchestration/config
   ```
   
   Expected response structure:
   ```json
   {
     "status": "success",
     "config": {
       "super_agent": {
         "name": "super_agent_framework_parallel_sequential_orchestrator",
         "phtn_agent_id": "photon_group|phtnai|...",
         "type": "ORCHESTRATOR"
       },
       "sub_agents": [...]
     }
   }
   ```

2. **Verify PHTN-SCHEMA.json**:
   - Check that `.phtnai/PHTN-SCHEMA.json` exists
   - Verify it has the `superAgent` section with a `name` field

3. **Check Python logs**:
   - Look for any errors when loading the schema
   - Verify the config loader is working correctly

## Next Steps

If the issue persists after these fixes:
1. Share the output from the browser console (the 📋 logs)
2. Share the response from `/api/orchestration/config`
3. We can add more targeted fixes based on the actual data structure
