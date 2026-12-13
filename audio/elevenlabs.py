"""Official ElevenLabs REST v1 integration with pre-flight approval, cost estimation, caching, and key hygiene."""
import hashlib
import json
import os
from pathlib import Path

import requests


ELEVENLABS_BASE_URL = "https://api.elevenlabs.io/v1"


def resolve_elevenlabs_api_key(secrets_file=None):
    """Read ElevenLabs API key securely from environment or untracked local secrets file (never hardcoded or logged)."""
    env_key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    if env_key:
        return env_key
    candidates = [Path(secrets_file)] if secrets_file else [Path(".atelier_secrets.json"), Path.home() / ".atelier_secrets.json"]
    for p in candidates:
        if p.is_file():
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                val = str(data.get("elevenlabs_api_key", "")).strip()
                if val:
                    return val
            except Exception:
                pass
    return ""


class ElevenLabsClient:
    """Provider-verified ElevenLabs REST v1 wrapper requiring explicit cost approval before billable calls."""

    def __init__(self, cache_dir="build/audio-forge/elevenlabs-cache", api_key=None, timeout=45):
        self.cache_dir = Path(cache_dir).resolve()
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.history_path = self.cache_dir / "generation_history.json"
        self._api_key = (api_key if api_key is not None else resolve_elevenlabs_api_key()).strip()
        self.timeout = int(timeout)
        if not self.history_path.is_file():
            self.history_path.write_text("[]\n", encoding="utf-8")

    def is_configured(self):
        return bool(self._api_key)

    def _headers(self, accept="application/json"):
        if not self._api_key:
            raise RuntimeError("ElevenLabs API key is not configured (set ELEVENLABS_API_KEY env var). Use local audio/FFmpeg flite offline.")
        return {"xi-api-key": self._api_key, "Accept": accept}

    def capability_status(self):
        return {
            "provider": "elevenlabs",
            "api_base": ELEVENLABS_BASE_URL,
            "configured": self.is_configured(),
            "supports_mcp_url": "https://api.elevenlabs.io/v1/mcp",
            "note": "API key present; endpoints ready." if self.is_configured() else "Unconfigured (no ELEVENLABS_API_KEY); local FFmpeg flite & DSP active at $0 cost.",
        }

    def estimate_speech_cost(self, text, model_id="eleven_multilingual_v2"):
        chars = len(text or "")
        # Approximate character credit count documented by ElevenLabs (1 char ~= 1 credit on multilingual v2, 0.5 on flash)
        mult = 0.5 if "flash" in model_id or "turbo" in model_id else 1.0
        return {"characters": chars, "model_id": model_id, "estimated_credits": round(chars * mult, 1)}

    def estimate_sfx_cost(self, duration_seconds=2.5):
        sec = max(0.5, float(duration_seconds or 2.5))
        return {"duration_seconds": sec, "estimated_credits": round(sec * 100.0, 1)}

    def _cache_key(self, payload):
        return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()

    def _record_history(self, entry):
        hist = json.loads(self.history_path.read_text(encoding="utf-8"))
        # Never store API keys or sensitive tokens in history
        clean = {k: v for k, v in entry.items() if "key" not in k.lower() and "token" not in k.lower()}
        hist.append(clean)
        self.history_path.write_text(json.dumps(hist, indent=2) + "\n", encoding="utf-8")

    def list_voices(self):
        resp = requests.get(f"{ELEVENLABS_BASE_URL}/voices", headers=self._headers(), timeout=self.timeout)
        resp.raise_for_status()
        data = resp.json()
        return [{"voice_id": v["voice_id"], "name": v["name"], "category": v.get("category", "")} for v in data.get("voices", [])]

    def get_user_subscription(self):
        resp = requests.get(f"{ELEVENLABS_BASE_URL}/user/subscription", headers=self._headers(), timeout=self.timeout)
        resp.raise_for_status()
        return resp.json()

    def get_account_history(self, page_size=20):
        resp = requests.get(f"{ELEVENLABS_BASE_URL}/history", params={"page_size": page_size}, headers=self._headers(), timeout=self.timeout)
        resp.raise_for_status()
        return resp.json()

    def generate_speech(self, voice_id, text, out_path, *, model_id="eleven_multilingual_v2", voice_settings=None, approved=False):
        """Generate TTS audio via POST /v1/text-to-speech/{voice_id} after explicit cache check & cost approval."""
        payload = {
            "op": "tts",
            "voice_id": voice_id,
            "text": text,
            "model_id": model_id,
            "voice_settings": voice_settings or {"stability": 0.55, "similarity_boost": 0.75},
        }
        ck = self._cache_key(payload)
        cached_mp3 = self.cache_dir / f"tts_{ck}.mp3"
        target = Path(out_path).resolve()
        target.parent.mkdir(parents=True, exist_ok=True)
        if cached_mp3.is_file():
            target.write_bytes(cached_mp3.read_bytes())
            return {"path": str(target), "cache_hit": True, "cost": {"estimated_credits": 0.0}, "cache_key": ck}

        if not approved:
            est = self.estimate_speech_cost(text, model_id)
            raise PermissionError(f"Billable ElevenLabs speech generation blocked pending explicit approval (estimated_credits={est['estimated_credits']}). Pass approved=True.")

        body = {
            "text": text,
            "model_id": model_id,
            "voice_settings": payload["voice_settings"],
        }
        resp = requests.post(
            f"{ELEVENLABS_BASE_URL}/text-to-speech/{voice_id}",
            headers={**self._headers("audio/mpeg"), "Content-Type": "application/json"},
            json=body,
            timeout=self.timeout,
        )
        resp.raise_for_status()
        cached_mp3.write_bytes(resp.content)
        target.write_bytes(resp.content)
        est = self.estimate_speech_cost(text, model_id)
        self._record_history({"op": "tts", "voice_id": voice_id, "model_id": model_id, "cache_key": ck, **est, "file": target.name})
        return {"path": str(target), "cache_hit": False, "cost": est, "cache_key": ck}

    def generate_sfx(self, prompt_text, out_path, *, duration_seconds=2.5, prompt_influence=0.35, approved=False):
        """Generate SFX via POST /v1/sound-generation with caching & explicit billing approval."""
        payload = {"op": "sfx", "text": prompt_text, "duration_seconds": duration_seconds, "prompt_influence": prompt_influence}
        ck = self._cache_key(payload)
        cached = self.cache_dir / f"sfx_{ck}.mp3"
        target = Path(out_path).resolve()
        target.parent.mkdir(parents=True, exist_ok=True)
        if cached.is_file():
            target.write_bytes(cached.read_bytes())
            return {"path": str(target), "cache_hit": True, "cost": {"estimated_credits": 0.0}, "cache_key": ck}

        if not approved:
            est = self.estimate_sfx_cost(duration_seconds)
            raise PermissionError(f"Billable ElevenLabs SFX generation blocked pending approval (estimated_credits={est['estimated_credits']}).")

        resp = requests.post(
            f"{ELEVENLABS_BASE_URL}/sound-generation",
            headers={**self._headers("audio/mpeg"), "Content-Type": "application/json"},
            json={"text": prompt_text, "duration_seconds": duration_seconds, "prompt_influence": prompt_influence},
            timeout=self.timeout,
        )
        resp.raise_for_status()
        cached.write_bytes(resp.content)
        target.write_bytes(resp.content)
        est = self.estimate_sfx_cost(duration_seconds)
        self._record_history({"op": "sfx", "text": prompt_text, "cache_key": ck, **est, "file": target.name})
        return {"path": str(target), "cache_hit": False, "cost": est, "cache_key": ck}
