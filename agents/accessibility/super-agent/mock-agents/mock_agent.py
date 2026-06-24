#!/usr/bin/env python3
"""
Mock Sub-Agent Server
Simulates sub-agent behavior for testing the Super Agent Framework
"""
import sys
import json
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
import uvicorn

# Get port from command line argument
if len(sys.argv) < 3:
    print("Usage: python mock_agent.py <port> <agent_name>")
    sys.exit(1)

PORT = int(sys.argv[1])
AGENT_NAME = sys.argv[2]

app = FastAPI(title=f"Mock {AGENT_NAME}")

@app.get("/health")
async def health():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "agent": AGENT_NAME,
        "port": PORT
    }

@app.post("/rpc")
async def rpc(request: Request):
    """JSON-RPC endpoint that simulates agent processing"""
    try:
        body = await request.json()
        
        # Extract method and params
        method = body.get("method", "process")
        params = body.get("params", {})
        request_id = body.get("id", 1)
        
        # Simulate processing based on agent type
        if "fetcher" in AGENT_NAME.lower():
            result = {
                "data": params.get("query", "sample_data"),
                "source": "fetched_data",
                "status": "success",
                "agent": AGENT_NAME
            }
        elif "validator" in AGENT_NAME.lower():
            result = {
                "validation": "passed",
                "data": params.get("data", {}),
                "status": "success",
                "agent": AGENT_NAME
            }
        elif "processor" in AGENT_NAME.lower():
            result = {
                "processed_data": params.get("data", {}),
                "status": "completed",
                "agent": AGENT_NAME
            }
        else:
            result = {
                "status": "success",
                "agent": AGENT_NAME,
                "data": params
            }
        
        return JSONResponse({
            "jsonrpc": "2.0",
            "result": result,
            "id": request_id
        })
    except Exception as e:
        return JSONResponse({
            "jsonrpc": "2.0",
            "error": {
                "code": -32603,
                "message": str(e)
            },
            "id": body.get("id", None)
        }, status_code=500)

if __name__ == "__main__":
    print(f"🚀 Starting Mock {AGENT_NAME} on port {PORT}")
    uvicorn.run(app, host="0.0.0.0", port=PORT, log_level="warning")
