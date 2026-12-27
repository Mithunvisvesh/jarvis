import time
import threading
import logging
from typing import Dict, Any, List, Callable
from pydantic import BaseModel, Field

# Setup module-level logger
logger = logging.getLogger(__name__)

class EventPayload(BaseModel):
    request_id: str
    workflow_id: str
    timestamp: float = Field(default_factory=time.time)
    data: Dict[str, Any] = Field(default_factory=dict)

class AgentEvent(BaseModel):
    event_type: str  # THINKING, ROUTING, INTENT_DETECTED, TOOL_START, TOOL_COMPLETE, etc.
    sender: str      # orchestrator, ui_agent, memory_agent, reminder_agent, etc.
    payload: EventPayload

class EventBus:
    """A strongly-typed in-memory event bus for Agent-to-Agent collaboration via synchronous pub/sub dispatch."""
    def __init__(self):
        self._subscribers: Dict[str, List[Callable[[AgentEvent], None]]] = {}
        self._lock = threading.Lock()

    def subscribe(self, event_type: str, callback: Callable[[AgentEvent], None]):
        with self._lock:
            if event_type not in self._subscribers:
                self._subscribers[event_type] = []
            self._subscribers[event_type].append(callback)

    def unsubscribe(self, event_type: str, callback: Callable[[AgentEvent], None]):
        with self._lock:
            if event_type in self._subscribers and callback in self._subscribers[event_type]:
                self._subscribers[event_type].remove(callback)

    def publish(self, event: AgentEvent):
        # Validate event payload using Pydantic
        # If payload is valid, dispatch to subscribers
        event_type = event.event_type
        
        # Copy callbacks under lock to prevent iteration mutation during thread execution
        with self._lock:
            callbacks = self._subscribers.get(event_type, []) + self._subscribers.get("*", [])  # "*" gets every event
            
        for callback in callbacks:
            try:
                callback(event)
            except Exception as e:
                logger.error(f"Error in subscriber callback: {e}")

    def stats(self) -> Dict[str, int]:
        """Returns the number of active subscribers per event type."""
        with self._lock:
            return {et: len(callbacks) for et, callbacks in self._subscribers.items()}

# Global event bus instance for the application
global_event_bus = EventBus()
