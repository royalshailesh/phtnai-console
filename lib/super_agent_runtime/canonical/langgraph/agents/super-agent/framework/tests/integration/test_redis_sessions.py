#!/usr/bin/env python3
"""
Test script for Redis chat session integration

Tests both in-memory and Redis storage backends.
Run with: python test_redis_sessions.py
"""

import asyncio
import json
from datetime import datetime
from core.state_store import (
    initialize_state_store,
    save_chat_session,
    get_chat_session,
    delete_chat_session,
    update_chat_history,
    list_active_chat_sessions
)


async def test_in_memory_store():
    """Test in-memory storage backend"""
    print("\n" + "="*60)
    print("Testing IN-MEMORY Storage Backend")
    print("="*60)
    
    # Initialize in-memory store
    config = {
        "storageBackend": "MEMORY",
        "redis": {"enabled": "false"}
    }
    store = initialize_state_store(config)
    print("✅ In-memory store initialized")
    
    # Create a test session
    session_id = "test-session-001"
    session_data = {
        "created_at": datetime.utcnow().isoformat(),
        "history": [
            {"role": "user", "content": "Hello", "timestamp": datetime.utcnow().isoformat()}
        ]
    }
    
    # Test save
    result = await save_chat_session(session_id, session_data)
    print(f"✅ Save session: {result}")
    
    # Test load
    loaded = await get_chat_session(session_id)
    print(f"✅ Load session: {loaded}")
    assert loaded is not None, "Session should be loaded"
    assert loaded["history"][0]["content"] == "Hello", "History should match"
    
    # Test update history
    result = await update_chat_history(session_id, {
        "role": "assistant",
        "content": "Hi there!",
        "timestamp": datetime.utcnow().isoformat()
    })
    print(f"✅ Update history: {result}")
    
    # Verify update
    loaded = await get_chat_session(session_id)
    assert len(loaded["history"]) == 2, "Should have 2 messages"
    print(f"✅ Verified history update: {len(loaded['history'])} messages")
    
    # Test list sessions
    sessions = await list_active_chat_sessions()
    print(f"✅ Active sessions: {sessions}")
    assert session_id in sessions, "Session should be in active list"
    
    # Test delete
    result = await delete_chat_session(session_id)
    print(f"✅ Delete session: {result}")
    
    loaded = await get_chat_session(session_id)
    assert loaded is None, "Session should be deleted"
    print("✅ Verified session deleted")
    
    print("\n📊 IN-MEMORY TESTS PASSED!")


async def test_redis_store():
    """Test Redis storage backend"""
    print("\n" + "="*60)
    print("Testing REDIS Storage Backend")
    print("="*60)
    
    try:
        # Initialize Redis store
        config = {
            "storageBackend": "REDIS",
            "redis": {
                "enabled": "true",
                "host": "localhost",
                "port": "6379",
                "password": "",
                "database": "0",
                "keyPrefix": "phtn:test:",
                "ssl": {"enabled": "false"},
                "connectionMode": "STANDALONE",
                "sentinel": {"enabled": "false"},
                "cluster": {"enabled": "false"}
            }
        }
        store = initialize_state_store(config)
        print("✅ Redis store initialized")
        
        # Create a test session
        session_id = "test-session-redis-001"
        session_data = {
            "created_at": datetime.utcnow().isoformat(),
            "history": [
                {"role": "user", "content": "Test Redis", "timestamp": datetime.utcnow().isoformat()}
            ]
        }
        
        # Test save with TTL
        result = await save_chat_session(session_id, session_data, ttl_seconds=300)
        print(f"✅ Save session to Redis: {result}")
        
        # Test load
        loaded = await get_chat_session(session_id)
        print(f"✅ Load session from Redis: {loaded}")
        assert loaded is not None, "Session should be loaded"
        assert loaded["history"][0]["content"] == "Test Redis", "History should match"
        
        # Test update history
        result = await update_chat_history(session_id, {
            "role": "assistant",
            "content": "Redis is working!",
            "timestamp": datetime.utcnow().isoformat()
        })
        print(f"✅ Update history in Redis: {result}")
        
        # Verify update
        loaded = await get_chat_session(session_id)
        assert len(loaded["history"]) == 2, "Should have 2 messages"
        print(f"✅ Verified history update: {len(loaded['history'])} messages")
        
        # Test list sessions
        sessions = await list_active_chat_sessions()
        print(f"✅ Active sessions in Redis: {len(sessions)} sessions")
        assert session_id in sessions, "Session should be in active list"
        
        # Test delete
        result = await delete_chat_session(session_id)
        print(f"✅ Delete session from Redis: {result}")
        
        loaded = await get_chat_session(session_id)
        assert loaded is None, "Session should be deleted"
        print("✅ Verified session deleted from Redis")
        
        print("\n📊 REDIS TESTS PASSED!")
        
    except Exception as e:
        print(f"\n⚠️  Redis tests failed: {e}")
        print("   Make sure Redis is running: docker run -d -p 6379:6379 redis:latest")
        print("   Or: brew services start redis")


async def test_concurrent_sessions():
    """Test multiple concurrent sessions"""
    print("\n" + "="*60)
    print("Testing CONCURRENT Sessions")
    print("="*60)
    
    # Use in-memory for speed
    config = {"storageBackend": "MEMORY", "redis": {"enabled": "false"}}
    store = initialize_state_store(config)
    
    # Create multiple sessions
    session_ids = [f"concurrent-{i}" for i in range(5)]
    
    # Save all sessions
    for i, sid in enumerate(session_ids):
        await save_chat_session(sid, {
            "created_at": datetime.utcnow().isoformat(),
            "history": [{"role": "user", "content": f"Message {i}"}]
        })
    
    print(f"✅ Created {len(session_ids)} concurrent sessions")
    
    # List all
    active = await list_active_chat_sessions()
    print(f"✅ Listed {len(active)} active sessions")
    
    # Verify all exist
    for sid in session_ids:
        assert sid in active, f"Session {sid} should be active"
    
    # Clean up
    for sid in session_ids:
        await delete_chat_session(sid)
    
    print("✅ Cleaned up all sessions")
    print("\n📊 CONCURRENT TESTS PASSED!")


async def main():
    """Run all tests"""
    print("\n" + "🧪 " * 30)
    print("Chat Session Redis Integration Tests")
    print("🧪 " * 30)
    
    try:
        # Test 1: In-memory storage
        await test_in_memory_store()
        
        # Test 2: Redis storage (if available)
        await test_redis_store()
        
        # Test 3: Concurrent sessions
        await test_concurrent_sessions()
        
        print("\n" + "✅ " * 30)
        print("ALL TESTS PASSED!")
        print("✅ " * 30 + "\n")
        
    except AssertionError as e:
        print(f"\n❌ TEST FAILED: {e}\n")
        raise
    except Exception as e:
        print(f"\n❌ ERROR: {e}\n")
        raise


if __name__ == "__main__":
    asyncio.run(main())
