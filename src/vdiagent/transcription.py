import httpx
import os

async def transcribe_audio(audio_bytes: bytes) -> str:
    """Transcribes audio bytes into text using OpenAI Whisper API."""
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return "Error: OPENAI_API_KEY not set."
    
    url = "https://api.openai.com/v1/audio/transcriptions"
    headers = {"Authorization": f"Bearer {api_key}"}
    
    # Whisper expects a file-like object with a proper extension
    files = {
        "file": ("audio.m4a", audio_bytes, "audio/mpeg")
    }
    data = {
        "model": "whisper-1"
    }
    
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.post(url, headers=headers, files=files, data=data)
            if resp.status_code != 200:
                return f"Transcription error: {resp.text}"
            return resp.json().get("text", "")
    except Exception as e:
        return f"Transcription failed: {str(e)}"
