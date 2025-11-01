import os
import asyncio
from datetime import datetime
from dotenv import load_dotenv
import logging

# LiveKit Agents Framework
from livekit.agents import (
    AutoSubscribe, JobContext, WorkerOptions, cli
)
from livekit import agents

# FastAPI for health checks
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import uvicorn
from assistant import AssistantFnc
from utils.logging import setup_logging, get_logger
from utils.db import init_db

# Load environment variables
load_dotenv()

# Setup logging
setup_logging()
logger = get_logger("zippy.main")

_GLOBAL_VAD_INSTANCE = None

def prewarm_worker(proc: agents.JobProcess):
    """Prewarm VAD model at worker startup to eliminate cold start"""
    global _GLOBAL_VAD_INSTANCE
    try:
        logger.info("🔥 Prewarming VAD model at worker startup...")
        from livekit.plugins import silero
        
        _GLOBAL_VAD_INSTANCE = silero.VAD.load(
                min_speech_duration=0.2,      # Faster detection
                min_silence_duration=0.2,     # Better turn detection  
                prefix_padding_duration=0.2,           # Capture full words
                activation_threshold=0.3,                # Higher for noise immunity
                sample_rate=16000
        )
        
        # Store in process userdata for reuse
        proc.userdata["vad"] = _GLOBAL_VAD_INSTANCE
        proc.userdata["vad_prewarmed"] = True
        
        logger.info("✅ VAD model prewarmed successfully")

    except Exception as e:
        logger.error(f"❌ VAD prewarm failed: {e}")
        # Set fallback values
        proc.userdata["vad_prewarmed"] = False

def validate_production_environment():
    """Validate all required environment variables for production deployment"""
    
    logger.info("Validating production environment configuration...")
    
    # Critical LiveKit variables
    required_livekit = [
        "LIVEKIT_URL",
        "LIVEKIT_API_KEY", 
        "LIVEKIT_API_SECRET"
    ]
    
    # OpenAI for voice processing
    required_openai = [
        "OPENAI_API_KEY"
    ]
    
    # Production APIs
    required_production = [
        "DUFFEL_API_KEY",
        "NMI_API_KEY",
        "NMI_USERNAME",
        "NMI_PASSWORD"
    ]
    
    # Database - DynamoDB configuration
    required_db = [
        "AWS_REGION",  # Required for DynamoDB access
        "AWS_ACCESS_KEY_ID",  # AWS credentials
        "AWS_SECRET_ACCESS_KEY"  # AWS credentials
    ]
    
    missing_vars = []
    
    # Check all required variables
    for var_list, category in [
        (required_livekit, "LiveKit"),
        (required_openai, "OpenAI"),
        (required_production, "Production APIs"),
        (required_db, "Database")
    ]:
        category_missing = [var for var in var_list if not os.getenv(var)]
        if category_missing:
            missing_vars.extend(category_missing)
            logger.error(f"Missing {category} variables: {', '.join(category_missing)}")
    
    if missing_vars:
        logger.error("❌ Environment validation failed!")
        logger.error("Missing required variables:")
        for var in missing_vars:
            logger.error(f"  - {var}")
        logger.error("Please check your .env file and ECS task definition")
        raise ValueError(f"Missing required environment variables: {', '.join(missing_vars)}")
    
    # Validate API key formats
    openai_key = os.getenv("OPENAI_API_KEY")
    if not openai_key.startswith("sk-"):
        logger.error("❌ OPENAI_API_KEY appears invalid (should start with 'sk-')")
        raise ValueError("Invalid OPENAI_API_KEY format")
    
    # Validate LiveKit URL format
    livekit_url = os.getenv("LIVEKIT_URL")
    if not livekit_url.startswith(("ws://", "wss://")):
        logger.error("❌ LIVEKIT_URL should start with ws:// or wss://")
        raise ValueError("Invalid LIVEKIT_URL format")
    
    logger.info("✅ All environment variables validated")
    logger.info(f"✅ LiveKit URL: {livekit_url}")
    logger.info(f"✅ OpenAI API key configured")
    logger.info(f"✅ Production APIs configured")
    logger.info(f"✅ Database configured")


def force_production_mode():
    """Force production API usage and disable any test/mock modes"""
    
    logger.info("Forcing production mode with real APIs...")
    
    # Set production environment flags
    os.environ["USE_REAL_APIS"] = "true"
    os.environ["PRODUCTION"] = "true"
    os.environ["DISABLE_MOCKS"] = "true"
    
    # Validate production API availability
    required_prod_vars = ["DUFFEL_API_KEY", "NMI_API_KEY", "NMI_USERNAME", "NMI_PASSWORD"]
    for var in required_prod_vars:
        if not os.getenv(var):
            raise ValueError(f"Production mode requires {var}")
    
    logger.info("✅ Production mode activated - all real APIs")


async def entrypoint(ctx: JobContext):
    """
    LiveKit Agents Framework entrypoint - Auto-joins rooms created by Lambda token issuer
    
    Room Pattern: device_{hash} where hash is from deviceId
    This function is called automatically when a client connects to a room.
    """
    
    room_name = ctx.room.name
    
    # Extract device ID from room name (device_b9f94140c80c -> b9f94140c80c)
    device_id = room_name.replace('device_', '') if room_name.startswith('device_') else room_name
    
    logger.info(f"🎤 V1+ Agent auto-joining room: {room_name}, device: {device_id}")
    
    try:
        # STEP 1: Connect to room with audio-only subscription
        await ctx.connect(auto_subscribe=AutoSubscribe.AUDIO_ONLY)
        logger.info(f"✅ Connected to room {room_name}")
        
        # STEP 2: Initialize database (global initialization)
        await init_db()
        logger.info("✅ Database initialized")
        
        # STEP 3: Create device-isolated agent instance
        assistant = AssistantFnc(room_name=room_name, device_id=device_id)
        logger.info(f"✅ Assistant created for device {device_id}")
        # STEP 4: Start the assistant with the connected room
        # This handles the voice pipeline, data messages, and session management
        await assistant.start(ctx)
        
        logger.info(f"✅ Agent session completed for device {device_id}")
        
    except Exception as e:
        logger.error(f"❌ Agent failed for device {device_id}: {e}")
        raise
    finally:
        logger.info(f"🔄 Agent cleanup for device {device_id}")


# FastAPI app for health checks (required for AWS ALB)
app = FastAPI(
    title="ZippyGo V1+ Voice Agent",
    description="Production voice flight booking agent with multi-room support",
    version="1.0.0"
)

# CORS middleware for cross-origin requests
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure for production as needed
    allow_credentials=True,
    allow_methods=["GET", "POST", "HEAD"],
    allow_headers=["*"],
)


@app.get("/health")
async def health_check():
    """
    Health check endpoint for AWS ALB Target Groups
    Returns detailed health status for monitoring
    """
    try:
        # Check database connectivity
        db_status = "healthy"
        try:
            await init_db()
        except Exception as e:
            db_status = f"error: {str(e)}"
            logger.warning(f"Database health check failed: {e}")
        
        # Check environment variables
        env_status = "healthy"
        try:
            validate_production_environment()
        except Exception as e:
            env_status = f"error: {str(e)}"
            logger.warning(f"Environment health check failed: {e}")
        
        # Overall health status
        overall_status = "healthy" if db_status == "healthy" and env_status == "healthy" else "degraded"
        
        health_data = {
            "status": overall_status,
            "timestamp": datetime.utcnow().isoformat(),
            "service": "zippygo-v1plus-voice-agent",
            "version": "1.0.0",
            "checks": {
                "database": db_status,
                "environment": env_status,
                "livekit_configured": bool(os.getenv("LIVEKIT_URL")),
                "openai_configured": bool(os.getenv("OPENAI_API_KEY")),
                "duffel_configured": bool(os.getenv("DUFFEL_API_KEY")),
                "nmi_configured": bool(os.getenv("NMI_API_KEY"))
            },
            "room_pattern": "device_{device_id}",
            "agent_mode": "multi_room_isolated"
        }
        
        # Return HTTP 200 for healthy, 503 for degraded (for ALB)
        status_code = 200 if overall_status == "healthy" else 503
        
        return JSONResponse(content=health_data, status_code=status_code)
        
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return JSONResponse(
            content={
                "status": "error", 
                "timestamp": datetime.utcnow().isoformat(),
                "error": str(e)
            },
            status_code=503
        )


@app.get("/health/ready")
async def readiness_check():
    """
    Kubernetes-style readiness check
    Used by ECS/Fargate to determine if container is ready to receive traffic
    """
    try:
        # Quick validation of critical dependencies
        if not all([
            os.getenv("LIVEKIT_URL"),
            os.getenv("LIVEKIT_API_KEY"), 
            os.getenv("LIVEKIT_API_SECRET"),
            os.getenv("OPENAI_API_KEY")
        ]):
            raise ValueError("Critical environment variables missing")
        
        return {
            "ready": True,
            "timestamp": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Readiness check failed: {e}")
        return JSONResponse(
            content={
                "ready": False,
                "error": str(e),
                "timestamp": datetime.utcnow().isoformat()
            },
            status_code=503
        )


@app.get("/health/live")  
async def liveness_check():
    """
    Kubernetes-style liveness check
    Used by ECS/Fargate to determine if container should be restarted
    """
    return {
        "alive": True,
        "timestamp": datetime.utcnow().isoformat(),
        "uptime": "healthy"
    }


@app.get("/metrics")
async def metrics():
    """
    Basic metrics endpoint for monitoring (Prometheus format compatible)
    """
    try:
        return {
            "timestamp": datetime.utcnow().isoformat(),
            "service": "zippygo_voice_agent",
            "version": "1.0.0",
            "status": "operational",
            "agent_pattern": "one_per_room",
            "framework": "livekit_agents_1.2.8"
        }
    except Exception as e:
        logger.error(f"Metrics failed: {e}")
        return JSONResponse(
            content={"error": str(e)},
            status_code=500
        )


def run_health_server():
    """Run FastAPI health check server on port 8080 for ALB"""
    port = int(os.getenv("HEALTH_PORT", 8080))
    logger.info(f"Starting health check server on port {port}")
    
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=port,
        log_level="info",
        access_log=True
    )


def main():
    """
    Main function - LiveKit Agents Production Pattern
    Pure agent worker following LiveKit best practices
    """
    
    try:
        logger.info("🚀 Starting ZippyGo V2 Multi-Room Voice Agent")
        
        # Determine run mode
        run_mode = os.getenv("RUN_MODE", "agent")  # "agent" or "health"
        
        if run_mode == "health":
            logger.info("🏥 Running health check server ONLY")
            run_health_server()
            return
        
        # Agent mode (LiveKit best practice)
        logger.info("🎤 Running LiveKit Agent Worker (Production Mode)")
        
        # Step 1: Force production mode
        force_production_mode()
        
        # Step 2: Validate environment
        validate_production_environment()
        
        # Step 3: Log configuration summary
        logger.info("🔧 Production Configuration Summary:")
        logger.info(f"  - LiveKit: {os.getenv('LIVEKIT_URL')}")
        logger.info(f"  - OpenAI: STT/TTS with gpt-4o-mini-transcribe")
        logger.info(f"  - Duffel API: Flight booking enabled")
        logger.info(f"  - NMI API: Payment processing enabled")
        logger.info(f"  - DynamoDB: Session persistence enabled")
        logger.info(f"  - Framework: LiveKit Agents with auto-join")
        logger.info("  - Mode: Pure Agent Worker (No HTTP Server)")
        
        # Step 4: Run LiveKit Agent Worker
        logger.info("🎯 Starting LiveKit Agents framework...")
        
        # Use the start command for production mode
        import sys
        sys.argv = ["main.py", "start"]
        
        # Run the agent worker - this will block and handle room connections
        cli.run_app(WorkerOptions(
            entrypoint_fnc=entrypoint,
            prewarm_fnc=prewarm_worker
        ))
        
    except KeyboardInterrupt:
        logger.info("🛑 Agent stopped by user (Ctrl+C)")
    except Exception as e:
        logger.error(f"💥 Fatal error in main: {e}")
        logger.error("Check your environment configuration and try again")
        
        # For debugging in production
        import traceback
        logger.error(f"Traceback: {traceback.format_exc()}")
        raise


if __name__ == "__main__":
    main()