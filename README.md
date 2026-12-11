# RaazAI Voice Agent (LiveKit)

Python backend that provides real-time voice conversation for the RaazAI Flutter app.

## Architecture

```
Flutter app → LiveKit WebRTC → LiveKit Agent (AgentServer/AgentSession) → Deepgram STT → OpenRouter/NVIDIA LLM → ElevenLabs TTS → LiveKit → Flutter
```

Speech-to-text uses Deepgram (`nova-3`), the LLM is selected with `LLM_PROVIDER` (OpenRouter or NVIDIA NIM), and text-to-speech uses ElevenLabs with the voice set by `ELEVENLABS_VOICE_ID`. Noise cancellation is provided by ai_coustics.

## Quick Start

### 1. Install dependencies

```bash
cd raazai-voice-agent
cp .env.example .env
# Edit .env with your API keys
pip install -r requirements.txt
```

### 2. Start the voice agent

```bash
python agent.py
```

The agent connects to your LiveKit portal and listens for sessions named "Raaz".

### 3. Start the token server (for Flutter clients)

```bash
python token_server.py
```

The token server runs on `http://localhost:8000`. Flutter calls `POST /token` to get a short-lived LiveKit access token before joining a room.

## Configuration (.env)

| Variable | Description |
|----------|-------------|
| `LIVEKIT_URL` | LiveKit server WebSocket URL |
| `LIVEKIT_API_KEY` | LiveKit API key |
| `LIVEKIT_API_SECRET` | LiveKit API secret |
| `TOKEN_SERVER_API_KEY` | Shared secret Flutter sends to `/token` |
| `DEEPGRAM_API_KEY` | Deepgram speech-to-text API key |
| `ELEVENLABS_API_KEY` | ElevenLabs text-to-speech API key |
| `ELEVENLABS_VOICE_ID` | ElevenLabs voice used for replies |
| `LLM_PROVIDER` | `openrouter` (default) or `nvidia` |
| `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL` | OpenRouter settings |
| `NVIDIA_API_KEY`, `NVIDIA_BASE_URL`, `NVIDIA_MODEL` | NVIDIA NIM settings (when `LLM_PROVIDER=nvidia`) |
| `AI_COUSTICS_API_KEY` | ai_coustics noise cancellation API key |

## Security

- Flutter never receives LiveKit API secrets.
- Tokens are short-lived (configurable TTL, default 1 hour).
- Token server validates a bearer token before issuing LiveKit tokens.
- All agent credentials stay on the backend only.

## Testing

1. Start the agent: `python agent.py`
2. Start the token server: `python token_server.py`
3. From Flutter, request a token from `POST /token`
4. Connect to the LiveKit room and speak — the agent will greet you
# raazai-voice-agent
