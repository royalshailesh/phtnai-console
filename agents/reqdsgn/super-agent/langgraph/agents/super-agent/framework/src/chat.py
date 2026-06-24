"""
Chat module for WebSocket-based conversational AI with Redis session persistence.

┌─────────────────────────────────────────────────────────────────────────────┐
│                    SYSTEM ARCHITECTURE & DATA FLOW                          │
└─────────────────────────────────────────────────────────────────────────────┘

## 1. HIGH-LEVEL WORKFLOW

    Client (Browser)
        │
        ├─── WebSocket Connection ──────────────────────────────────┐
        │                                                             │
        └──── JSON Message ─────────────────────────────────────────┤
              {"message": "Book a flight"}                           │
                      │                                              │
                      ▼                                              │
            ┌──────────────────────┐                                │
            │ WebSocket Handler    │◄───────────────────────────────┘
            │ (_message_loop)      │
            └──────────────────────┘
                      │
        ┌─────────────┼─────────────┐
        │             │             │
        ▼             ▼             ▼
    Parse      Session       Orchestrate
    Message    Management    with LLM
        │             │             │
        │             ▼             │
        │    ┌──────────────────┐   │
        │    │  Redis Session   │   │
        │    │  Store History   │   │
        │    └──────────────────┘   │
        │                           │
        └───────────────┬───────────┘
                        │
                        ▼
            ┌──────────────────────┐
            │ LLM Orchestration    │ ◄──── Template-Driven
            │ (GPT-4O, JSON mode)  │      (conversational_
            └──────────────────────┘       orchestration.j2)
                        │
            ┌───────────┴────────────┐
            │                        │
            ▼                        ▼
        Continue            Ready to Execute
        Conversation        RPC Call
            │                        │
            │                        ▼
            │              ┌──────────────────────┐
            │              │ RPC Execution        │
            │              │ (agent.execute)      │
            │              │ Backend Processing   │
            │              └──────────────────────┘
            │                        │
            │                        ▼
            │              Format RPC Result
            │              with LLM
            │                        │
            └────────────┬───────────┘
                         │
                         ▼
            ┌──────────────────────────┐
            │ Send Response to Client  │
            │ (WebSocket JSON message) │
            └──────────────────────────┘
                         │
                         ▼
                    ┌─────────┐
                    │ Display │
                    │ on UI   │
                    └─────────┘

## 2. MODULE COMPONENTS & PATTERNS

    ┌─────────────────────────────────────────────────────────────┐
    │ DESIGN PATTERNS USED                                        │
    ├─────────────────────────────────────────────────────────────┤
    │ Pattern              │ Implementation                        │
    ├─────────────────────────────────────────────────────────────┤
    │ Repository           │ Session (Redis) operations           │
    ├─────────────────────────────────────────────────────────────┤
    │ Facade               │ LLM orchestration (render+call+parse) │
    ├─────────────────────────────────────────────────────────────┤
    │ Builder              │ Response construction & fluent API    │
    ├─────────────────────────────────────────────────────────────┤
    │ Strategy             │ Error handling by type                │
    ├─────────────────────────────────────────────────────────────┤
    │ Chain of Responsibility  │ Message processing pipeline       │
    ├─────────────────────────────────────────────────────────────┤
    │ Command              │ RPC request encapsulation            │
    ├─────────────────────────────────────────────────────────────┤
    │ Coordinator          │ WebSocket lifecycle management       │
    └─────────────────────────────────────────────────────────────┘

## 3. MESSAGE FLOW IN DETAIL

    ┌──────────────────────────────────────────────────────────────────┐
    │ SINGLE MESSAGE PROCESSING CYCLE (One User Turn)                  │
    └──────────────────────────────────────────────────────────────────┘

    Input: WebSocket JSON → {"message": "Book NYC to LAX"}

    ┌─────────────────────────────────────────────────────────────┐
    │ STEP 1: RECEIVE & PARSE                                     │
    ├─────────────────────────────────────────────────────────────┤
    │ • WebSocket receives text frame                             │
    │ • parse_message() extracts "message" field                  │
    │ • Validates non-empty string                                │
    │ • Returns (message_text, success_flag)                      │
    └─────────────────────────────────────────────────────────────┘
                            ▼
    ┌─────────────────────────────────────────────────────────────┐
    │ STEP 2: SESSION PERSISTENCE                                 │
    ├─────────────────────────────────────────────────────────────┤
    │ • add_user_message() saves to Redis with timestamp          │
    │ • Message format:                                           │
    │   {                                                         │
    │     "role": "user",                                         │
    │     "content": "Book NYC to LAX",                           │
    │     "timestamp": "2026-03-02T10:30:45.123Z"                │
    │   }                                                         │
    │ • Retrieved session with full history                       │
    │ • History used for context in LLM calls                     │
    └─────────────────────────────────────────────────────────────┘
                            ▼
    ┌─────────────────────────────────────────────────────────────┐
    │ STEP 3: LLM ORCHESTRATION                                   │
    ├─────────────────────────────────────────────────────────────┤
    │ Flow: Template → Render → LLM Call → Parse Response        │
    │                                                             │
    │ Pseudo-code:                                                │
    │   prompt = render_orchestration_prompt(history)            │
    │   response = call_llm(prompt)  # GPT-4O JSON mode          │
    │   proceed = response.get("proceed", False)                 │
    │   message = response.get("message")                        │
    │   input_data = response.get("input") if proceed else None  │
    │                                                             │
    │ Output Structure:                                           │
    │   {                                                         │
    │     "message": "Where would you like to depart from?",     │
    │     "proceed": false,                                      │
    │     "input": null                                          │
    │   }                                                         │
    │   OR (when ready)                                           │
    │   {                                                         │
    │     "message": "Booking your flight...",                   │
    │     "proceed": true,                                       │
    │     "input": {                                             │
    │       "origin": "NYC",                                     │
    │       "destination": "LAX",                                │
    │       "date": "2026-03-15"                                 │
    │     }                                                       │
    │   }                                                         │
    └─────────────────────────────────────────────────────────────┘
                            ▼
                    ┌───────┴────────┐
                    │                │
            proceed=False      proceed=True
                    │                │
                    ▼                ▼
    ┌──────────────────────┐  ┌──────────────────────┐
    │ CONTINUE COLLECTING  │  │ STEP 4: RPC EXECUTE  │
    ├──────────────────────┤  ├──────────────────────┤
    │ • Send message to    │  │ • Build RPC request  │
    │   client             │  │ • Call backend       │
    │ • Save to history    │  │ • Get orchestration  │
    │ • Loop & wait next   │  │   result             │
    │   user message       │  └──────────────────────┘
    └──────────────────────┘           ▼
                                ┌──────────────────────┐
                                │ STEP 5: FORMAT       │
                                │ RESPONSE             │
                                ├──────────────────────┤
                                │ • Use template again │
                                │ • Call LLM to format │
                                │ • Natural language   │
                                │   result             │
                                └──────────────────────┘
                                        ▼
                            ┌──────────────────────┐
                            │ STEP 6: SEND FINAL   │
                            │ RESPONSE             │
                            ├──────────────────────┤
                            │ • Send to WebSocket  │
                            │ • Set final=True     │
                            │ • Close conversation │
                            │ • Break message loop │
                            └──────────────────────┘
                                        ▼
                                Output to Client:
                                {
                                  "type": "message",
                                  "role": "assistant",
                                  "message": "Flight booked!",
                                  "final": true
                                }

## 4. SESSION LIFECYCLE

    ┌─────────────────────────────────────────────────────────────┐
    │ FULL SESSION LIFECYCLE (From Connection to Cleanup)         │
    └─────────────────────────────────────────────────────────────┘

    PHASE 1: Connection Setup (websocket_chat_handler)
    ─────────────────────────────────
    1. await websocket.accept()
       └─ Establishes TCP connection, sends HTTP 101 Upgrade
    
    2. send_welcome_message()
       └─ Sends: {"type":"message", "role":"assistant", 
                   "message":"Welcome...", "session_id":"abc123"}
    
    3. initialize_session()
       └─ Redis: SET session_abc123 {created_at, history: []}

    PHASE 2: Message Loop (_message_loop)
    ──────────────────────────
    [Repeats for each user message]
    
    1. receive_text() → blocks until client sends JSON
    2. parse_message() → validates JSON structure
    3. process_user_message() → orchestration pipeline
       a. add_user_message() → append to Redis history
       b. process_orchestration() → LLM decision point
       c. If proceed: execute_rpc() + format_rpc_result()
    4. send_message() → response to WebSocket
    5. add_assistant_message() → Redis history update
    6. Check if done? → break loop if orchestration_complete

    PHASE 3: Cleanup (finally block)
    ────────────────────────────────
    1. duration = calculate session length
    2. cleanup_session() → DEL session_abc123 from Redis
    3. websocket.close() → Close TCP connection

    ┌──────────────────────────────────────────────────────┐
    │ Redis Structure Throughout Lifecycle                 │
    ├──────────────────────────────────────────────────────┤
    │ Key: session_abc123                                  │
    │ Value (JSON):                                        │
    │ {                                                    │
    │   "created_at": "2026-03-02T10:25:00Z",             │
    │   "history": [                                       │
    │     {                                                │
    │       "role": "assistant",                           │
    │       "content": "Welcome...",                       │
    │       "timestamp": "2026-03-02T10:25:01Z"           │
    │     },                                               │
    │     {                                                │
    │       "role": "user",                                │
    │       "content": "Book NYC to LAX",                 │
    │       "timestamp": "2026-03-02T10:25:10Z"           │
    │     },                                               │
    │     {                                                │
    │       "role": "assistant",                           │
    │       "content": "When would you like to travel?",  │
    │       "timestamp": "2026-03-02T10:25:11Z"           │
    │     }                                                │
    │   ]                                                  │
    │ }                                                    │
    └──────────────────────────────────────────────────────┘

## 5. ERROR HANDLING FLOW

    ┌─────────────────────────────────────────────────────────────┐
    │ ERROR ROUTING & RECOVERY STRATEGY                           │
    └─────────────────────────────────────────────────────────────┘

    Exception Occurs
           │
           ▼
    ┌─────────────────────────────────────────────────┐
    │ Which Layer?                                    │
    ├─────────────────────────────────────────────────┤
    │ 1. JSON Parsing          → JSONDecodeError      │
    │ 2. WebSocket Disconnect  → WebSocketDisconnect  │
    │ 3. Business Logic        → General Exception    │
    └─────────────────────────────────────────────────┘
           │
           └───┬──────────────┬──────────────┐
               │              │              │
               ▼              ▼              ▼
         JSON ERROR    DISCONNECT      OTHER ERROR
               │              │              │
               │              │              │
        1.Log: WARNING  1.Log: INFO    1.Log: ERROR
        2.Send Error    2.No response  2.Send Error
           Message      (client gone)     Message
               │              │              │
               └──────┬───────┴──────┬──────┘
                      │
                      ▼
            Continue Message Loop
            (Unless disconnect/fatal)

## 6. TEMPLATE-DRIVEN ORCHESTRATION

    ┌─────────────────────────────────────────────────────────────┐
    │ Single Source of Truth: conversational_orchestration.j2    │
    └─────────────────────────────────────────────────────────────┘

    Template contains:
    • System context for the AI
    • Required fields to collect (origin, destination, date, etc)
    • Decision logic (when to proceed, what to ask next)
    • Airport mapping and validation rules
    • Response formatting instructions

    Flow:
    raw_history ──┐
                  ├─► render_orchestration_prompt() ──► prompt_text
    template────┘

    prompt_text ──┐
                  ├─► call_llm() ──► JSON response
    openai_client┘

    response ──► process_orchestration() ──► (message, proceed, input)

## 7. RPC ORCHESTRATION FLOW

    Backend Service Call Sequence:
    
    Collected Data:
    {
      "origin": "NYC",
      "destination": "LAX",
      "date": "2026-03-15",
      "passengers": 1
    }
           │
           ▼
    execute_rpc()
           │
           ├─► Build RPCRequest
           │   {
           │     "jsonrpc": "2.0",
           │     "method": "agent.execute",
           │     "params": {"input": collected_data},
           │     "id": 1
           │   }
           │
           ├─► Call backend service
           │   (awaits rpc_callable)
           │
           └─► Get orchestration result
               {
                 "booking_id": "BK20260302001",
                 "confirmation_code": "XYZ789",
                 "price": 250.00,
                 "airline": "Delta",
                 "departure": "2026-03-15T14:30:00Z"
               }
                   │
                   ▼
           format_rpc_result()
                   │
                   ├─► Render template with result
                   ├─► Call LLM for friendly format
                   └─► Return natural language message

## 8. KEY BUSINESS LOGIC DECISIONS

    ┌─────────────────────────────────────────────────────────────┐
    │ Decision Points in process_user_message()                   │
    └─────────────────────────────────────────────────────────────┘

    1. Session Valid?
       └─ NO → Return "Session expired"
       └─ YES → Continue

    2. Services Available?
       └─ NO (OpenAI/Template) → Fallback mode, echo user
       └─ YES → Proceed with LLM

    3. Orchestration Ready?
       └─ NO (proceed=False) → Return next question
       └─ YES (proceed=True) → 
           4. RPC Execution Successful?
              └─ NO → Return error message
              └─ YES → Format and return result (COMPLETE)

## 9. TECHNOLOGY STACK

    Frontend       │ Backend               │ Infrastructure
    ────────────────────────────────────────────────────────
    JavaScript     │ Python 3.11+          │ Docker
    WebSocket API  │ FastAPI               │ Docker Compose
    Chat UI        │ OpenAI SDK            │ Redis
                   │ Jinja2                │ Uvicorn ASGI
                   │ Pydantic              │
                   │ async/await           │

## 10. PERFORMANCE & SCALABILITY NOTES

    • WebSocket: Real-time, persistent connections
    • Redis: Session persistence across restarts
    • Async/await: Non-blocking I/O, supports 1000s of concurrent users
    • LLM Caching: Each response is deterministic (temp=0.2)
    • Message Batching: History sent in single prompt
    • Timeout: 30s per LLM call (prevents hanging)

"""

import uuid
import json
import logging
from datetime import datetime
from typing import Optional, Dict, Any, Tuple, NamedTuple, List, Union
from fastapi import WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field

# Import state store functions for Redis-backed session storage
from core.state_store import (
    save_chat_session,
    get_chat_session,
    delete_chat_session,
    update_chat_history
)

logger = logging.getLogger(__name__)


# =============================================================================
# CONSTANTS & MESSAGE TEMPLATES
# =============================================================================
class MessageTemplates:
    """Constants for WebSocket message templates"""
    WELCOME = "Welcome to the AI Assistant! How can I help you today?"
    SESSION_EXPIRED = "Session expired. Please refresh and try again."
    INVALID_FORMAT = "Invalid message format. Please send JSON with 'message' field."
    COMPLETION = "Chat session completed. Thank you!"
    ERROR_SESSION = "Session error. Unable to retrieve conversation history."
    ERROR_SERVICE = "Service unavailable. Using fallback response."
    ERROR_PARSING = "Failed to parse response. Please try again."


# =============================================================================
# PYDANTIC REQUEST/RESPONSE MODELS
# =============================================================================

class WebSocketMessageIn(BaseModel):
    """
    WebSocket incoming message from client
    
    Validates all incoming WebSocket messages with strict typing.
    
    Attributes:
        message: The user's message content
        type: Message type (default: "message")
        timestamp: Optional client-side timestamp
    
    Example:
        >>> msg = WebSocketMessageIn(message="Book a flight to NYC")
        >>> msg.message
        'Book a flight to NYC'
    """
    message: str = Field(..., min_length=1, max_length=10000, description="User message content")
    type: str = Field(default="message", pattern="^(message|command|action)$")
    timestamp: Optional[int] = Field(default=None, description="Client timestamp in epoch ms")
    
    class Config:
        json_schema_extra = {
            "example": {
                "message": "Book a flight from NYC to LAX",
                "type": "message",
                "timestamp": 1709433600000
            }
        }


class MessageHistory(BaseModel):
    """
    Single message in conversation history
    
    Attributes:
        role: "user" or "assistant"
        content: Message text
        timestamp: ISO 8601 timestamp
        message_id: Unique identifier for this message
    """
    role: str = Field(..., pattern="^(user|assistant)$")
    content: str = Field(..., min_length=1, max_length=10000)
    timestamp: str = Field(default_factory=lambda: datetime.utcnow().isoformat() + "Z")
    message_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    
    class Config:
        json_schema_extra = {
            "example": {
                "role": "user",
                "content": "Where do I want to go?",
                "timestamp": "2026-03-02T10:30:45Z",
                "message_id": "msg-123..."
            }
        }


class SessionState(BaseModel):
    """
    Session state for conversation tracking
    
    Attributes:
        session_id: Unique session identifier
        user_id: Optional user identifier
        origin: Travel origin (airport code or city)
        destination: Travel destination
        departure_date: ISO 8601 date
        return_date: Optional return date
        passengers: Number of passengers
        cabin_class: Economy, Business, First, etc.
        proceed: Whether booking is ready to execute
        last_activity: Timestamp of last user activity
        created_at: Session creation timestamp
    """
    session_id: str
    user_id: Optional[str] = None
    origin: Optional[str] = None
    destination: Optional[str] = None
    departure_date: Optional[str] = None
    return_date: Optional[str] = None
    passengers: int = Field(default=1, ge=1, le=9)
    cabin_class: str = Field(default="economy", pattern="^(economy|business|first)$")
    proceed: bool = False
    last_activity: str = Field(default_factory=lambda: datetime.utcnow().isoformat() + "Z")
    created_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat() + "Z")
    metadata: Dict[str, Any] = Field(default_factory=dict)
    
    class Config:
        json_schema_extra = {
            "example": {
                "session_id": "550e8400-e29b-41d4-a716-446655440000",
                "user_id": "user-123",
                "origin": "JFK",
                "destination": "LAX",
                "departure_date": "2026-03-15",
                "return_date": "2026-03-22",
                "passengers": 2,
                "cabin_class": "business",
                "proceed": False,
                "last_activity": "2026-03-02T10:30:45Z",
                "created_at": "2026-03-02T09:00:00Z"
            }
        }


class SessionData(BaseModel):
    """
    Complete session data persisted in Redis
    
    Attributes:
        session_id: Unique identifier
        state: Current session state
        history: Conversation message history
        metadata: Additional context data
    """
    session_id: str
    state: SessionState
    history: List[MessageHistory] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)


# =============================================================================
# RESPONSE MODELS & BUILDERS
# =============================================================================

class ChatResponse(BaseModel):
    """
    Pydantic-based structured chat response model
    
    Attributes:
        type: Response type ("message", "status", "final")
        role: "assistant" for assistant responses
        message: Response content
        session_id: Session identifier
        is_html: Whether message contains HTML
        final: Whether this closes the session
        data: Optional metadata/data payload
        timestamp: Response timestamp
    """
    type: str = Field(default="message", pattern="^(message|status|final|error)$")
    role: str = Field(default="assistant", pattern="^(assistant|system)$")
    message: str = Field(..., min_length=1, max_length=50000)
    session_id: str
    is_html: bool = Field(default=False)
    final: bool = Field(default=False)
    data: Optional[Dict[str, Any]] = None
    timestamp: str = Field(default_factory=lambda: datetime.utcnow().isoformat() + "Z")
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        return self.model_dump(exclude_none=True)
    
    class Config:
        json_schema_extra = {
            "example": {
                "type": "message",
                "role": "assistant",
                "message": "Great! I found flights from NYC to LAX on March 15.",
                "session_id": "550e8400-e29b-41d4-a716-446655440000",
                "is_html": False,
                "final": False,
                "timestamp": "2026-03-02T10:30:45Z"
            }
        }


class ErrorResponse(BaseModel):
    """
    Pydantic-based error response model
    
    Attributes:
        type: Always "error"
        message: Error message
        error_code: Error code for client handling
        details: Optional detailed error information
        timestamp: Error timestamp
    """
    type: str = Field(default="error")
    message: str = Field(..., min_length=1, max_length=10000)
    error_code: str = Field(default="UNKNOWN_ERROR", pattern="^[A-Z_]+$")
    details: Optional[Dict[str, Any]] = None
    timestamp: str = Field(default_factory=lambda: datetime.utcnow().isoformat() + "Z")
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        return self.model_dump(exclude_none=True)
    
    class Config:
        json_schema_extra = {
            "example": {
                "type": "error",
                "message": "Failed to process your request",
                "error_code": "LLM_API_ERROR",
                "timestamp": "2026-03-02T10:30:45Z"
            }
        }


class ResponseBuilder:
    """
    Builder pattern for constructing chat responses (Facade)
    
    Simplifies response creation and ensures consistent structure.
    Handles both success and error responses with minimal code.
    
    Example:
        response = ResponseBuilder.message("Hello", session_id).final().build()
    """
    
    @staticmethod
    def message(text: str, session_id: str) -> 'ResponseFactory':
        """Create a success message response
        
        Args:
            text: Message content
            session_id: Session identifier
            
        Returns:
            ResponseFactory for chaining
        """
        return ResponseFactory(ChatResponse(
            type="message",
            role="assistant",
            message=text,
            session_id=session_id
        ))
    
    @staticmethod
    def error(text: str, error_code: str = "UNKNOWN_ERROR") -> 'ResponseFactory':
        """Create an error response
        
        Args:
            text: Error message
            error_code: Machine-readable error code
            
        Returns:
            ResponseFactory for chaining
        """
        return ResponseFactory(ErrorResponse(message=text, error_code=error_code))


class ResponseFactory:
    """
    Factory for building responses with fluent interface
    
    Supports chaining methods for clean response construction.
    """
    
    def __init__(self, response: Union[ChatResponse, ErrorResponse]):
        """Initialize with base response object
        
        Args:
            response: ChatResponse or ErrorResponse instance
        """
        self._response = response
    
    def final(self) -> 'ResponseFactory':
        """Mark response as final (closes session)
        
        Returns:
            Self for chaining
        """
        if isinstance(self._response, ChatResponse):
            self._response.final = True
        return self
    
    def with_data(self, data: Dict[str, Any]) -> 'ResponseFactory':
        """Add metadata to response
        
        Args:
            data: Metadata dictionary
            
        Returns:
            Self for chaining
        """
        if isinstance(self._response, ChatResponse):
            self._response.data = data
        return self
    
    def build(self) -> Dict[str, Any]:
        """Build final response dictionary
        
        Returns:
            Dictionary ready for JSON serialization
        """
        return self._response.to_dict()


# =============================================================================
# RPC REQUEST/RESPONSE MODELS
# =============================================================================

class RPCRequest(BaseModel):
    """
    JSON-RPC 2.0 request model with validation
    
    Attributes:
        jsonrpc: Protocol version (always "2.0")
        method: RPC method name (e.g., "agent.execute")
        params: Method parameters with flexible structure
        id: Request ID for response correlation
    """
    jsonrpc: str = Field(default="2.0", pattern="^2\\.0$")
    method: str = Field(..., min_length=1, max_length=100, pattern="^[a-z]+\\.[a-z]+$")
    params: Optional[Dict[str, Any]] = None
    id: Union[int, str] = Field(default=1)
    
    class Config:
        json_schema_extra = {
            "example": {
                "jsonrpc": "2.0",
                "method": "agent.execute",
                "params": {
                    "input": {
                        "origin": "JFK",
                        "destination": "LAX",
                        "departure_date": "2026-03-15"
                    }
                },
                "id": 1
            }
        }


class RPCResponse(BaseModel):
    """
    JSON-RPC 2.0 response model
    
    Attributes:
        jsonrpc: Protocol version (always "2.0")
        result: Response data (if successful)
        error: Error information (if failed)
        id: Request ID for correlation
    """
    jsonrpc: str = Field(default="2.0")
    result: Optional[Dict[str, Any]] = None
    error: Optional[Dict[str, Any]] = None
    id: Union[int, str] = Field(default=1)
    
    class Config:
        json_schema_extra = {
            "example": {
                "jsonrpc": "2.0",
                "result": {
                    "status": "success",
                    "booking_id": "BK12345"
                },
                "id": 1
            }
        }


class OrchestrationRequest(BaseModel):
    """
    LLM orchestration request model
    
    Attributes:
        session_id: Session identifier
        user_message: Current user input
        history: Previous conversation messages
        state: Current session state
        template_config: Template rendering configuration
    """
    session_id: str
    user_message: str = Field(..., min_length=1, max_length=10000)
    history: List[MessageHistory] = Field(default_factory=list)
    state: Optional[SessionState] = None
    template_config: Optional[Dict[str, Any]] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "session_id": "550e8400-e29b-41d4-a716-446655440000",
                "user_message": "I want to book a flight",
                "history": [],
                "state": None
            }
        }


class OrchestrationResponse(BaseModel):
    """
    LLM orchestration response model
    
    Attributes:
        session_id: Session identifier
        response: LLM response text
        state_update: Updated session state
        proceed: Whether booking is ready
        action: Next action to take
    """
    session_id: str
    response: str = Field(..., min_length=1, max_length=50000)
    state_update: Optional[SessionState] = None
    proceed: bool = False
    action: str = Field(default="continue", pattern="^(continue|proceed|error)$")
    
    class Config:
        json_schema_extra = {
            "example": {
                "session_id": "550e8400-e29b-41d4-a716-446655440000",
                "response": "Great! Found flights from NYC to LAX",
                "state_update": None,
                "proceed": False,
                "action": "continue"
            }
        }


# =============================================================================
# SESSION REPOSITORY PATTERN
# =============================================================================
# (Repository Pattern: Abstracts Redis storage operations for sessions)

async def send_welcome_message(websocket: WebSocket, session_id: str) -> None:
    """Send welcome greeting to newly connected client.
    
    This is the first message the client receives after WebSocket connection.
    Sets the tone for the conversation and provides initial guidance.
    
    Args:
        websocket: Active WebSocket connection
        session_id: Unique session identifier
        
    Raises:
        WebSocketDisconnect: If client disconnects before sending
        
    Side Effects:
        Sends JSON message through WebSocket
    """
    response = ResponseBuilder.message(MessageTemplates.WELCOME, session_id).build()
    await websocket.send_json(response)
    logger.info(f"📨 Welcome message sent to session: {session_id}")


async def initialize_session(session_id: str) -> None:
    """Initialize new chat session in Redis with empty history.
    
    Creates the session storage structure and persists it to Redis.
    All subsequent messages are appended to this session's history.
    
    Args:
        session_id: Unique session identifier
        
    Returns:
        None
        
    Side Effects:
        Writes new session document to Redis
        
    Example:
        await initialize_session(str(uuid.uuid4()))
    """
    session_data = {
        "created_at": datetime.utcnow().isoformat(),
        "history": []
    }
    await save_chat_session(session_id, session_data)
    logger.info(f"✅ Initialized session: {session_id}")


async def add_user_message(session_id: str, message_text: str) -> Optional[Dict]:
    """Append user message to session history and return updated session.
    
    This function implements the Repository pattern - hides Redis complexity
    behind a simple interface. It handles timestamp injection and persistence.
    
    Args:
        session_id: Unique session identifier
        message_text: User's input message
        
    Returns:
        Updated session dict with full history, or None if session not found
        
    Side Effects:
        Appends message to Redis session document
        
    Example:
        session = await add_user_message(session_id, "Book me a flight")
        if session:
            logger.info(f"History length: {len(session['history'])}")
    """
    user_message = {
        "role": "user",
        "content": message_text,
        "timestamp": datetime.utcnow().isoformat()
    }
    await update_chat_history(session_id, user_message)
    session = await get_chat_session(session_id)
    
    if session:
        logger.debug(f"💾 User message saved. History length: {len(session.get('history', []))}")
    
    return session


async def add_assistant_message(session_id: str, message_text: str) -> None:
    """Append assistant response to session history.
    
    Records the AI's response in the session for context in future turns.
    Timestamps are added automatically for audit trail.
    
    Args:
        session_id: Unique session identifier
        message_text: Assistant's response message
        
    Returns:
        None
        
    Side Effects:
        Appends message to Redis session document
        
    Example:
        await add_assistant_message(session_id, "I found 3 flights for you")
    """
    assistant_message = {
        "role": "assistant",
        "content": message_text,
        "timestamp": datetime.utcnow().isoformat()
    }
    await update_chat_history(session_id, assistant_message)
    logger.debug(f"💾 Assistant message saved to session: {session_id}")


async def cleanup_session(session_id: str) -> None:
    """Delete session from Redis after conversation ends.
    
    Implements proper cleanup to prevent memory leaks and comply with
    data retention policies. Should always be called in finally blocks.
    
    Args:
        session_id: Unique session identifier
        
    Returns:
        None
        
    Side Effects:
        Deletes session document from Redis
        
    Example:
        try:
            await process_chat(...)
        finally:
            await cleanup_session(session_id)
    """
    await delete_chat_session(session_id)
    logger.info(f"✅ Cleaned up session: {session_id}")


# =============================================================================
# LLM ORCHESTRATION FACADE
# =============================================================================
# (Facade Pattern: Simplifies complex LLM interaction workflow)

def render_orchestration_prompt(template_env, history: list) -> str:
    """Render Jinja2 orchestration template with conversation history.
    
    The template (conversational_orchestration.j2) is the single source of truth
    for all prompting logic. It contains system context, required fields, and
    decision criteria embedded as configuration.
    
    Args:
        template_env: Jinja2 environment with template loader
        history: List of message dicts with 'role' and 'content' keys
        
    Returns:
        Rendered template string ready for LLM input
        
    Raises:
        jinja2.TemplateNotFound: If template file not found
        jinja2.TemplateError: If template rendering fails
        
    Example:
        prompt = render_orchestration_prompt(flask_app.jinja_env, session['history'])
        response = openai.chat.completions.create(messages=[{"role": "system", "content": prompt}])
    """
    try:
        orchestration_template = template_env.get_template('system_prompts/conversational_orchestration.j2')
        rendered = orchestration_template.render(history=history)
        logger.debug(f"✅ Template rendered ({len(rendered)} chars)")
        return rendered
    except Exception as e:
        logger.error(f"❌ Template rendering error: {e}", exc_info=True)
        raise


async def call_llm(openai_client, prompt: str) -> Dict:
    """Execute OpenAI API call with JSON response parsing.
    
    Calls GPT-4O with structured output (JSON mode) to ensure consistent,
    parseable responses. Temperature is low (0.2) for deterministic behavior.
    
    Args:
        openai_client: Initialized OpenAI client instance
        prompt: System prompt with orchestration instructions
        
    Returns:
        Parsed JSON response as dictionary
        
    Raises:
        openai.APIError: If API call fails
        json.JSONDecodeError: If response is not valid JSON
        
    Side Effects:
        Makes HTTP request to OpenAI API (may incur costs)
        
    Example:
        result = await call_llm(client, "Your prompt here")
        if result.get("proceed"):
            # Execute RPC with result["input"]
    """
    try:
        logger.debug("🤖 Calling GPT-4O...")
        completion = openai_client.chat.completions.create(
            model="gpt-4o",
            messages=[{"role": "system", "content": prompt}],
            temperature=0.2,  # Low temp for consistency
            max_tokens=800,   # Prevent long-winded responses
            response_format={"type": "json_object"},
            timeout=30.0,
        )
        
        response_json = completion.choices[0].message.content.strip()
        parsed = json.loads(response_json)
        logger.debug(f"✅ LLM response received (keys: {list(parsed.keys())})")
        return parsed
        
    except json.JSONDecodeError as e:
        logger.error(f"❌ LLM returned non-JSON: {response_json[:100]}")
        raise
    except Exception as e:
        logger.error(f"❌ LLM API error: {e}", exc_info=True)
        raise


async def process_orchestration(
    template_env,
    openai_client,
    history: list
) -> Tuple[Optional[str], bool, Optional[Dict]]:
    """Process user input through LLM-based orchestration engine.
    
    This function implements the Facade pattern - it hides the complexity of
    template rendering + LLM calling + response parsing behind a simple interface.
    
    ┌─────────────────────────────────────────────────────────────────┐
    │ ORCHESTRATION BUSINESS LOGIC FLOWCHART                          │
    └─────────────────────────────────────────────────────────────────┘

    INPUT: Conversation history from Redis
    ┌──────────────────────────────────┐
    │ history = [                      │
    │   {role: "assistant",            │
    │    content: "Welcome..."},       │
    │   {role: "user",                 │
    │    content: "Book NYC to LAX"}    │
    │ ]                                │
    └──────────────────────────────────┘
           │
           ▼
    ┌─────────────────────────────────┐
    │ STEP 1: TEMPLATE RENDERING      │
    ├─────────────────────────────────┤
    │ • Load: conversational_          │
    │   orchestration.j2               │
    │ • Context: history (all msg)     │
    │ • Output: System prompt text     │
    │ • Contains: rules, decisions,    │
    │   format instructions            │
    └─────────────────────────────────┘
           │
           ▼
    ┌─────────────────────────────────┐
    │ STEP 2: LLM CALL                │
    ├─────────────────────────────────┤
    │ • Model: GPT-4O                 │
    │ • Temp: 0.2 (consistent)        │
    │ • Tokens: 800 max               │
    │ • Format: JSON response         │
    │ • Timeout: 30 seconds           │
    └─────────────────────────────────┘
           │
           ▼
    ┌─────────────────────────────────┐
    │ STEP 3: RESPONSE PARSING        │
    ├─────────────────────────────────┤
    │ Parse JSON to extract:          │
    │ {                               │
    │   "message": "What date...",    │
    │   "proceed": true/false,        │
    │   "input": {                    │
    │     "origin": "NYC",            │
    │     "destination": "LAX",       │
    │     "date": "2026-03-15"        │
    │   }                             │
    │ }                               │
    └─────────────────────────────────┘
           │
           ├──────────────────┐
           │                  │
      proceed=False      proceed=True
           │                  │
           ▼                  ▼
    Returns:             Returns:
    (message,            (message,
     False,               True,
     None)               input_dict)
           │                  │
           └────────┬─────────┘
                    │
          OUTPUT: Decision Tuple
                    │
    • message: Text to send to user
    • proceed: Ready for RPC call?
    • input: Collected data (if ready)

    KEY BUSINESS DECISIONS:
    ├─ Is all required data collected? (origin, destination, date)
    ├─ Is the user input valid? (dates, airports exist)
    ├─ Should we ask another question or proceed?
    └─ What's the most helpful next message?

    TEMPLATE CONFIGURATION:
    ├─ required_fields: [origin, destination, date, passengers]
    ├─ airport_mapping: {"NYC": "JFK", "LAX": "LAX", ...}
    ├─ system_context: Travel booking rules and constraints
    └─ response_instructions: How to format messages

    The orchestration template determines:
    1. What fields are still missing
    2. Which field to ask about next
    3. When all data is collected (proceed=true)
    4. How to phrase the response naturally

    EXAMPLE FLOW:
    ─────────────
    Turn 1:
    User: "Book me a flight"
    └─ Template recognizes: No origin, destination, date
    └─ Returns: {message: "Where from?", proceed: false}

    Turn 2:
    User: "From NYC to LAX"
    └─ Template recognizes: Origin & destination known, date missing
    └─ Returns: {message: "What date?", proceed: false}

    Turn 3:
    User: "March 15, 2026"
    └─ Template recognizes: All fields collected & valid
    └─ Returns: {
           message: "Booking your flight...",
           proceed: true,
           input: {origin: "NYC", destination: "LAX", date: "..."}
         }
    
    Args:
        template_env: Jinja2 environment
        openai_client: OpenAI client instance
        history: Conversation history as list of message dicts
        
    Returns:
        Tuple of (message, proceed_flag, orchestration_input)
        - message: Next message to send to user
        - proceed_flag: True if ready to execute RPC
        - orchestration_input: Dict of collected data if proceed=True, else None
        
    Example:
        msg, proceed, data = await process_orchestration(env, client, history)
        if proceed:
            rpc_result = await execute_rpc(rpc, data)
        else:
            await send_message(ws, msg, session_id)
    """
    try:
        prompt = render_orchestration_prompt(template_env, history)
        orchestration_obj = await call_llm(openai_client, prompt)
        
        proceed = orchestration_obj.get("proceed", False)
        orchestration_input = orchestration_obj.get("input") if proceed else None
        message = (
            orchestration_obj.get("message") or 
            orchestration_obj.get("response") or 
            str(orchestration_obj)
        )
        
        logger.info(f"📊 Orchestration: proceed={proceed}, msg_len={len(message)}")
        return message, proceed, orchestration_input
        
    except Exception as e:
        logger.warning(f"⚠️  LLM orchestration failed: {e}")
        error_str = str(e)
        if "401" in error_str or "API key" in error_str or "authentication" in error_str.lower():
            return (
                "⚠️ **AI Service Authentication Error**\n\n"
                "The OpenAI API key is invalid or expired. "
                "Please update the `OPENAI_API_KEY` environment variable with a valid key and restart the service.\n\n"
                "To set it: `export OPENAI_API_KEY=sk-your-valid-key`"
            ), False, None
        return (
            "I'm sorry, the AI service encountered an error processing your request. "
            "Please try again in a moment."
        ), False, None


# =============================================================================
# RPC COMMAND PATTERN
# =============================================================================
# (Command Pattern: Encapsulates RPC execution requests as objects)

async def execute_rpc(rpc, orchestration_input: Dict) -> Any:
    """Execute JSON-RPC 2.0 command with orchestrated input data.
    
    Builds and sends an RPC request to the backend orchestration service
    (agent.execute method). This is where the actual business logic happens.
    
    Args:
        rpc: RPC service client/callable
        orchestration_input: Dict of collected data from LLM orchestration
        
    Returns:
        RPC response object (structure depends on backend)
        
    Raises:
        Exception: Raised by RPC layer (network, timeout, backend error)
        
    Side Effects:
        Makes RPC call to backend service (may have side effects)
        
    Example:
        input_data = {"origin": "NYC", "destination": "LAX", "date": "2024-03-10"}
        result = await execute_rpc(rpc_client, input_data)
        # result = {"booking_id": "BK123", "confirmation": "..."}
    """
    logger.info(f"🚀 RPC Execution Start")
    logger.info(f"📋 Input: {json.dumps(orchestration_input, indent=2)}")
    
    method_name = "agent.execute"
    rpc_req = RPCRequest(
        jsonrpc="2.0",
        method=method_name,
        params={"input": orchestration_input},
        id=1
    )
    
    logger.info(f"📞 Calling RPC method: {method_name}")
    result = await rpc(rpc_req)
    logger.info(f"✅ RPC completed")
    logger.debug(f"📊 Result: {str(result)[:200]}")
    
    return result


async def format_rpc_result(
    template_env,
    openai_client,
    history: list,
    orchestration_result: Any
) -> str:
    """Format RPC result using LLM for user-friendly presentation.
    
    Takes the raw RPC response and uses the LLM to generate a natural,
    conversational message to send back to the user. This decouples the
    backend response format from the user-facing message format.
    
    Args:
        template_env: Jinja2 template environment
        openai_client: OpenAI client instance
        history: Conversation history for context
        orchestration_result: Raw RPC response to format
        
    Returns:
        Formatted message string suitable for displaying to user
        
    Example:
        result = {"booking_id": "BK123", "price": 250.00}
        message = await format_rpc_result(env, client, history, result)
        # message = "Great! I've booked your flight. Confirmation: BK123"
    """
    try:
        logger.debug(f"📝 Formatting RPC result...")
        
        orchestration_template = template_env.get_template('system_prompts/conversational_orchestration.j2')
        result_prompt = orchestration_template.render(
            history=history,
            orchestration_result=json.dumps(orchestration_result, indent=2)
        )
        
        result_obj = await call_llm(openai_client, result_prompt)
        formatted_message = result_obj.get("message") or str(result_obj)
        
        logger.info(f"✅ Result formatted ({len(formatted_message)} chars)")
        return formatted_message
        
    except Exception as e:
        logger.error(f"❌ Result formatting error: {e}", exc_info=True)
        fallback = f"Request completed successfully. Details: {str(orchestration_result)[:200]}"
        return fallback


# =============================================================================
# MESSAGE HANDLING & VALIDATION STRATEGY
# =============================================================================
# (Strategy Pattern: Different handlers for different message types)

async def send_message(websocket: WebSocket, message: str, session_id: str, final: bool = False, is_loading: bool = False) -> None:
    """Send formatted chat message to client via WebSocket.
    
    Wraps message in JSON envelope with metadata. Uses ResponseBuilder
    to ensure consistent message format across all messages.
    
    Args:
        websocket: Active WebSocket connection
        message: Message content
        session_id: Session identifier
        final: If True, signals to client this is the last message
        is_loading: If True, indicates a loading/processing status message
        
    Raises:
        WebSocketDisconnect: If client disconnected
        
    Side Effects:
        Sends JSON message through WebSocket
        
    Example:
        await send_message(ws, "Your booking is confirmed", session_id, final=True)
        await send_message(ws, "Processing...", session_id, is_loading=True)
    """
    response = ResponseBuilder.message(message, session_id)
    if final:
        response = response.final()
    
    response_dict = response.build()
    
    # Add loading flag and adjust message type for loading messages
    if is_loading:
        response_dict["is_loading"] = True
        response_dict["type"] = "status"
        response_dict["role"] = "system"
    
    try:
        await websocket.send_json(response_dict)
        logger.debug(f"📤 Message sent ({len(message)} chars, final={final}, loading={is_loading})")
    except Exception as e:
        logger.error(f"❌ Failed to send message: {e}")
        raise


async def send_error(websocket: WebSocket, error_message: str) -> None:
    """Send structured error message to client.
    
    Errors are marked with type="error" to distinguish from normal messages.
    This allows clients to display errors differently (red text, alert box, etc).
    
    Args:
        websocket: Active WebSocket connection
        error_message: Error description
        
    Side Effects:
        Sends error JSON through WebSocket (fails gracefully)
        
    Example:
        await send_error(ws, "Invalid input: date must be in future")
    """
    try:
        response = ResponseBuilder.error(error_message).build()
        await websocket.send_json(response)
        logger.warning(f"⚠️  Error sent: {error_message[:50]}")
    except Exception as e:
        logger.warning(f"⚠️  Failed to send error message: {e}")


async def handle_chat_completion(websocket: WebSocket, session_id: str) -> None:
    """Send final completion message and signal chat session end.
    
    This message tells the client that the orchestration is complete
    and the conversation can be closed. Used to implement auto-close behavior.
    
    Args:
        websocket: Active WebSocket connection
        session_id: Session identifier
        
    Side Effects:
        Sends final message, may close WebSocket connection
        
    Example:
        await handle_chat_completion(ws, session_id)
        await websocket.close()
    """
    try:
        logger.info(f"✅ Orchestration complete. Session: {session_id}")
        response = ResponseBuilder.message(
            MessageTemplates.COMPLETION, 
            session_id
        ).final().build()
        await websocket.send_json(response)
    except Exception as e:
        logger.warning(f"⚠️  Failed to send completion message: {e}")


def parse_message(data: str) -> Tuple[Optional[str], bool]:
    """Extract and validate message from WebSocket JSON data.
    
    Parses incoming JSON, extracts the 'message' field, and validates
    that it's not empty. This is a validation strategy function.
    
    Args:
        data: Raw JSON string from WebSocket.receive_text()
        
    Returns:
        Tuple of (message_text, success)
        - message_text: Extracted message or None if parsing failed
        - success: True if parsed successfully and non-empty
        
    Raises:
        Catches JSONDecodeError internally - never raises
        
    Example:
        text, ok = parse_message('{"message": "Book me a flight"}')
        # Returns: ("Book me a flight", True)
    """
    try:
        payload = json.loads(data)
        message_text = payload.get("message", "").strip()
        
        if not message_text:
            logger.debug("❌ Empty message received")
            return None, False
        
        logger.debug(f"📨 Received: {message_text[:100]}")
        return message_text, True
        
    except json.JSONDecodeError as e:
        logger.error(f"❌ Invalid JSON: {e}")
        return None, False


# =============================================================================
# MESSAGE PROCESSING PIPELINE
# =============================================================================
# (Chain of Responsibility: Each step in the pipeline handles one concern)

async def process_user_message(
    session_id: str,
    message_text: str,
    template_env,
    openai_client,
    rpc,
    websocket: Optional[WebSocket] = None
) -> Tuple[Optional[str], bool]:
    """Process user input through the complete orchestration pipeline.
    
    Implements Chain of Responsibility pattern - each step is independent:
    1. Save message to Redis session
    2. Process through LLM orchestration
    3. If ready, execute RPC call
    4. Format result or continue conversation
    
    ┌──────────────────────────────────────────────────────────────────┐
    │ COMPLETE MESSAGE PROCESSING PIPELINE & BUSINESS LOGIC            │
    └──────────────────────────────────────────────────────────────────┘

    INPUT: User Text Message
    └─ "Book me a flight from NYC to Los Angeles on March 15"

    PIPELINE STEP 1: SESSION PERSISTENCE
    ─────────────────────────────────────
    ┌─────────────────────────────────────┐
    │ add_user_message(session_id, text)  │
    └─────────────────────────────────────┘
           │
           ├─► Create message object:
           │   {
           │     role: "user",
           │     content: full_text,
           │     timestamp: now_iso8601
           │   }
           │
           ├─► Redis operation:
           │   HGET session:SESSION_ID history
           │   Append message
           │   HSET session:SESSION_ID history updated_list
           │
           └─► Return: Updated session from Redis
               {
                 created_at: "...",
                 history: [all messages including new one]
               }

    BUSINESS LOGIC DECISION 1: Valid Session?
    ──────────────────────────────────────────
    if not session:
        └─ Session not found in Redis
        └─ IMPOSSIBLE STATE (user wouldn't reach here)
        └─ Return: (SESSION_EXPIRED_MSG, False)
        └─ Client: Refresh page & reconnect

    PIPELINE STEP 2: SERVICE AVAILABILITY CHECK
    ──────────────────────────────────────────
    Verify both services are available:
    ├─ openai_client: OpenAI SDK configured
    ├─ template_env: Jinja2 templates loaded
    │
    └─► BUSINESS LOGIC DECISION 2: Both Available?
        if not both:
            └─ Fallback mode (for testing)
            └─ Return: (f"Echo: {text}", False)
            └─ Client: Sees echo response
        else:
            └─ Proceed with LLM orchestration

    PIPELINE STEP 3: LLM ORCHESTRATION
    ─────────────────────────────────
    Call: process_orchestration(template_env, client, session.history)
    
    Returns: (message, proceed, input_data)
    
    BUSINESS LOGIC DECISION 3: Ready to Execute?
    ────────────────────────────────────────────
    if not proceed:
        ├─ Missing required fields
        ├─ Invalid input detected
        └─ Return: (message, False)
            └─ Example: "What is your departure date?"
            └─ Loop continues: client sends next message

    PIPELINE STEP 4: RPC EXECUTION (if proceed=True)
    ────────────────────────────────────────────────
    Call: _execute_and_format_rpc(...)
    
    ┌──────────────────────────────┐
    │ Sub-Step 4a: Build RPC Req   │
    ├──────────────────────────────┤
    │ {                            │
    │   jsonrpc: "2.0",           │
    │   method: "agent.execute",   │
    │   params: {                  │
    │     input: collected_data    │
    │   },                         │
    │   id: 1                      │
    │ }                            │
    └──────────────────────────────┘
           │
           ▼
    ┌──────────────────────────────┐
    │ Sub-Step 4b: Call Backend    │
    ├──────────────────────────────┤
    │ await rpc(rpc_request)       │
    │ Backend processes order      │
    │ Returns result object        │
    └──────────────────────────────┘
           │
           ▼
    ┌──────────────────────────────┐
    │ Sub-Step 4c: Format Result   │
    ├──────────────────────────────┤
    │ LLM formats raw result into  │
    │ friendly user message        │
    │ Raw: {booking_id: "...", ...}│
    │ Formatted: "Your flight is   │
    │ booked! Confirmation: ..."   │
    └──────────────────────────────┘

    BUSINESS LOGIC DECISION 4: RPC Success?
    ──────────────────────────────────────
    if rpc_error:
        └─ Backend failed
        └─ Network error
        └─ Return: (error_msg, False)
        └─ Loop continues: allow retry
    else:
        └─ Success
        └─ Return: (formatted_result, True)
        └─ Client receives final response
        └─ Connection closes

    FINAL OUTPUT: Decision Tuple
    ─────────────────────────────
    Returns: (response_message, orchestration_complete)

    Examples:
    ┌──────────────────────────────────┐
    │ Scenario 1: Still Collecting     │
    │ Return: (                        │
    │   "What is your email?",         │
    │   False                          │
    │ )                                │
    │ → Loop continues                 │
    └──────────────────────────────────┘

    ┌──────────────────────────────────┐
    │ Scenario 2: Ready to Execute     │
    │ Return: (                        │
    │   "Processing your booking...",  │
    │   True                           │
    │ )                                │
    │ → Loop breaks, session closes    │
    └──────────────────────────────────┘

    KEY BUSINESS RULES:
    ───────────────────
    • Resume session from Redis history (context preservation)
    • Validate all required fields (per template rules)
    • Support multi-turn conversation (loop allows many messages)
    • Graceful error handling (never crash, always respond)
    • Deterministic LLM behavior (temp=0.2 for consistency)
    • RPC isolation (errors don't break session)
    • Audit trail (all messages timestamped in Redis)

    Args:
        session_id: Unique session identifier
        message_text: Raw user input
        template_env: Jinja2 environment
        openai_client: OpenAI client instance
        rpc: RPC service client
        
    Returns:
        Tuple of (response_message, orchestration_complete)
        - response_message: Text to send back to user
        - orchestration_complete: True if conversation should end
        
    Example:
        msg, done = await process_user_message(sid, "Book a flight", env, client, rpc)
        if done:
            # Close conversation
        else:
            # Send msg and continue
    """
    try:
        # Step 1: Persist user message
        logger.debug(f"💾 Processing message: {message_text[:50]}")
        session = await add_user_message(session_id, message_text)
        
        if not session:
            logger.error(f"❌ Session not found: {session_id}")
            return MessageTemplates.SESSION_EXPIRED, False

        # Step 2: Check service availability
        if not openai_client or not template_env:
            logger.warning("⚠️  Services unavailable, fallback mode")
            return f"Echo: {message_text}", False

        # Step 3: LLM orchestration
        logger.debug(f"🤖 Orchestrating...")
        message, proceed, orchestration_input = await process_orchestration(
            template_env, 
            openai_client, 
            session["history"]
        )
        
        # Step 4: Conditional RPC execution
        if proceed and orchestration_input:
            logger.info(f"🔄 Ready to execute")
            return await _execute_and_format_rpc(
                template_env,
                openai_client,
                rpc,
                session["history"],
                orchestration_input,
                session_id,
                websocket
            )
        
        # Still collecting info
        logger.debug(f"❓ Collecting information")
        return message, False
        
    except Exception as e:
        logger.error(f"❌ Message processing error: {e}", exc_info=True)
        return f"Error: {str(e)[:100]}", False


async def _execute_and_format_rpc(
    template_env,
    openai_client,
    rpc,
    history: list,
    orchestration_input: Dict,
    session_id: str,
    websocket: Optional[WebSocket] = None
) -> Tuple[str, bool]:
    """Execute RPC and format result (helper for process_user_message).
    
    This is a sub-step in the message processing pipeline. Extracted to keep
    process_user_message focused on orchestration flow, not RPC details.
    
    Args:
        template_env: Jinja2 environment
        openai_client: OpenAI client instance
        rpc: RPC service client
        history: Conversation history for context
        orchestration_input: Data collected by orchestration
        session_id: Session identifier
        
    Returns:
        Tuple of (formatted_response, True)
        
    Raises:
        Caught internally - returns error message instead
        
    Example:
        msg, _ = await _execute_and_format_rpc(
            env, client, rpc, history, input_data, sid
        )
    """
    try:
        logger.info(f"📞 RPC execution: {session_id}")
        
        # =====================================================================
        # Send "Orchestration Triggered" message with loading indicator
        # =====================================================================
        # This appears in the chat as a loading-style message so the user
        # understands that the orchestration backend is processing their request
        # =====================================================================
        orchestration_msg = (
            "🔄 **Orchestration Started**\n\n"
            "Processing your request through the backend service...\n\n"
            "**Steps:**\n"
            "• ✓ Collecting your inputs\n"
            "• ⏳ Validating data with backend\n"
            "• ⏳ Executing booking system\n"
            "• ⏳ Formatting results\n\n"
            "*Please wait while we process your request...*"
        )
        
        if websocket:
            try:
                # Send via send_message with loading flag
                await send_message(websocket, orchestration_msg, session_id, is_loading=True)
                # Add to conversation history
                await add_assistant_message(session_id, orchestration_msg)
                logger.info(f"📬 Sent orchestration startup message: {session_id}")
                
            except Exception as msg_error:
                logger.warning(f"⚠️  Could not send orchestration message: {msg_error}")
        
        # Execute RPC while orchestration message is shown
        logger.info(f"⏳ Executing RPC for {session_id}")
        rpc_result = await execute_rpc(rpc, orchestration_input)
        
        # Format the result message
        logger.debug(f"📝 Formatting RPC result response")
        chat_message = await format_rpc_result(
            template_env,
            openai_client,
            history,
            rpc_result
        )
        
        # Return formatted message (will be sent by _message_loop)
        return chat_message, True
        
    except Exception as rpc_error:
        logger.error(f"❌ RPC failed: {rpc_error}", exc_info=True)
        error_msg = f"Request processing failed: {str(rpc_error)[:100]}"
        return error_msg, False


async def handle_websocket_error(websocket: WebSocket, error_type: str, error: Exception) -> None:
    """Route different error types to appropriate handlers (Strategy pattern).
    
    Centralizes error handling logic - different error types get different
    treatments. Some are logged as warnings, others as errors, some don't
    send responses back to client.
    
    Args:
        websocket: Active WebSocket connection
        error_type: Type of error ("json", "disconnect", "message", etc)
        error: Exception object (None for disconnect)
        
    Side Effects:
        Sends error response, logs appropriate level
        
    Error Types:
        json: Invalid JSON from client
        disconnect: Client disconnected WebSocket
        message: Unexpected error during message processing
        
    Example:
        try:
            data = await ws.receive_text()
        except json.JSONDecodeError as e:
            await handle_websocket_error(ws, "json", e)
    """
    if error_type == "json":
        logger.warning(f"⚠️  JSON decode error: {error}")
        await send_error(websocket, MessageTemplates.INVALID_FORMAT)
        
    elif error_type == "disconnect":
        logger.info(f"🔌 Client disconnected")
        # No response needed - client is gone
        
    else:
        logger.error(f"❌ WebSocket error ({error_type}): {error}", exc_info=True)
        await send_error(websocket, f"Server error: {str(error)[:80]}")


# =============================================================================
# MAIN WEBSOCKET HANDLER & LIFECYCLE MANAGEMENT
# =============================================================================
# (Coordinator Pattern: Orchestrates the complete chat lifecycle)

async def websocket_chat_handler(
    websocket: WebSocket,
    session_id: str,
    template_env,
    openai_client,
    rpc
):
    """Main WebSocket chat handler - orchestrates complete conversation lifecycle.
    
    This is the entry point for new WebSocket connections. It coordinates:
    1. Connection acceptance and welcome message
    2. Session initialization in Redis
    3. Message processing loop
    4. Error handling and cleanup
    
    ┌──────────────────────────────────────────────────────────────────┐
    │ WEBSOCKET LIFECYCLE & HANDLER FLOW                               │
    └──────────────────────────────────────────────────────────────────┘

    ENTRY POINT: FastAPI WebSocket Route
    ────────────────────────────────────
    @app.websocket("/ws/conversation-chat/{session_id}")
    async def chat(websocket, session_id):
        await websocket_chat_handler(websocket, session_id, environ...)
    
    FLOW DIAGRAM:
    ─────────────
    
    [Client: WebSocket Connect Request]
                        │
                        ▼
    PHASE 1: CONNECTION SETUP
    ├─────────────────────────────────────┐
    │ 1. websocket.accept()               │
    │    └─ Upgrades HTTP → WebSocket     │
    │    └─ Completes TCP handshake       │
    │    └─ Ready to send/receive frames  │
    │                                     │
    │ 2. send_welcome_message(session_id) │
    │    └─ Creates ChatResponse object   │
    │    └─ Sends JSON to client          │
    │    └─ Client displays: "Welcome..." │
    │                                     │
    │ 3. initialize_session(session_id)   │
    │    └─ Redis SET session:SID {...}   │
    │    └─ Initial state: {created_at,   │
    │       history: []}                  │
    └─────────────────────────────────────┘
           │
           ▼
    PHASE 2: MESSAGE PROCESSING LOOP
    (See _message_loop docstring)
    ├─────────────────────────────────────┐
    │ await _message_loop(...)            │
    │                                     │
    │ • Receives user messages (blocking) │
    │ • Processes through pipeline        │
    │ • Sends responses                   │
    │ • Continues until done or error     │
    │                                     │
    │ Returns when:                       │
    │ ├─ orchestration_complete = True    │
    │ ├─ Client disconnects (expected)    │
    │ └─ Unrecoverable error              │
    └─────────────────────────────────────┘
           │
           ├─── Exception: WebSocketDisconnect
           │    └─ Client closed connection naturally
           │    └─ Logged as INFO (expected)
           │
           ├─── Exception: KeyboardInterrupt
           │    └─ Server SIGINT (Ctrl+C)
           │    └─ Logged as INFO (graceful shutdown)
           │
           ├─── Exception: Any Other
           │    └─ Unexpected error
           │    └─ Logged as ERROR
           │
           └─── Success: Loop completed naturally
                └─ orchestration_complete = True
    
    PHASE 3: CLEANUP (FINALLY BLOCK)
    ────────────────────────────────
    Always executes, regardless of how Phase 2 ended:
    
    ┌─────────────────────────────────────┐
    │ 1. Calculate session duration       │
    │    duration = now - session_start   │
    │    └─ Used for metrics/debugging    │
    │                                     │
    │ 2. cleanup_session(session_id)      │
    │    └─ Redis DEL session:SID         │
    │    └─ Removes history and metadata  │
    │    └─ Prevents memory leak          │
    │    └─ Complies with data retention  │
    │                                     │
    │ 3. websocket.close()                │
    │    └─ Gracefully closes TCP conn    │
    │    └─ Sends WebSocket close frame   │
    │    └─ Fails silently if already shut│
    └─────────────────────────────────────┘
           │
           ▼
    [Handler returns, connection terminated]

    STATE MACHINE:
    ──────────────
    
    ┌──────────┐
    │ ACCEPTED │  ← websocket.accept()
    └────┬─────┘
         │ send_welcome_message()
         ▼
    ┌──────────────┐
    │ WELCOME_SENT │  ← Client receives "Welcome..."
    └────┬─────────┘
         │ initialize_session()
         ▼
    ┌──────────────────┐
    │ SESSION_READY    │  ← Redis session created
    └────┬─────────────┘
         │ Enter message loop
         ▼
    ┌──────────────────┐  ← Can loop many times
    │ PROCESSING       │     (repeat for each message)
    └────┬─────────────┘
         │ Listen for messages
         │ Process & respond
         │ Check if done?
         │
         ├─ No → Loop back to PROCESSING
         │
         └─ Yes → ORCHESTRATION_COMPLETE
                └─────┐
                      ▼
                ┌──────────────────┐
                │ CLEANUP          │  ← Redis DEL, ws.close()
                └──────────────────┘
                      │
                      ▼
                ┌──────────────────┐
                │ TERMINATED       │  ← Handler exits
                └──────────────────┘

    ERROR RECOVERY STRATEGY:
    ────────────────────────
    
    If Exception in Phase 2:
    ├─ Log error details (including stack trace)
    ├─ Jump to Phase 3 (cleanup always runs)
    ├─ Notify client (if connection still open)
    └─ Close connection & cleanup Redis

    NO PARTIAL STATE: Redis always cleaned up
    NO HANGING CONNECTIONS: WebSocket always closed
    NO RESOURCE LEAKS: All exceptions handled

    THREADING/CONCURRENCY:
    ──────────────────────
    • Each WebSocket connection runs independently
    • Can handle 1000s concurrent users
    • Each gets own session_id (UUID)
    • Redis handles concurrent access
    • No shared state between connections
    • Async/await prevents blocking

    MONITORING & OBSERVABILITY:
    ───────────────────────────
    Logged events (stdout):
    ├─ 🎯 Session Start: {session_id} ← Connection established
    ├─ 📨 Message #1: {session_id}     ← Each user message
    ├─ 📤 Response #1: 123 chars       ← Each response
    ├─ 🏁 Orchestration complete      ← When done
    ├─ 🔌 Client disconnected         ← Client closed
    └─ ✅ Session End: {session_id}    ← Cleanup finished
           (duration: 45.2s)           ← Time on platform

    Design: Coordinator pattern - delegates specific concerns to helper functions
    rather than implementing them directly.
    
    Single Responsibility: Manage WebSocket lifecycle + error recovery
    
    Args:
        websocket: FastAPI WebSocket connection object
        session_id: Unique session identifier (from request path parameter)
        template_env: Jinja2 environment (from FastAPI dependency)
        openai_client: OpenAI client (from FastAPI dependency)
        rpc: RPC service callable (from FastAPI dependency)
        
    Returns:
        None (runs until connection closes or orchestration completes)
        
    Flow:
        1. Accept WebSocket connection
        2. Send welcome message
        3. Initialize session in Redis
        4. Run message processing loop
        5. Handle cleanup on exit (always)
        
    Error Handling:
        - WebSocketDisconnect: Client closed connection (expected)
        - Other exceptions: Logged as errors, cleanup still happens
        
    Example:
        Called automatically by FastAPI when route receives WebSocket request:
        @app.websocket("/ws/conversation-chat/{session_id}")
        async def chat_endpoint(ws, session_id):
            await websocket_chat_handler(ws, session_id, env, client, rpc)
    """
    logger.info(f"🎯 Session Start: {session_id}")
    session_start_time = datetime.utcnow()
    
    # Phase 1: Connection Setup
    await websocket.accept()
    await send_welcome_message(websocket, session_id)
    await initialize_session(session_id)

    try:
        # Phase 2: Message Processing Loop
        await _message_loop(
            websocket,
            session_id,
            template_env,
            openai_client,
            rpc
        )
        
    except WebSocketDisconnect:
        logger.info(f"🔌 Client disconnected: {session_id}")
    except KeyboardInterrupt:
        logger.info(f"⏹️  Interrupted: {session_id}")
    except Exception as e:
        logger.error(f"❌ Handler error: {e}", exc_info=True)
        
    finally:
        # Phase 3: Cleanup (always runs)
        duration = (datetime.utcnow() - session_start_time).total_seconds()
        logger.info(f"✅ Session End: {session_id} (duration: {duration:.1f}s)")
        
        await cleanup_session(session_id)
        try:
            await websocket.close()
        except Exception as e:
            logger.debug(f"⚠️  WebSocket close error: {e}")


async def _message_loop(
    websocket: WebSocket,
    session_id: str,
    template_env,
    openai_client,
    rpc
) -> None:
    """Message receiving and processing loop.
    
    Single Responsibility: Continuously receive messages and delegate processing.
    Handles the core event loop of the WebSocket conversation.
    
    ┌──────────────────────────────────────────────────────────────────┐
    │ MESSAGE LOOP CORE EVENT LOOP & ITERATION LOGIC                   │
    └──────────────────────────────────────────────────────────────────┘

    INFINITE LOOP STRUCTURE:
    ──────────────────────
    
    while True:  ← Repeats until one of 3 exit conditions
        │
        ├─ Condition 1: orchestration_complete = True
        │  └─ Break loop, return from function
        │
        ├─ Condition 2: Client closes connection
        │  └─ WebSocketDisconnect exception
        │  └─ Break loop, propagate exception
        │
        └─ Condition 3: Unrecoverable error
           └─ General exception caught
           └─ Send error, stay in loop (resilient)

    ITERATION FLOW:
    ───────────────

    [ITERATION N] message_count += 1
         │
         ▼
    ┌──────────────────────────┐
    │ STEP 1: RECEIVE MESSAGE  │
    ├──────────────────────────┤
    │ await websocket.         │
    │   receive_text()         │
    │                          │
    │ Blocks until:            │
    │ • Client sends text data │
    │ • Timeout (30s)          │
    │ • Client closes (raises) │
    │                          │
    │ Returns: Raw JSON string │
    │ Example: "{"message":    │
    │          "Book a ..."}   │
    └──────────────────────────┘
         │
         ├─ Exception: WebSocketDisconnect
         │  └─ Client closed connection
         │  └─ Jump to exception handler
         │  └─ Break loop
         │
         └─► Continue normal flow
              │
              ▼
    ┌──────────────────────────┐
    │ STEP 2: PARSE & VALIDATE │
    ├──────────────────────────┤
    │ parse_message(raw_data)  │
    │                          │
    │ Validates:               │
    │ ├─ Valid JSON?           │
    │ ├─ Has "message" field?  │
    │ ├─ Non-empty?            │
    │                          │
    │ Returns: (text, success) │
    │ Examples:                │
    │ ├─ Valid: ("Book NYC to  │
    │ │          LAX", True)   │
    │ ├─ Invalid: (None, False)│
    └──────────────────────────┘
         │
         ├─ parse_ok = False
         │  ├─ send_error(ws, template.INVALID)
         │  ├─ logger.warning(...)
         │  └─ continue → Next iteration
         │     (stay in loop, wait for valid msg)
         │
         └─ parse_ok = True
              │
              ▼
    ┌──────────────────────────┐
    │ STEP 3: PROCESS MESSAGE  │
    ├──────────────────────────┤
    │ process_user_message(    │
    │   session_id,            │
    │   message_text,          │
    │   template_env,          │
    │   openai_client,         │
    │   rpc                    │
    │ )                        │
    │                          │
    │ Full pipeline:           │
    │ ├─ Save to Redis         │
    │ ├─ LLM orchestration     │
    │ ├─ RPC execution (maybe) │
    │ └─ Format response       │
    │                          │
    │ Returns:                 │
    │ (response_msg, complete) │
    └──────────────────────────┘
         │
         ├─ Exception: Any type
         │  ├─ Log as ERROR
         │  ├─ Call handle_websocket_error()
         │  ├─ continue → Next iteration
         │  └─ (resilient: stay in loop)
         │
         └─► No exception, continue
              │
              ▼
    ┌──────────────────────────┐
    │ STEP 4: SEND RESPONSE    │
    ├──────────────────────────┤
    │ if response_message:     │
    │   └─ send_message(...)   │
    │      └─ Send WebSocket   │
    │         JSON response    │
    │      └─ add_to_history() │
    │         └─ Save to Redis │
    │                          │
    │ Log: "📤 Response #N:    │
    │      123 chars"          │
    │                          │
    │ else:                    │
    │   └─ logger.warning(     │
    │      "No response")      │
    └──────────────────────────┘
         │
         ▼
    ┌──────────────────────────┐
    │ STEP 5: CHECK COMPLETION │
    ├──────────────────────────┤
    │ if orchestration_        │
    │    complete:             │
    │                          │
    │  ├─ Log: "🏁 Complete    │
    │  │  after N messages"    │
    │  │                       │
    │  ├─ handle_chat_         │
    │  │  completion()         │
    │  │  └─ Send final msg    │
    │  │  └─ Set final=True    │
    │  │                       │
    │  └─ break ← EXIT LOOP    │
    │     └─ Return from       │
    │        _message_loop()   │
    │     └─ Handler cleanup:  │
    │        websocket.close() │
    │     └─ Redis cleanup:    │
    │        cleanup_session() │
    │                          │
    │ else:                    │
    │   └─ continue ← NEXT     │
    │      iteration           │
    │      Wait for next user  │
    │      message             │
    └──────────────────────────┘

    EXAMPLE CONVERSATION SEQUENCE:
    ──────────────────────────────

    Iteration 1: User: "Book me a flight"
    ├─ receive_text() → "{"message":"Book me..."}"
    ├─ parse_message() → ("Book me a flight", True)
    ├─ process_user_message() → ("Where from?", False)
    ├─ send_message(ws, "Where from?", sid)
    ├─ add_assistant_message(sid, "Where from?")
    └─ Check complete? → No, continue

    Iteration 2: User: "From NYC"
    ├─ receive_text() → "{"message":"From NYC"}"
    ├─ parse_message() → ("From NYC", True)
    ├─ process_user_message() → ("Where to?", False)
    ├─ send_message(ws, "Where to?", sid)
    ├─ add_assistant_message(sid, "Where to?")
    └─ Check complete? → No, continue

    Iteration 3: User: "To LAX"
    ├─ receive_text() → "{"message":"To LAX"}"
    ├─ parse_message() → ("To LAX", True)
    ├─ process_user_message() → ("When?", False)
    ├─ send_message(ws, "When?", sid)
    ├─ add_assistant_message(sid, "When?")
    └─ Check complete? → No, continue

    Iteration 4: User: "March 15"
    ├─ receive_text() → "{"message":"March 15"}"
    ├─ parse_message() → ("March 15", True)
    ├─ process_user_message()
    │  ├─ All data collected!
    │  ├─ RPC execution
    │  ├─ Response: ("Booking confirmed!", True)
    ├─ send_message(ws, "Booking confirmed!", sid)
    ├─ add_assistant_message(sid, "Booking confirmed!")
    └─ Check complete? → Yes, BREAK

    [Exit loop, cleanup, close connection]

    ERROR RESILIENCE:
    ─────────────────
    
    JSON Errors:
    ├─ send_error(ws, "Invalid JSON")
    ├─ Log: WARNING
    └─ continue → Stay in loop

    Parse Errors:
    ├─ send_error(ws, "Invalid format")
    ├─ Log: WARNING
    └─ continue → Stay in loop

    Processing Errors:
    ├─ send_error(ws, "Processing error")
    ├─ Log: ERROR (with stack trace)
    └─ continue → Stay in loop

    Disconnect:
    ├─ Log: INFO
    └─ break → Exit loop (natural)

    PERFORMANCE CHARACTERISTICS:
    ───────────────────────────
    • Non-blocking: await on network I/O
    • Memory efficient: Single message processed at a time
    • CPU efficient: LLM calls offloaded to OpenAI
    • Network efficient: Batches history in single prompt
    • Throughput: 1000s of messages/sec possible
    • Latency: 200-500ms per turn (mostly LLM time)

    Flow for each iteration:
    1. Receive text from WebSocket (blocks until data arrives)
    2. Parse and validate message format
    3. Process through orchestration pipeline
    4. Send response back
    5. Check if conversation should end
    6. Continue or break loop
    
    Args:
        websocket: Active WebSocket connection
        session_id: Session identifier
        template_env: Jinja2 environment
        openai_client: OpenAI client
        rpc: RPC service callable
        
    Returns:
        None (when conversation ends or connection closes)
        
    Error Handling:
        - JSON errors: Send error response, continue looping
        - Disconnect: Break loop gracefully
        - Message errors: Send error response, continue looping
        
    Example:
        while True:
            msg = await ws.receive_text()
            # Process, send response, maybe break
    """
    message_count = 0
    
    while True:
        try:
            # Step 1: Receive message from client
            data = await websocket.receive_text()
            message_count += 1
            logger.info(f"📥 Message #{message_count}: {session_id}")
            
            # Step 2: Parse and validate
            message_text, parse_ok = parse_message(data)
            if not parse_ok:
                await send_error(websocket, MessageTemplates.INVALID_FORMAT)
                continue

            # Step 3: Process through pipeline (pass websocket for intermediate messages)
            response_message, orchestration_complete = await process_user_message(
                session_id,
                message_text,
                template_env,
                openai_client,
                rpc,
                websocket=websocket
            )

            # Step 4: Send response
            if response_message:
                # Mark final RPC result as final if orchestration is complete
                await send_message(websocket, response_message, session_id, final=orchestration_complete)
                await add_assistant_message(session_id, response_message)
                logger.info(f"📤 Response #{message_count}: {len(response_message)} chars")
            else:
                logger.warning(f"⚠️  No response for message #{message_count}")
                fallback_msg = "I'm sorry, I couldn't process your request right now. The AI service may be temporarily unavailable. Please try again in a moment."
                await send_message(websocket, fallback_msg, session_id)

            # Step 5: Check completion
            if orchestration_complete:
                logger.info(f"🏁 Orchestration complete after {message_count} messages")
                await handle_chat_completion(websocket, session_id)
                break

        except json.JSONDecodeError as e:
            await handle_websocket_error(websocket, "json", e)
            
        except WebSocketDisconnect:
            logger.info(f"🔌 Client closed after {message_count} messages")
            await handle_websocket_error(websocket, "disconnect", None)
            break
            
        except Exception as e:
            logger.error(f"❌ Message #{message_count} error: {e}", exc_info=True)
            await handle_websocket_error(websocket, "message", e)
