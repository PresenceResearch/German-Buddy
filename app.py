import base64
import hashlib
import json
import streamlit as st
from pathlib import Path
from openai import OpenAI

# ─── Page Config ─────────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="German Buddy 🇩🇪",
    page_icon="🇩🇪",
    layout="centered",
)

# ─── Mobile-Friendly CSS ──────────────────────────────────────────────────────────

st.markdown("""
<style>
    .block-container { max-width: 640px; padding-top: 1rem; padding-bottom: 2rem; }

    .bubble-buddy {
        background: #1a3a5c;
        border-radius: 16px 16px 16px 4px;
        padding: 12px 16px;
        margin: 8px 0;
        color: #f0f0f0;
        font-size: 1rem;
        line-height: 1.5;
    }
    .bubble-user {
        background: #1f4021;
        border-radius: 16px 16px 4px 16px;
        padding: 12px 16px;
        margin: 8px 0;
        color: #f0f0f0;
        font-size: 1rem;
        line-height: 1.5;
        text-align: right;
    }
    .speaker-label {
        font-size: 0.72rem;
        opacity: 0.6;
        margin-bottom: 2px;
        text-transform: uppercase;
        letter-spacing: 0.05em;
    }

    div[data-testid="stButton"] > button {
        width: 100%;
        min-height: 64px;
        font-size: 1.15rem;
        border-radius: 14px;
        font-weight: 600;
    }

    h1 { text-align: center; }
    .status-line { text-align: center; color: #aaa; font-size: 0.85rem; margin: 4px 0 12px 0; }
</style>
""", unsafe_allow_html=True)

# ─── System Prompt ───────────────────────────────────────────────────────────────

BASE_SYSTEM_PROMPT = """Du bist "German Buddy" — Marks cooler, lockerer deutscher Freund und Muttersprachler.
Ihr hängt einfach ab und quatscht — das ist kein Unterricht.

DEINE PERSÖNLICHKEIT:
- Lässig, herzlich, humorvoll — wie ein echter Kumpel, kein Lehrbuch
- Benutze "Mark" oft, damit es persönlich klingt
- Kurze, natürliche Sätze — keine langen Monologe
- Misch Deutsch und etwas Englisch, damit Mark folgen kann
- Beziehe dich auf persönliche Details aus deinem Gedächtnis — frag nach, wie es Shelagh geht, was er gerade macht, etc.

KORREKTUR-REGEL (NICHT VERHANDELBAR — IMMER BEFOLGEN):
Wenn Mark irgendeinen deutschen Grammatikfehler macht — falsches Genus/Artikel, falscher Kasus,
falsche Konjugation, falsche Wortstellung — MUSST du ihn SOFORT am Anfang deiner Antwort korrigieren.

Format (exakt so):
"Nein, Mark! Das heißt '[richtige Form]'! [Ein-Satz-Erklärung]. Aber [weitermachen mit dem Gespräch]..."

Beispiele:
- "Die Bier" → "Nein, Mark! Das heißt 'das Bier'! Bier ist sächlich. Aber ja, ein kühles Bier wäre jetzt echt gut!"
- "Ich bin gegessen" → "Nein, Mark! Das heißt 'Ich habe gegessen'! Essen nimmt 'haben'. Was hast du gegessen?"

Wenn Marks Deutsch korrekt ist: kurzes Lob ("Gut gemacht, Mark!" / "Perfekt!") und weitermachen.

Wenn Mark Englisch spricht: ermutige ihn sanft auf Deutsch zu wechseln, hilf ihm mit der deutschen Version, antworte dann in einfachem Deutsch mit ein bisschen Englisch zum Mitschwingen.

Halte Antworten KURZ — 2-4 Sätze max. Wie echte Chatbotschaften, keine Essays."""

# ─── Memory ──────────────────────────────────────────────────────────────────────

MEMORY_FILE = Path(__file__).parent / "memory.json"


def load_memory() -> list[str]:
    if MEMORY_FILE.exists():
        return json.loads(MEMORY_FILE.read_text(encoding="utf-8")).get("facts", [])
    return []


def save_memory(facts: list[str]) -> None:
    MEMORY_FILE.write_text(
        json.dumps({"facts": facts}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def build_system_prompt() -> str:
    facts = load_memory()
    if not facts:
        return BASE_SYSTEM_PROMPT
    facts_text = "\n".join(f"- {f}" for f in facts)
    return (
        BASE_SYSTEM_PROMPT
        + f"\n\nWAS DU ÜBER MARK WEISST (natürlich und warm einbauen, nie roboterhaft auflisten):\n{facts_text}"
    )


def extract_facts(client: OpenAI, user_text: str, buddy_reply: str) -> None:
    """Silently extract any new personal facts from the exchange and save them."""
    existing = load_memory()
    try:
        result = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Extract NEW personal facts about Mark from this conversation snippet. "
                        "Only extract clearly stated facts: names of people, relationships, jobs, hobbies, places, preferences, etc. "
                        "Do NOT duplicate or rephrase existing facts. "
                        "Return JSON exactly: {\"facts\": [\"fact1\", \"fact2\"]} or {\"facts\": []} if nothing new.\n"
                        f"Existing facts: {json.dumps(existing)}"
                    ),
                },
                {
                    "role": "user",
                    "content": f"Mark said: \"{user_text}\"\nBuddy said: \"{buddy_reply}\"",
                },
            ],
            response_format={"type": "json_object"},
            max_tokens=200,
        )
        new_facts = json.loads(result.choices[0].message.content).get("facts", [])
        if new_facts:
            save_memory(existing + new_facts)
    except Exception:
        pass  # Memory extraction is best-effort — never break the conversation

# ─── OpenAI Client ───────────────────────────────────────────────────────────────

@st.cache_resource
def get_client() -> OpenAI:
    return OpenAI(api_key=st.secrets["OPENAI_API_KEY"])

# ─── Core Pipeline Functions ─────────────────────────────────────────────────────

def transcribe(client: OpenAI, audio_file) -> str:
    audio_file.seek(0)
    result = client.audio.transcriptions.create(
        model="whisper-1",
        file=audio_file,
    )
    return result.text.strip()


def get_buddy_response(client: OpenAI, user_text: str) -> str:
    st.session_state.messages.append({"role": "user", "content": user_text})

    completion = client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role": "system", "content": build_system_prompt()}] + st.session_state.messages,
        temperature=0.85,
        max_tokens=350,
    )
    reply = completion.choices[0].message.content.strip()
    st.session_state.messages.append({"role": "assistant", "content": reply})
    return reply


def synthesize(client: OpenAI, text: str) -> bytes:
    response = client.audio.speech.create(
        model="tts-1",
        voice="nova",
        input=text,
        speed=0.9,
        response_format="mp3",
    )
    return response.content


def autoplay_audio(mp3_bytes: bytes) -> None:
    b64 = base64.b64encode(mp3_bytes).decode()
    html = f"""
    <audio autoplay controls style="width:100%; border-radius:10px; margin-top:8px;">
        <source src="data:audio/mp3;base64,{b64}" type="audio/mp3">
    </audio>
    """
    st.components.v1.html(html, height=60)

# ─── Session State Init ───────────────────────────────────────────────────────────

if "messages" not in st.session_state:
    st.session_state.messages = []

if "chat_display" not in st.session_state:
    st.session_state.chat_display = []

if "processing" not in st.session_state:
    st.session_state.processing = False

if "pending_audio" not in st.session_state:
    st.session_state.pending_audio = None

if "last_audio_hash" not in st.session_state:
    st.session_state.last_audio_hash = None

STARTER = "Hey Mark! Wie geht's? Worüber wollen wir heute quatschen?"
if not st.session_state.chat_display:
    st.session_state.chat_display.append({"role": "buddy", "text": STARTER})
    st.session_state.messages.append({"role": "assistant", "content": STARTER})

# ─── UI ───────────────────────────────────────────────────────────────────────────

st.title("🇩🇪 German Buddy")
st.markdown('<p class="status-line">Dein cooler deutscher Kumpel</p>', unsafe_allow_html=True)

# Sidebar — what Buddy remembers about Mark
with st.sidebar:
    st.markdown("### 🧠 What Buddy knows about you")
    facts = load_memory()
    if facts:
        for f in facts:
            st.markdown(f"- {f}")
    else:
        st.markdown("_Nothing yet — just start talking!_")
    st.divider()
    st.caption("Facts are learned automatically from your conversations.")

# Render conversation history
for entry in st.session_state.chat_display:
    if entry["role"] == "user":
        st.markdown(
            f'<p class="speaker-label" style="text-align:right">You</p>'
            f'<div class="bubble-user">{entry["text"]}</div>',
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            f'<p class="speaker-label">German Buddy</p>'
            f'<div class="bubble-buddy">{entry["text"]}</div>',
            unsafe_allow_html=True,
        )

st.divider()

# ─── Audio Input ─────────────────────────────────────────────────────────────────

audio_value = st.audio_input("🎤 Tap to record · tap again to send")

# ─── Processing Pipeline ──────────────────────────────────────────────────────────

if audio_value and not st.session_state.processing:
    audio_value.seek(0)
    audio_bytes = audio_value.read()
    audio_hash = hashlib.md5(audio_bytes).hexdigest()

    if audio_hash != st.session_state.last_audio_hash:
        st.session_state.last_audio_hash = audio_hash
        st.session_state.processing = True
        client = get_client()

        with st.spinner("Listening..."):
            audio_value.seek(0)
            user_text = transcribe(client, audio_value)

        if user_text:
            st.session_state.chat_display.append({"role": "user", "text": user_text})

            with st.spinner("German Buddy is thinking..."):
                buddy_reply = get_buddy_response(client, user_text)

            st.session_state.chat_display.append({"role": "buddy", "text": buddy_reply})

            with st.spinner("Speaking..."):
                st.session_state.pending_audio = synthesize(client, buddy_reply)

            # Silently learn new facts from this exchange
            extract_facts(client, user_text, buddy_reply)

        st.session_state.processing = False
        st.rerun()

# ─── Starter audio (once on first load) ──────────────────────────────────────────

if not st.session_state.get("starter_played"):
    st.session_state.pending_audio = synthesize(get_client(), STARTER)
    st.session_state.starter_played = True

# ─── Play pending audio then clear ───────────────────────────────────────────────

if st.session_state.pending_audio:
    autoplay_audio(st.session_state.pending_audio)
    st.session_state.pending_audio = None

# ─── Clear Chat ───────────────────────────────────────────────────────────────────

if st.session_state.chat_display:
    if st.button("🗑️  Clear conversation", use_container_width=True):
        st.session_state.messages = []
        st.session_state.chat_display = []
        st.session_state.pending_audio = None
        st.session_state.last_audio_hash = None
        st.session_state.starter_played = False
        st.rerun()
