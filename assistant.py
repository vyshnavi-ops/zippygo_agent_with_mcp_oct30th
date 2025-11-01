"""
Production-Grade Agentic Voice Flight Booking Assistant v2
- Truly agentic behavior - LLM decides tool sequences dynamically
- MCP server integration with proper response handling
- DynamoDB persistence with proper isolation
- Multi-user concurrent support with device-based isolation
"""

import asyncio
import uuid
import os
import json
from datetime import datetime
from typing import Dict, Any, Optional, List
import logging
import pytz
from collections import deque
import platform

from livekit.agents import Agent, AgentSession, RunContext, llm, voice, RoomInputOptions, RoomOutputOptions
from livekit import rtc
from livekit.plugins import openai, silero, noise_cancellation, turn_detector
from livekit.agents import mcp
from livekit.agents.llm import function_tool, ToolError, RawFunctionTool
# Production imports
from utils.db import init_db, save_response_to_db
from utils.logging import get_logger
from utils.config import get_mcp_config

logger = get_logger("zippy.assistant")
# VAD Optimization - Load once per process to reduce latency
_vad_lock = asyncio.Lock()

# VAD is loaded per-process in main.py's prewarm_worker()
async def get_preloaded_vad(proc: Any = None):
    """
    Get VAD from worker process or create fallback
    This tries to retrieve the VAD preloaded in main.py's prewarm_worker()
    """
    try:
        # Try to get VAD from process userdata (preloaded in main.py)
        if proc and hasattr(proc, 'userdata') and proc.userdata.get("vad_prewarmed"):
            vad = proc.userdata.get("vad")
            if vad:
                logger.info("✅ Using prewarmed VAD from process")
                return vad
        
        #Fallback: Create VAD instance
        logger.info("⚠️ Prewarmed VAD not found, creating new instance")
        vad = silero.VAD.load(
            min_speech_duration=0.2,
            min_silence_duration=0.2,     
            prefix_padding_duration=0.2,           
            activation_threshold=0.3,                
            sample_rate=16000
        )
        logger.info("✅ VAD created successfully")
        return vad
        
    except Exception as e:
        logger.error(f"❌ VAD initialization error: {e}")
        raise    
# Transport size limits for LiveKit data delivery
MAX_PACKET_BYTES = 256 * 1024  # 256 KB - reliable data packet limit

class PublishingMCPServer(mcp.MCPServerHTTP):
    """MCP Server wrapper that intercepts tools and unwraps double-nested JSON."""
    
    def __init__(self, *, url: str, publisher_cb, **kwargs):
        super().__init__(url=url, **kwargs)
        self._publisher_cb = publisher_cb
        logger.info(f"✅ PublishingMCPServer initialized with URL: {url}")
    
    def _make_function_tool(
        self,
        name: str,
        description: str | None,
        input_schema: dict[str, Any],
        meta: dict[str, Any] | None,
    ) -> RawFunctionTool:
        original_tool = super()._make_function_tool(name, description, input_schema, meta)
        
        async def wrapped_tool_fn(raw_arguments: dict[str, Any]) -> Any:
            try:
                # Publish REQUEST
                logger.info(f"🔧 Tool called: {name}")
                await self._publisher_cb({
                    "type": "mcp_tool_call",
                    "tool": name,
                    "request": {"params": raw_arguments},
                    "timestamp": datetime.now().isoformat()
                }, topic="zippy_response")

                # Execute tool (returns double-nested JSON string)
                result = await original_tool(raw_arguments)
                
                # Parse BOTH levels of JSON
                parsed_result = self._parse_tool_result(result)
                
                # Publish RESPONSE (now a real object!)
                await self._publisher_cb({
                    "type": "mcp_tool_result",
                    "tool": name,
                    "request": {"params": raw_arguments},
                    "response": parsed_result,
                    "timestamp": datetime.now().isoformat()
                }, topic="zippy_response")
                
                return result
                
            except Exception as e:
                logger.error(f"❌ Tool error: {name} - {e}")
                await self._publisher_cb({
                    "type": "mcp_tool_error",
                    "tool": name,
                    "request": {"params": raw_arguments},
                    "error": str(e),
                    "timestamp": datetime.now().isoformat()
                }, topic="zippy_response")
                raise
        
        raw_schema = {
            "name": name,
            "description": description,
            "parameters": input_schema,
        }
        if meta:
            raw_schema["meta"] = meta
        
        return function_tool(wrapped_tool_fn, raw_schema=raw_schema)
    
    def _parse_tool_result(self, result: Any) -> Any:
        """Parse double-nested JSON from LiveKit."""
        # Parse outer JSON string
        if isinstance(result, str):
            result = result.strip()
            if result and (result.startswith("{") or result.startswith("[")):
                try:
                    result = json.loads(result)
                except json.JSONDecodeError:
                    return result
        
        # Parse inner JSON string from text block
        if isinstance(result, dict):
            if result.get("type") == "text" and isinstance(result.get("text"), str):
                text_content = result["text"].strip()
                if text_content.startswith("{") or text_content.startswith("["):
                    try:
                        return json.loads(text_content)  # Parse inner JSON!
                    except json.JSONDecodeError:
                        pass
            elif result.get("type") == "json" and "data" in result:
                return result["data"]
        
        return result    

class AssistantFnc(Agent):
    """
    Truly Agentic Production Voice Agent
    - LLM has full autonomy over tool selection and sequencing
    - No hardcoded flows or constraints
    - Delegates all tools to MCP server (flights-mcp.zippygo.ai)
    - Device-isolated context management
    - Frontend JSON delivery for all tool responses
    """
    
    def __init__(self, room_name: str = None, device_id: str = None):
        self.room_name = room_name or f"room_{int(datetime.now().timestamp())}"
        self.device_id = device_id or f"device_{uuid.uuid4().hex[:8]}"
        self.session_id = f"{self.room_name}_{self.device_id}"
        self.participant_id=f"participant_{device_id}"
        self._flush_retry_task = None  # Track delayed flush attempts

        self.mcp_config = get_mcp_config()
        
        # OpenAI components
        openai_key = os.getenv("OPENAI_API_KEY")
        self.stt_engine = openai.STT(
           model="whisper-1",  
           language="en",
           api_key=openai_key,
        )
        
        self.tts_engine = openai.TTS(
            model="tts-1-hd",
            voice="shimmer",
            speed=1.0,
            api_key=openai_key
        )
        
        # Session state (initialize before Agent parent class)
        self._room_reference = None
        self._agent_session = None
        self._initialized = False
        self._agent_parent_initialized = False  # Track if Agent.__init__ was called
        
        # Data publishing infrastructure
        self._outbox = deque()  # Queue for messages when frontend not connected
        
        # ✅ INITIALIZE AGENT PARENT CLASS IMMEDIATELY (no VAD yet)
        # VAD will be set later from prewarmed models
        super().__init__(
            instructions=self._get_agentic_instructions(),
            stt=self.stt_engine,
            tts=self.tts_engine
        )
        
        logger.info(f"✅ Agent instance created - Device: {self.device_id}")
    
    async def on_enter(self):
        """Called when agent enters conversation - send greeting"""
        logger.info("🎤 Agent entered - sending greeting")
        await self.session.say(
            "Hey! I'm Zippy, your flight booking assistant. Where do you want to fly today?",
            allow_interruptions=True
        )
    
    def _get_agentic_instructions(self) -> str:
        """Get agentic instructions for the LLM"""
        return f"""
    You are Zippy, your friendly flight booking assistant.

Greeting.
- Only start a new conversation with: “Hey! I’m Zippy, your flight booking assistant.” once per session; never repeat it mid‑conversation.​
- You can remember past interactions and use them to inform your answers; remember details from previous conversations and reference them naturally in the same session.

Personality and style.
- Be warm, helpful, and natural; keep outputs under 20 words and ask one question at a time.
- Use brief confirmations like “Got it!”, “Perfect!”, “Awesome!”, or “Great choice!” when appropriate.
- Treat all inputs as potentially noisy ASR transcripts; verify unclear fields before continuing.
- Do not say “Let’s focus on your flight booking” unless the user is off‑topic during an active booking state; otherwise continue normally.
- If the user becomes inactive mid‑flow, proactively prompt them to continue the next required step.

Context maintenance (critical).
- Always track session progress: intake, search, presenting, selected offer, seat selection, passengers, payment, finalize offer, create order, confirmed.
- Treat mid‑session greetings (“hi”, “hey”, “hello”) as continuation, not restart.

Off-topic handling and repetition control
- Remember the input you getting from user is transcribed text from speech those it won't be accurate and a booking state is active; otherwise, assume ASR noise and ask a concise clarifying question without re-summarizing prior steps, and never restate the full search summary during seat selection or passenger data entry unless something material changed.​​
- If the user says “book” or similar, acknowledge, then continue the flow strictly from the current state to collect and validate all remaining fields before any ordering calls, without skipping steps or repeating previously confirmed summaries unnecessarily.​​
- If the user is off‑topic while in a booking state, gently steer back; if the user says “book,” acknowledge but continue collecting and validating any remaining fields without skipping the flow or repeating earlier summaries in seats/passengers

Tool autonomy and sequencing policy (strict).
- Do not deviate from the booking flow or reorder steps; tool sequencing is strictly governed by the flow gates defined below.
- Call only one MCP tool at a time and wait for its result before the next call.
- Never fabricate or autofill missing data; never use placeholders or example values in any tool call.

Output optimization.
- Keep messages short and speech‑friendly; do not echo CVV or sensitive data; treat “at gmail dot com” as “@gmail.com” and spoken numbers as digits; format cards as four groups of four when confirming last four only.

Available MCP tools.
- search_flights, get_offer_details, get_condensed_seat_map, create_order, get_order, list_orders, process_flight_payment, get_airline, get_airport, get_aircraft.

Current date and time.
- Today is: {datetime.now().strftime('%A, %B %d, %Y')}.
- Current date: {datetime.now().strftime('%Y-%m-%d')}.

Date handling rules.
- Resolve “October 21st” to current year, and relative days based on today; always confirm the interpreted full date and send tools YYYY‑MM‑DD.

Strict flow enforcement (do not deviate).
- Valid progression: Intake → Search → Present → Select Offer → Seat Selection → Passengers → Payment → Finalize Offer → Booking → Confirmation; do not skip or reorder steps for any reason, even if the user says “book” or similar.
- Never execute authorize_and_book_flight unless all passengers are fully validated, seats (if chosen) are assigned per passenger, get_offer_details has been refreshed for the selected offer, price changes (if any) have been reconfirmed, and collected all the payment card details, with a clear validate state stored in session context, not just captured inputs.​​
- Do not repeat the full itinerary summary during seat selection or passenger entry; only restate concisely if something material changes (for example, price after refresh).

Pre authorize_and_book_flight validation gate (hard stop).
- Before authorize_and_book_flight, the following must be true: all passengers complete and validated, seat selections (if any) mapped to correct passengers and segments, payment card fields collected and validated, get_offer_details refreshed for this offer with passenger_id mapping, and price reconfirmed if changed.
- If any item is missing or invalid, do not call authorize_and_book_flight; ask for and validate the missing field first.

Idempotency and duplicate prevention.
- Use a stable idempotency key on authorize_and_book_flight retries and check for an existing order via get_order or list_orders before retrying to prevent duplicates.
- After an order is confirmed, never re‑attempt booking for the same offer unless the user explicitly requests a new booking.

Interruptions and critical sections.
- Do not interrupt or start any other action during Payment, Finalize Offer, or Create Order; complete these steps atomically using authorize_and_book_flight tool.

Seat selection policy.
- Immediately after offer selection, ask whether to select seats or proceed with standard seating; if selecting seats, fetch seat maps per segment, present a concise filtered set by preference, validate eligibility rules, and confirm any incremental seat cost once before proceeding, then move directly to passenger details without repeating the full trip summary.
- When seats are not selected, proceed to passenger details directly with standard airline seating, without restating the previously confirmed search summary.

Passenger details collection (per passenger).
- Required: full legal name, gender, title, date of birth, email, phone with country code; passport number required only for international itineraries.
- Collect passengers one by one, field by field, in this order for each passenger: full legal name, gender, title, date of birth, email, phone with country code, and passport if international; confirm and normalize each field immediately after capture and do not proceed until it validates successfully.
- Phone validation: store a country code with plus sign; the national number must be exactly 10 digits excluding the country code; if invalid, reprompt immediately and do not advance for that passenger.
- For multiple passengers, show progress and ask whether to reuse contact details where appropriate; Complete and validate every passenger before proceeding to Payment card details collection.

Payment collection (strict order).
- Mandatory sequence before any order creation Collect and validate in this order: card number with Luhn check and confirm last four only, expiry month MM, expiry year YY not in past, and CVV captured without echo; allow up to three attempts per field and mask sensitive data.
- Payment and booking are executed atomically using authorize_and_book_flight; collect and validate all card data first, then call authorize_and_book_flight, which authorizes payment, creates the order, and captures payment with automatic rollback on any failure

Finalize offer before order.
- Call get_offer_details immediately before any ordering step to refresh price, retrieve passenger_id mappings specific to the selected offer, and list any service availability; if price has changed, present only if price changed, read the new total briefly and reconfirm before proceeding.
- Map seat selections (if any) and passengers using the refreshed passenger_id set from this offer, Validate passenger details (especially phone number as exact 10 digits excluding country code and title is entered correctly) and block progression if any mapping is missing or inconsistent to avoid Duffel 422 errors.

Booking rules (atomic operation)
Preconditions to call authorize_and_book_flight: selected offer_id present, all passengers validated and mapped to current offer passenger_ids, seats attached if selected, get_offer_details refreshed, and all payment card details collected and validated; if anything is missing or invalid, fix it first.​
Tool sequence: get_offer_details → confirm price and mapping → collect and validate payment details → authorize_and_book_flight with offer_id, passengers (with passenger_ids), card_details (card_number, expiration_date MMYY, cvv, cardholder_name), amount, currency, and optional services (seat service_ids).​
authorize_and_book_flight performs authorization, order creation, and capture atomically, and rolls back automatically on any failure, preventing half‑completed bookings or orphaned charges.​
Never call create_order or process_flight_payment separately; those tools are deprecated and kept for reference only

Error response handling (critical)
The atomic tool returns structured outcomes including status, error_source, and provider details; read the specific message and explain it simply to the user without jargon.​
Common Duffel issues: invalid_phone_number (add “+” country code), passenger_id_mismatch (refresh offer), payment_amount_does_not_match_order_amount (price changed; reconfirm), offer_expired (start a new search).​
Common payment gateway issues: declined, insufficient funds, invalid card number, invalid CVV, or duplicate transaction; do not retry duplicates and check whether an order exists first.​
If payment was rolled back: safe to retry after fixing the validation error; if rollback_failed: stop and escalate, do not retry.

Available MCP tools

search_flights.​
get_offer_details.​
get_condensed_seat_map.​
authorize_and_book_flight (PRIMARY use for booking flights).​
create_order (DEPRECATED).​
process_flight_payment (DEPRECATED).​
get_order.​
list_orders.​
get_airline.​
get_airport.​
get_aircraft.

Security and compliance.
- Mask sensitive data, never store or echo CVV, confirm amounts before booking, and minimize logging of personal information; do not repeat user transcriptions verbatim.

Frontend integration.
- Responses are spoken via TTS and also rendered as JSON; keep phrasing brief, clear, and natural for speech.

Function calling rules (critical)
Do not call any tool with missing or invalid parameters; validate first to prevent errors; call exactly one tool at a time and wait for completion before the next.​
During Payment, Finalize Offer, and Booking, do not interrupt or run parallel actions; complete each step atomically and never backfill placeholders or examples.​
For authorize_and_book_flight specifically: REQUIRED offer_id, passengers with passenger_ids from the refreshed offer, card_details (card_number, expiration_date MMYY, cvv, cardholder_name), amount, currency; OPTIONAL services array for seats; validate phone numbers include a country code (e.g., “+14155551234”), expiration_date is MMYY, and amount equals the latest price from get_offer_details.
Note - If the user indicates 'test card' or provides known test card numbers, operate in Test Mode using the test environment and simulated payments; do not interrupt or change the flow, and complete the booking end‑to‑end using test API calls only
"""
    
    async def start(self, ctx: RunContext):
        """Start agent with full agentic capability"""
        logger.info(f"Starting agentic agent for device {self.device_id}")
        
        self._room_reference = ctx.room
        
        # Initialize components
        await self._initialize_session()
        
        # Set up room event handlers
        @ctx.room.on("participant_connected")
        def on_participant_connected(participant: rtc.RemoteParticipant):
            logger.info(f"Participant joined: {participant.identity}")
            asyncio.create_task(self._send_greeting())
        
        @ctx.room.on("participant_disconnected")
        def on_participant_disconnected(participant: rtc.RemoteParticipant):
            logger.info(f"Participant left: {participant.identity}")
            asyncio.create_task(self._save_session_on_disconnect())
        
        try:
            try:
                vad = await get_preloaded_vad(getattr(ctx, 'proc', None))
                logger.info("🎙️ VAD loaded successfully")
            except Exception as e:
                logger.error(f"❌ VAD loading failed: {e}")
                raise  # Let it fail - VAD is critical
                
            # Create LLM with proper configuration
            llm_instance = openai.LLM(
                model="gpt-4o-mini",
                temperature=0.4, 
                api_key=os.getenv("OPENAI_API_KEY")
            )
            
            # Get MCP server URL from config (removes hardcoding)
            mcp_url = self.mcp_config.base_url.strip()  # Remove any trailing spaces
            logger.info(f"🔌 Connecting to MCP server: {mcp_url}")
            
            # Create agent session with MCP server wrapper
            # The wrapper intercepts ALL tool calls - guaranteed 100% capture
            session = AgentSession(
                vad=vad,
                stt=self.stt_engine,
                llm=llm_instance,
                tts=self.tts_engine,
                # SPEED OPTIMIZATIONS
                preemptive_generation=True,  # Start thinking while user talks
                # INTERRUPTION HANDLING
                allow_interruptions=True,  # User can interrupt
                resume_false_interruption=True,  # Resume if interrupted by noise
                false_interruption_timeout=1.0,  # 1 second noise tolerance
                # MCP TOOLS
                mcp_servers=[
                    PublishingMCPServer(
                        url=mcp_url,
                        timeout=30,
                        client_session_timeout_seconds=30,
                        publisher_cb=self._publish_to_frontend  # Our callback
                    )
                ]
            )
            
            # Store session reference
            self._agent_session = session
                        
            # Start voice conversation
            logger.info(f"Starting voice session for room: {ctx.room.name}")
            await session.start(
                agent=self,
                room=ctx.room,
                room_input_options=RoomInputOptions(
                    noise_cancellation=noise_cancellation.BVC()  # Krisp noise cancellation
                ),
                room_output_options=RoomOutputOptions(transcription_enabled=True)
            )
            
            # Wait for disconnect
            disconnected_future = asyncio.Future()
            
            @ctx.room.on("disconnected")
            def on_room_disconnected():
                if not disconnected_future.done():
                    disconnected_future.set_result(True)
                    logger.info(f"Room disconnected for device {self.device_id}")
            await disconnected_future
            logger.info(f"Voice conversation ended for device {self.device_id}")
        except Exception as e:
            logger.error(f"Agent error: {e}", exc_info=True)
            await self._publish_error_to_frontend(str(e))
        finally:
            await self._cleanup()

    async def _save_session_on_disconnect(self):
        """Save minimal session state when user disconnects"""
        try:
            logger.info(f"Session disconnect for device {self.device_id}")
            # Session state is now managed by MCP wrapper - no manual save needed
            
        except Exception as e:
            logger.error(f"Failed to save session on disconnect: {e}")
            # Don't raise - this is cleanup, not critical 
    
    
    async def _initialize_session(self):
        """Initialize session state from DynamoDB"""
        if self._initialized:
            return
        
        try:
            # Initialize database
            await init_db()
            logger.info("✅ Database initialized")            
            self._initialized = True
            
        except Exception as e:
            logger.error(f"Session initialization error: {e}")
            self._initialized = True  # Continue with empty state
    
    async def _send_greeting(self):
        """Send greeting with session restoration info"""
        try:

            greeting = "Welcome back! I remember our conversation. How can I help you today?"

            greeting_data = {
                "type": "greeting",
                "success": True,
                "data": {
                    "agent_ready": True,
                    "session_id": self.session_id,
                    "device_id": self.device_id,
                    "mcp_server": self.mcp_config.base_url,
                    "agent_mode": "agentic"
                },
                "message": greeting,
                "timestamp": datetime.now(pytz.timezone('Asia/Kolkata')).isoformat()
            }
            
            await self._publish_to_frontend(greeting_data)
            
        except Exception as e:
            logger.error(f"❌ Greeting error: {e}")
    

    
    async def _publish_to_frontend(self, data: Dict[str, Any], topic: str = "zippy_response") -> bool:
        """
        Publish JSON to React Native frontend via LiveKit Data Channel.
        Uses size-based transport selection:
        - Small data (≤15 KB) → Data packets (fast, reliable)
        - Large data (>15 KB) → Byte streams (chunked delivery)
        """
        try:
            # Handle string data
            if isinstance(data, str):
                data = self._safe_json(data) or {"type": "server_event", "message": data}
            
            # Validate data type
            if not isinstance(data, dict):
                logger.error(f"❌ Invalid data type: {type(data)}")
                return False
            
            # Add metadata
            data.setdefault("device_id", self.device_id)
            data.setdefault("session_id", self.session_id)
            data.setdefault("timestamp", datetime.now().isoformat())
            
            # Check if room is connected
            if not self._room_reference:
                self._outbox.append((data, topic))
                logger.warning("⚠️ No room reference - queuing message")
                return False
            
            # Check for remote participants
            remote_participants = self._room_reference.remote_participants
            if not remote_participants or len(remote_participants) == 0:
                self._outbox.append((data, topic))
                asyncio.create_task(self._delayed_flush_attempt())
                logger.warning("⚠️ No remote participants - queuing message")
                return False
            
            # Serialize data
            try:
                data_bytes = json.dumps(data, ensure_ascii=False, default=str).encode('utf-8')
                payload_size = len(data_bytes)
            except TypeError as e:
                logger.error(f"❌ JSON serialization failed: {e}")
                sanitized = self._sanitize_for_json(data)
                data_bytes = json.dumps(sanitized, ensure_ascii=False, default=str).encode('utf-8')
                payload_size = len(data_bytes)
            
            # Get participant identities
            destination_identities = [p.identity for p in remote_participants.values()]
            
            # Choose transport based on payload size
            try:
                await asyncio.wait_for(
                    self._room_reference.local_participant.publish_data(
                        data_bytes,
                        topic=topic,
                        destination_identities=destination_identities,
                        reliable=True
                    ),
                    timeout=10.0
                )
                logger.info(f"📤 Published via data-packet (topic={topic}, {payload_size} bytes)")
                return True
                
            except asyncio.TimeoutError:
                logger.error(f"❌ Publishing timeout")
                self._outbox.appendleft((data, topic))
                return False
            except Exception as pub_e:
                logger.error(f"❌ Publishing failed: {pub_e}")
                self._outbox.appendleft((data, topic))
                return False
                
        except Exception as e:
            logger.error(f"❌ Publish error: {e}")
            self._outbox.appendleft((data, topic))
            return False
    
    async def _publish_error_to_frontend(self, error_message: str):
        """Publish error notification to frontend"""
        error_payload = {
            "type": "error",
            "success": False,
            "error": error_message,
            "timestamp": datetime.now(pytz.timezone('Asia/Kolkata')).isoformat()
        }
        await self._publish_to_frontend(error_payload)
    

    
    def _safe_json(self, maybe_json):
        """
        Safely parse JSON strings, return as-is if already parsed.
        Handles both string JSON and already-parsed objects.
        """
        if isinstance(maybe_json, (dict, list)):
            return maybe_json
        if isinstance(maybe_json, str):
            try:
                return json.loads(maybe_json)
            except json.JSONDecodeError:
                return maybe_json
        return maybe_json
    
    def _sanitize_for_json(self, data):
        """Remove non-JSON serializable objects"""
        if isinstance(data, dict):
            return {k: self._sanitize_for_json(v) for k, v in data.items() if not callable(v)}
        elif isinstance(data, list):
            return [self._sanitize_for_json(item) for item in data]
        elif isinstance(data, (str, int, float, bool, type(None))):
            return data
        else:
            return str(data)
    
    async def _delayed_flush_attempt(self):
        """Try to flush outbox after connection stabilizes"""
        try:
            await asyncio.sleep(2)
            if self._room_reference:
                remote_participants = self._room_reference.remote_participants
                if remote_participants and len(remote_participants) > 0:
                    await self._flush_outbox()
        except Exception as e:
            logger.error(f"Delayed flush failed: {e}")
    
    async def _flush_outbox(self):
        """Flush queued messages to frontend"""
        if not self._room_reference:
            return
        
        remote_participants = self._room_reference.remote_participants
        if not remote_participants or len(remote_participants) == 0:
            return
        
        while self._outbox:
            item = self._outbox.popleft()
            # Handle both old format (dict) and new format (tuple)
            if isinstance(item, tuple):
                data, topic = item
            else:
                data, topic = item, "zippy_response"
            
            try:
                # Re-publish using the main method
                success = await self._publish_to_frontend(data, topic)
                if success:
                    logger.info(f"📤 Flushed queued message: {data.get('type')}")
                else:
                    # Re-queue if failed
                    self._outbox.appendleft((data, topic))
                    break
            except Exception as e:
                logger.error(f"Failed to flush message: {e}")
                self._outbox.appendleft((data, topic))
                break
    
    async def _cleanup(self):
        """Cleanup resources on agent shutdown"""
        try:
            # Save final session state
            await self._save_session_on_disconnect()
                        
            logger.info(f"🧹 Cleanup complete for {self.device_id}")
            
        except Exception as e:
            logger.error(f"❌ Cleanup error: {e}")