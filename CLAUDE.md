# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project: German Buddy

A voice-to-voice German language learning Streamlit app. The user speaks German (or English), the app corrects grammar in real time, and a friendly AI persona responds conversationally via synthesized speech.

## Stack

- `streamlit` — UI framework (mobile-friendly, runs in browser on iPhone)
- `streamlit-mic-recorder` — Push-to-Talk audio capture
- `openai` — Whisper (STT), GPT-4o (LLM), TTS-1 (speech synthesis, voice: `nova`)

## Running the App

```bash
pip install -r requirements.txt

# Set up secrets first (see below), then:
streamlit run app.py
```

Access from iPhone via the local network URL Streamlit prints (e.g. `http://192.168.x.x:8501`). Microphone requires HTTPS for production deployment.

## Secrets

Copy `.streamlit/secrets.toml.example` → `.streamlit/secrets.toml` and fill in:

```toml
OPENAI_API_KEY = "sk-..."
```

## Architecture

All logic lives in `app.py`. The pipeline on each PTT recording is:

```
mic_recorder → transcribe() [Whisper] → get_buddy_response() [GPT-4o] → synthesize() [TTS-1] → autoplay_audio()
```

**Session state:**
- `st.session_state.messages` — raw API message history (user/assistant roles only, system prompt injected per-call)
- `st.session_state.chat_display` — display list of `{role, text}` dicts for rendering bubbles
- `st.session_state.last_played` — guards against re-synthesizing audio on every rerun

## The Correction Engine (Critical Behavior)

The `SYSTEM_PROMPT` is the core of the app. Key rules encoded in it:
- **Correction first**: any German grammar/gender error must be intercepted at the start of the reply using the exact format: `"Nein, Mark! Das heißt '[correct]'! [one-sentence why]. [continue conversation]..."`
- **Friend first, teacher second**: keep responses 2–4 sentences, casual tone, use "Mark" often
- **Language mixing**: if user speaks English, gently nudge to German and respond bilingually

When modifying the system prompt, preserve the correction format exactly — the TTS delivery depends on that phrasing landing naturally.

## iOS / Mobile Notes

- `autoplay_audio()` injects an HTML `<audio autoplay controls>` element. iOS Safari may block autoplay but will show a native tap-to-play control as fallback.
- The PTT button is styled to 64px min-height for easy thumb tapping.
- For full autoplay on iOS, the app needs to be deployed with HTTPS (e.g. Streamlit Community Cloud).
