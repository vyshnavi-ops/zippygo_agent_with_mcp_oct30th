# ============================================================================
# IMPORTS
# ============================================================================
import os
import logging
from datetime import date
from pathlib import Path
from datetime import datetime, timedelta
from dotenv import load_dotenv

from livekit.agents import (
    Agent,
    AgentSession,
    JobContext,
    JobProcess,
    WorkerOptions,
    cli,
    RoomInputOptions,
    RoomOutputOptions,
)
from livekit.agents import mcp
from livekit.agents.llm.mcp import MCPServerHTTP
from livekit.plugins import silero, openai, turn_detector
from livekit.plugins import noise_cancellation
import httpx

# ============================================================================
# LOGGING
# ============================================================================
logger = logging.getLogger("flight-booking-agent")
logging.basicConfig(
    level=os.environ.get("LOG_LEVEL", "INFO"),
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)

# ============================================================================
# ENV
# ============================================================================
load_dotenv()
mcp_url = os.environ.get("MCP_BASE_URL","https://flights-mcp.zippygo.ai/mcp")
# ============================================================================
# INSTRUCTIONS (NMI-only payment, natural dates, one-by-one)
# ============================================================================
def build_instructions() -> str:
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



# ============================================================================
# PREWARM FUNCTION
# ============================================================================
def prewarm(proc: JobProcess):
    """
    Prewarm VAD and turn detection models at worker startup to eliminate cold start.
    
    Note: EnglishModel turn detection works perfectly in Linux/ECS environments.
    Only has IPC issues on Windows development machines.
    """
    logger.info("🔥 Prewarming models at worker startup...")
    try:
        # Load VAD model with optimized settings for faster turn detection
        vad = silero.VAD.load(
            min_speech_duration=0.1,
            min_silence_duration=0.3,  # Reduced from 0.5 for faster turn detection
            prefix_padding_duration=0.1,
            activation_threshold=0.3,
            sample_rate=16000
        )
        
        # Use None for turn detection to avoid Windows issues
        turn_detection = None
        
        # Store models in process userdata for reuse across all jobs
        proc.userdata["vad"] = vad
        proc.userdata["turn_detection"] = turn_detection
        proc.userdata["models_prewarmed"] = True
        
        logger.info("✅ VAD model prewarmed successfully")
        logger.info("✅ Turn detection disabled for Windows compatibility")
        logger.info("✅ Ready for instant connections with VAD-only detection")
    except Exception as e:
        logger.error(f"❌ Model prewarm failed: {e}")
        proc.userdata["models_prewarmed"] = False


# ============================================================================
# AGENT
# ============================================================================
class FlightBookingAgent(Agent):
    """
    Flight Booking Voice Assistant (updated)
    - Natural dates, one-by-one collection, masking, validation
    - NMI-only payment path via MCP tools
    - Designed for barge-in and per-participant state
    """

    def __init__(self) -> None:
        super().__init__(instructions=build_instructions())

    async def on_enter(self):
        """
        Called automatically when agent joins the session.
        This is the perfect place to send an initial greeting to the user.
        """
        logger.info("🎤 Agent entered conversation - ready to assist")
        
        # Send greeting directly to user via TTS (no LLM call needed)
        await self.session.say("Hey! I'm Zippy, your flight booking assistant. Where do you want to fly today?")


# ============================================================================
# ENTRYPOINT
# ============================================================================
async def entrypoint(ctx: JobContext):
    """
    Configure and start the updated flight booking voice agent with:
    - Tuned VAD for faster turn-taking
    - Optional streaming STT
    - Barge-in (stop TTS on user speech)
    - Per-participant state scoping
    """
    logger.info("=" * 60)
    logger.info("Initializing Flight Booking Agent (Updated, NMI-only payments)")
    logger.info(f"Attempting MCP: {mcp_url}")
    logger.info("=" * 60)

    # Connectivity probe using /health endpoint (non-fatal)
    # Note: /mcp endpoint only accepts POST with JSON-RPC, not GET
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            health_url =  mcp_url.replace("/mcp", "/health")
            probe = await client.get(health_url)
            if probe.status_code == 200:
                logger.info(f"✓ MCP server healthy at {health_url}")
            else:
                logger.warning(f"⚠ Health check returned HTTP {probe.status_code}")
    except Exception as e:
        logger.warning(f"⚠ Health probe failed: {e}")

    # Get OpenAI API key from environment
    openai_key = os.getenv("OPENAI_API_KEY")
    if not openai_key:
        raise ValueError("OPENAI_API_KEY environment variable is required")
    
    # Try to get prewarmed models from worker process, or create new ones as fallback
    try:
        if hasattr(ctx, 'proc') and ctx.proc.userdata.get("models_prewarmed"):
            vad = ctx.proc.userdata.get("vad")
            turn_detection = ctx.proc.userdata.get("turn_detection")
            logger.info("✅ Using prewarmed models from worker process (instant startup)")
        else:
            # Fallback: Create models if prewarm didn't run
            logger.info("⚠ Prewarmed models not found, creating new instances (slower startup)")
            vad = silero.VAD.load(
                min_speech_duration=0.1,
                min_silence_duration=0.5,  # Reduced from 0.5 for faster turn detection
                prefix_padding_duration=0.1,
                activation_threshold=0.5,
                sample_rate=16000
            )
            turn_detection = turn_detector.EnglishModel()
            logger.info("✓ VAD and turn detection models configured")
    except Exception as e:
        logger.error(f"❌ Model initialization error: {e}")
        raise
    
    # VAD-only detection for Windows compatibility
    logger.info("✓ Using VAD-only detection for reliable Windows operation")

    # STT: Speech-to-Text using OpenAI Whisper with streaming enabled
    stt = openai.STT(
        model="gpt-4o-mini-transcribe",  # Faster streaming model
        language="en",
          # Enable streaming for faster processing
        api_key=openai_key,
        prompt=(
            "Transcribe flight booking conversation in English. "
            "Context: airports, dates, passenger names, card numbers, seat numbers."
        )
    )
    logger.info("✓ STT configured with streaming enabled")

    # LLM and TTS with optimized settings
    llm = openai.LLM(
        model="gpt-4o-mini", 
        temperature=0.5,  # Slightly higher for more natural responses
        api_key=openai_key
    )
    tts = openai.TTS(
        model="tts-1",  # Faster than tts-1-hd
        voice="alloy",  # Fast, natural voice
        speed=1.1,  # 18% faster speech for improved response time
        api_key=openai_key
    )
    logger.info("✓ LLM and TTS configured for speed")

    # MCP server with Streamable-HTTP transport
    # URL ending with /mcp automatically triggers streamable_http transport
    # Headers are required for Streamable-HTTP contract


    # Session configuration with MCP server and OPTIMIZED settings
    # VAD-only detection for Windows compatibility
    session = AgentSession(
        vad=vad,
        stt=stt,
        llm=llm,
        tts=tts,
        turn_detection=turn_detection,  # None for Windows compatibility
        # SPEED OPTIMIZATIONS
        preemptive_generation=True,  # Start thinking while user talks
        # INTERRUPTION HANDLING
        allow_interruptions=True,  # Enable barge-in (user can interrupt agent)
        resume_false_interruption=True,  # Resume if interrupted by noise
        false_interruption_timeout=1.0,  # Detect false interruptions within 1 second
        # USER INACTIVITY DETECTION
        user_away_timeout=10.0,  # Trigger after 10 seconds of silence
        # MCP TOOLS
        mcp_servers=[
            mcp.MCPServerHTTP(url=mcp_url, timeout=30, client_session_timeout_seconds=30)
        ],
    )

    logger.info("✓ Agent session configured (VAD, no turn detection, STT, LLM, TTS, MCP)")

    # ============================================================================
    # USER INACTIVITY HANDLER
    # ============================================================================
    def on_user_state_changed(event):
        """
        Called when user state changes between: speaking, listening, away
        
        This handler is triggered when:
        - User starts speaking: old_state='listening' → new_state='speaking'
        - User stops speaking: old_state='speaking' → new_state='listening'
        - User silent 10s: old_state='listening' → new_state='away'
        - User resumes: old_state='away' → new_state='speaking'
        """
        import asyncio
        
        async def handle_state_change():
            logger.info(f"👤 User state transition: {event.old_state} → {event.new_state}")
            
            if event.new_state == "away":
                # User has been silent for the configured timeout (10 seconds)
                logger.warning("⏰ User away detected - 10 seconds of silence")
                
                try:
                    # Send a prompt to re-engage the user
                    await session.say(
                        "I'm still here! Let me know when you're ready to continue.",
                        allow_interruptions=True  # Allow user to interrupt the prompt
                    )
                    logger.info("✓ Inactivity prompt sent")
                except Exception as e:
                    logger.error(f"❌ Failed to send inactivity prompt: {e}")
            
            elif event.new_state == "speaking" and event.old_state == "away":
                # User resumed speaking after being away
                logger.info("✅ User resumed - back from away state")
        
        # Create async task for the handler
        asyncio.create_task(handle_state_change())

    # Register the event handler
    session.on("user_state_changed", on_user_state_changed)
    logger.info("✓ User inactivity detection configured (10 second timeout)")
    # ============================================================================

    try:
        await session.start(
            agent=FlightBookingAgent(), 
            room=ctx.room,
            room_input_options=RoomInputOptions(
                noise_cancellation=noise_cancellation.BVC(),
            ),
            room_output_options=RoomOutputOptions(
                transcription_enabled=True
            )
        )
        logger.info("✓ Agent started with Krisp BVC noise cancellation and inactivity detection")
    except Exception as e:
        logger.error(f"✗ Failed to start agent: {e}", exc_info=True)
        raise


# ============================================================================
# MAIN
# ============================================================================
if __name__ == "__main__":
    cli.run_app(WorkerOptions(
        entrypoint_fnc=entrypoint,
        prewarm_fnc=prewarm  # ← Prewarm VAD at worker startup for instant connections
    ))