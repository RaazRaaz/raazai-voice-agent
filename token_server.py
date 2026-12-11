"""Secure LiveKit token generation endpoint for RaazAI.

Flutter calls POST /token to obtain a short-lived LiveKit access token.
The server validates the caller, mints the token, and never returns
LiveKit API secrets or LLM/TTS/STT provider keys to the client.

The token includes agent dispatch metadata so your deployed Raaz agent
(LiveKit Portal: agent_name="Raaz", Agent ID: CA_ywdTn9JUb4FE) can join
the room automatically when the Flutter user connects.
"""

import os
import logging
from datetime import timedelta
from typing import Optional

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Header, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from livekit.api import AccessToken, RoomAgentDispatch, RoomConfiguration, VideoGrants

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("raazai-token-server")

app = FastAPI(title="RaazAI Token Server")

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
LIVEKIT_URL = os.getenv("LIVEKIT_URL", "wss://localhost:7880")
LIVEKIT_API_KEY = os.getenv("LIVEKIT_API_KEY", "")
LIVEKIT_API_SECRET = os.getenv("LIVEKIT_API_SECRET", "")
TOKEN_SERVER_API_KEY = os.getenv("TOKEN_SERVER_API_KEY", "change-me-in-production")
TOKEN_TTL_SECONDS = int(os.getenv("TOKEN_TTL_SECONDS", "3600"))  # 1 hour default

# Agent dispatch configuration — matches your LiveKit Portal deployment
AGENT_NAME = os.getenv("AGENT_NAME", "Raaz")  # Your deployed agent display name
AGENT_ID = os.getenv("AGENT_ID", "CA_ywdTn9JUb4FE")  # Your LiveKit Portal agent ID

if not LIVEKIT_API_KEY or not LIVEKIT_API_SECRET:
    logger.warning(
        "LIVEKIT_API_KEY / LIVEKIT_API_SECRET not set — token server will fail"
    )


# ---------------------------------------------------------------------------
# Request / Response models
# ---------------------------------------------------------------------------
class TokenRequest(BaseModel):
    room: str = Field(..., description="LiveKit room name to join")
    identity: str = Field(..., description="Unique participant identity (e.g. user id)")
    name: Optional[str] = Field(None, description="Display name for the participant")


class TokenResponse(BaseModel):
    token: str
    url: str
    ttl_seconds: int


# ---------------------------------------------------------------------------
# Auth dependency
# ---------------------------------------------------------------------------


def _validate_auth(authorization: Optional[str]) -> None:
    """Simple bearer-token validation for the token endpoint."""
    if not TOKEN_SERVER_API_KEY or TOKEN_SERVER_API_KEY == "change-me-in-production":
        # In dev, allow without strict auth but log a warning
        logger.warning("TOKEN_SERVER_API_KEY using default value — not secure")
        return

    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid Authorization header",
        )

    token = authorization[len("Bearer "):]
    if token != TOKEN_SERVER_API_KEY:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token",
        )


# ---------------------------------------------------------------------------
# Endpoint
# ---------------------------------------------------------------------------


@app.post("/token", response_model=TokenResponse)
async def mint_token(
    request: TokenRequest,
    authorization: Optional[str] = Header(None),
):
    """Issue a short-lived LiveKit access token for the given room.

    The token includes metadata with the agent name so LiveKit Cloud can
    route the session to your deployed Raaz agent via agent dispatch rules
    configured in the portal.
    """
    _validate_auth(authorization)

    if not LIVEKIT_API_KEY or not LIVEKIT_API_SECRET:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="LiveKit credentials not configured on server",
        )

    # Build grants — only the permissions needed for voice chat
    grants = VideoGrants(
        room_join=True,
        room=request.room,
        can_publish=True,
        can_subscribe=True,
        can_publish_data=True,
    )

    # Metadata helps LiveKit route to the correct agent (your Raaz agent)
    metadata = {
        "agent_name": AGENT_NAME,
        "agent_id": AGENT_ID,
        "room": request.room,
        "identity": request.identity,
    }

    # Mint the token
    at = (
        AccessToken(api_key=LIVEKIT_API_KEY, api_secret=LIVEKIT_API_SECRET)
        .with_identity(request.identity)
        .with_name(request.name or request.identity)
        .with_grants(grants)
        .with_metadata(str(metadata))
        .with_ttl(timedelta(seconds=TOKEN_TTL_SECONDS))
        .with_room_config(
            RoomConfiguration(agents=[RoomAgentDispatch(agent_name=AGENT_NAME)])
        )
    )

    jwt = at.to_jwt()

    logger.info(
        "Issued token for room=%s identity=%s agent=%s ttl=%ds",
        request.room,
        request.identity,
        AGENT_NAME,
        TOKEN_TTL_SECONDS,
    )

    return TokenResponse(
        token=jwt,
        url=LIVEKIT_URL,
        ttl_seconds=TOKEN_TTL_SECONDS,
    )


@app.get("/health")
async def health():
    return {"status": "ok"}


# ---------------------------------------------------------------------------
# Run
# ---------------------------------------------------------------------------


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", "8000")))
