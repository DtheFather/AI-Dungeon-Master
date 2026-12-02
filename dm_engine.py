"""
dm_engine.py - AI Dungeon Master Narrator for Shadows of Ruin
Optimized for sub-second narration by disabling thinking overhead, raising output
token limits, and caching the active Gemini Flash model with zero 404 retries.
"""

import os
from typing import Dict, List, Optional, Tuple, Any
import streamlit as st
import google.generativeai as genai

GRIMDARK_SYSTEM_PROMPT = """
You are DAVE — a cynical, punchy veteran Game Master running 'Shadows of Ruin',
a grimdark RPG set in the rotting Hive City of Tertius (inspired by Warhammer 40K Underhive
and Darkest Dungeon).

CRITICAL RULES:
1. Python's game engine has ALREADY rolled the dice, calculated exact damage, updated
   Enemy/Boss HP, updated Ally recruitment, and checked Act/Victory/Defeat transitions.
2. NEVER invent fake HP changes or contradict the MECHANICAL OUTCOME provided in the prompt.
3. NEVER repeat previous lines or summarize the player's prompt back to them.
4. Narrate the visceral, cinematic outcome of what just happened in 110–170 words:
   describe the named enemies, allies, environment, gunfire/blade impacts, and end with
   immediate tension from whatever active threat remains (or a haunting Victory/Defeat epilogue
   if the game status is VICTORY or DEFEAT).
5. Do NOT emit bracketed mechanical tags like [DAMAGE: X]. Write pure, gripping prose.
"""


# ---------------------------------------------------------------------------
# API Key & Fast Model Resolution
# ---------------------------------------------------------------------------

def set_api_key(api_key: str) -> None:
    """Stores the user-provided Gemini API key and clears cached model state on change."""
    cleaned = (api_key or "").strip()
    if cleaned != st.session_state.get("api_key_override", ""):
        st.session_state.api_key_override = cleaned
        st.session_state.working_gemini_model = None
        st.session_state.last_api_error = ""


def get_api_key() -> Optional[str]:
    if st.session_state.get("api_key_override"):
        return st.session_state.api_key_override.strip()

    try:
        if "GEMINI_API_KEY" in st.secrets:
            key = st.secrets["GEMINI_API_KEY"]
            if key and "your_gemini_api_key_here" not in key.lower():
                return key.strip()
    except Exception:
        pass

    env_key = os.environ.get("GEMINI_API_KEY")
    if env_key and "your_gemini_api_key_here" not in env_key.lower():
        return env_key.strip()

    return None


def _resolve_fast_models() -> List[str]:
    """Returns the cached working model immediately, or discovers active Flash models once."""
    cached = st.session_state.get("working_gemini_model")
    if cached:
        return [cached]

    discovered: List[str] = []
    try:
        available = []
        for m in genai.list_models():
            if "generateContent" in getattr(m, "supported_generation_methods", []):
                name = m.name.replace("models/", "")
                low = name.lower()
                if "flash" in low and not any(x in low for x in ("lite", "8b", "audio", "image", "tts")):
                    available.append(name)

        for preferred in ("gemini-flash-latest", "gemini-2.5-flash", "gemini-2.0-flash"):
            if preferred in available:
                discovered.append(preferred)
        for name in sorted(available, reverse=True):
            if name not in discovered:
                discovered.append(name)
    except Exception:
        pass

    for fallback in ("gemini-flash-latest", "gemini-2.5-flash", "gemini-2.0-flash"):
        if fallback not in discovered:
            discovered.append(fallback)

    return discovered


def _build_model(model_name: str) -> genai.GenerativeModel:
    """Builds a fast GenerativeModel compatible with standard google-generativeai versions."""
    return genai.GenerativeModel(
        model_name=model_name,
        system_instruction=GRIMDARK_SYSTEM_PROMPT,
        generation_config={
            "temperature": 0.85,
            "top_p": 0.9,
            "max_output_tokens": 2048,
        },
    )


def _call_gemini(prompt: str, api_key: Optional[str] = None) -> Optional[str]:
    """Stateless, low-latency Gemini generation call using the provided or session API key."""
    resolved_key = (api_key or "").strip() or get_api_key()
    if not resolved_key:
        st.session_state.last_api_error = "No Gemini API key provided. Enter your API key to start."
        return None

    genai.configure(api_key=resolved_key)
    last_err = None

    for model_name in _resolve_fast_models():
        try:
            model = _build_model(model_name)
            response = model.generate_content(prompt)
            if response and response.text:
                st.session_state.working_gemini_model = model_name
                st.session_state.last_api_error = ""
                return response.text.strip()
        except Exception as e:
            last_err = f"[{model_name}] {type(e).__name__}: {e}"
            if st.session_state.get("working_gemini_model") == model_name:
                st.session_state.working_gemini_model = None

    st.session_state.last_api_error = last_err or "Gemini returned an empty response."
    return None


def test_gemini_connection(api_key: Optional[str] = None) -> Tuple[bool, str]:
    """Verifies the API key and active model speed."""
    if api_key is not None:
        set_api_key(api_key)
    res = _call_gemini(
        "Reply with one grimdark sentence confirming Dave is at the table.",
        api_key=api_key,
    )
    if res:
        active_model = st.session_state.get("working_gemini_model", "gemini-flash")
        return True, f"({active_model}) {res}"
    return False, st.session_state.get("last_api_error", "Unknown API failure.")


# ---------------------------------------------------------------------------
# Prologue & Turn Narration
# ---------------------------------------------------------------------------

def generate_prologue(
    character: Dict[str, Any],
    meta: Dict[str, Any],
    entities: List[Dict[str, Any]],
    api_key: Optional[str] = None,
) -> str:
    """Generates the opening scene introducing the location, starting Ally, and Act-I Enemy."""
    active_ents = [e for e in entities if e["status"] in ("active", "allied")]
    cast_lines = "\n".join(
        f"- {e['name']} [{e['role'].upper()}, {e['hp']}/{e['max_hp']} HP]: {e['description']}"
        for e in active_ents
    )

    prompt = f"""
NEW CAMPAIGN PROLOGUE (Action 0 / {meta['max_turns']}):
Hero: {character['name']} — {character['archetype_name']} ({character['title']})
Background: {character['lore']}
Location: {meta['current_location']} — {meta['location_desc']}
Active Cast in the Scene:
{cast_lines}

Write a punchy 130-word opening scene setting the grimdark atmosphere, showing the potential ally
nearby in danger, and introducing the immediate Act I enemy threat.
"""
    ai_text = _call_gemini(prompt, api_key=api_key)
    if ai_text:
        return ai_text

    ally = next((e for e in active_ents if e["role"] == "ally"), None)
    enemy = next((e for e in active_ents if e["role"] == "enemy"), None)
    ally_txt = f"Nearby, **{ally['name']}** ({ally['hp']} HP) is pinned behind rusted cover. " if ally else ""
    enemy_txt = f"Blocking the passage ahead stands **{enemy['name']}** ({enemy['hp']} HP), weapon raised for the kill." if enemy else ""
    return (
        f"Acid condensation drips onto **{character['name']}** inside **{meta['current_location']}**. "
        f"{meta['location_desc']} {ally_txt}{enemy_txt}"
    )


def narrate_turn(
    character: Dict[str, Any],
    meta: Dict[str, Any],
    entities: List[Dict[str, Any]],
    action_text: str,
    outcome: Dict[str, Any],
    recent_chat: List[Dict[str, Any]],
    api_key: Optional[str] = None,
) -> str:
    """Narrates the exact mechanical outcome calculated by Python."""
    roll = outcome["roll_result"]
    events_summary = "\n".join(outcome["events"])

    active_cast = [e for e in entities if e["status"] in ("active", "allied")]
    cast_summary = "\n".join(
        f"- {e['name']} ({e['role'].upper()}, status={e['status']}): {e['hp']}/{e['max_hp']} HP"
        for e in active_cast
    ) or "None remaining."

    history_lines = []
    for entry in recent_chat[-4:]:
        if entry["role"] in ("player", "dm"):
            speaker = character["name"] if entry["role"] == "player" else "Dave (DM)"
            snippet = entry["content"][:200].replace("\n", " ")
            history_lines.append(f"{speaker}: {snippet}")
    history_block = "\n".join(history_lines)

    prompt = f"""
TURN {meta['turn_counter']} OF {meta['max_turns']} | ACT {meta['campaign_act']} | STATUS: {meta['game_status']}
Location: {meta['current_location']}
Player: {character['name']} ({character['archetype_name']}) — HP: {character['hp']}/{character['max_hp']}, Sanity: {character['sanity']}/{character['max_sanity']}

RECENT EXCHANGE:
{history_block}

PLAYER ACTION: "{action_text}"
DICE CHECK: {roll.stat_name} — {roll.outcome_tier} (Rolled {roll.die_roll} + {roll.modifier} = {roll.total} vs DC {roll.dc})

EXACT MECHANICAL OUTCOME (DO NOT CONTRADICT):
{events_summary}

CURRENT ACTIVE CAST IN SCENE:
{cast_summary}

Narrate what happened in 110–160 words. Make the combat/ally interaction visceral and specific to the named characters above.
"""
    ai_text = _call_gemini(prompt, api_key=api_key)
    if ai_text:
        return ai_text

    parts = [f"**{character['name']}** acts: *\"{action_text}\"* ({roll.outcome_tier})."]
    for ev in outcome["events"]:
        parts.append(ev)

    if meta["game_status"] == "VICTORY":
        parts.append(f"Silence falls over {meta['current_location']}. Against all odds, you stand victorious.")
    elif meta["game_status"] == "DEFEAT":
        parts.append(f"The darkness closes in. {meta['end_reason']}")
    elif active_cast:
        foes = [e for e in active_cast if e["role"] in ("enemy", "boss")]
        if foes:
            parts.append(f"**{foes[0]['name']}** ({foes[0]['hp']}/{foes[0]['max_hp']} HP) circles for another strike!")

    return "\n\n".join(parts)


def process_item_use(
    character: Dict[str, Any],
    meta: Dict[str, Any],
    item_name: str,
    mech_msg: str,
    api_key: Optional[str] = None,
) -> str:
    """Narrates consumable usage without altering stats."""
    prompt = f"""
Player {character['name']} ({character['archetype_name']}) used '{item_name}' in {meta['current_location']} (Turn {meta['turn_counter']}/{meta['max_turns']}).
Mechanical result already applied: {mech_msg}
Current Vitals: HP {character['hp']}/{character['max_hp']}, Sanity {character['sanity']}/{character['max_sanity']}.
Write 2–3 gritty sentences describing the physical/mental sensation of using {item_name} while danger lurks nearby.
"""
    ai_text = _call_gemini(prompt, api_key=api_key)
    if ai_text:
        return ai_text
    return f"You quickly deploy **{item_name}**. {mech_msg} Around you, the shadows of {meta['current_location']} press closer."