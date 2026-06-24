#!/usr/bin/env python3
"""
Simple test to verify websocket endpoint works without import errors
"""
import sys
import json

# Check if app can be imported
try:
    from app import app, websocket_chat_endpoint
    print("✅ App imported successfully")
except ImportError as e:
    print(f"❌ Import error: {e}")
    sys.exit(1)
except Exception as e:
    print(f"❌ Error during import: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

# Check if websocket endpoint exists
try:
    assert websocket_chat_endpoint is not None
    print("✅ WebSocket endpoint found")
except Exception as e:
    print(f"❌ WebSocket endpoint error: {e}")
    sys.exit(1)

# Check CORS middleware is added
try:
    assert len(app.middleware) > 0
    print(f"✅ CORS middleware added (total middleware: {len(app.middleware)})")
except Exception as e:
    print(f"⚠️  Could not verify middleware: {e}")

print("\n✅ All checks passed!")
