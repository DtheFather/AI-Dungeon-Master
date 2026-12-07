
import os
import time
from typing import Dict, List, Optional, Tuple, Any
import streamlit as st
from google import genai
from google.genai import types

FAST_MODELS: List[str] = [
    "gemini-3.5-flash-lite",
    "gemini-3.8-flash",
    "gemini-3.6-flash",
]

GRIMDARK_SYSTEM_PROMPT = """
You are DAVE — a sharp, atmospheric tabletop RPG Game Master running 'Shadows of Ruin',
a grimdark campaign in Hive City Tertius (Warhammer 40K Underhive meets Darkest Dungeon).

RULES:
1. Python's rules engine has ALREADY resolved dice checks, terrain travel, ally persuasion/gifts,
   loot drops, enemy attack rolls (hits or misses), HP/Sanity changes, and Win/Loss states.
2. NEVER contradict or invent HP, damage, or item changes outside the MECHANICAL OUTCOME.
3. NEVER repeat prior prose or echo the player's sentence back verbatim.
4. Write 90–145 words of vivid tabletop narration grounded in the current terrain zone:
   react to misses as cinematically as hits (dodged claws, sparks off armor, close calls),
   reflect ally dialogue/gifts, and end with an immediate hook or choice for the player.
5. Do not output bracketed system tags. Write clean, punchy prose.
"""


# ---------------------------------------------------------------------------
# API Key & Model Selection
# ---------------------------------------------------------------------------

def set_api_key(api_key: str) -> None:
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


def set_selected_model(model_name: str) -> None:
    st.session_state.selected_gemini_model = model_name
    st.session_state.working_gemini_model = None


def get_selected_model() -> str:
    return st.session_state.get("selected_gemini_model", "Auto (Fastest)")


def _candidate_models() -> List[str]:
    selected = get_selected_model()
    if selected != "Auto (Fastest)":
        return [selected]

    cached = st.session_state.get("working_gemini_model")
    if cached:
        return [cached] + [m for m in FAST_MODELS if m != cached]

    return list(FAST_MODELS)


def _build_client(api_key: str) -> genai.Client:
    """Creates a fast client with a hard 12-second timeout and no exponential-backoff stalls."""
    http_kwargs: Dict[str, Any] = {"timeout": 12_000}
    retry_cls = getattr(types, "HttpRetryOptions", None)
    if retry_cls is not None:
        http_kwargs["retry_options"] = retry_cls(attempts=1)

    return genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(**http_kwargs),
    )


def _build_config(model_name: str, use_low_thinking: bool = True) -> types.GenerateContentConfig:
    cfg_kwargs: Dict[str, Any] = {
        "system_instruction": GRIMDARK_SYSTEM_PROMPT,
        "temperature": 0.85,
        "top_p": 0.9,
        "max_output_tokens": 800,
    }
    if use_low_thinking:
        thinking_cls = getattr(types, "ThinkingConfig", None)
        if thinking_cls is not None:
            level = "MINIMAL" if "lite" in model_name.lower() else "LOW"
            cfg_kwargs["thinking_config"] = thinking_cls(thinking_level=level)

    return types.GenerateContentConfig(**cfg_kwargs)


def _call_gemini(prompt: str, api_key: Optional[str] = None) -> Optional[str]:
    resolved_key = (api_key or "").strip() or get_api_key()
    if not resolved_key:
        st.session_state.last_api_error = "No Gemini API key provided."
        return None

    client = _build_client(resolved_key)
    errors: List[str] = []

    for model_name in _candidate_models():
        t0 = time.perf_counter()
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=_build_config(model_name, use_low_thinking=True),
            )
            text = getattr(response, "text", None)
            if text and text.strip():
                st.session_state.working_gemini_model = model_name
                st.session_state.last_api_error = ""
                st.session_state.last_api_latency_ms = int((time.perf_counter() - t0) * 1000)
                return text.strip()
        except Exception as e:
            err_str = str(e)
            if "thinking" in err_str.lower():
                try:
                    t0 = time.perf_counter()
                    response = client.models.generate_content(
                        model=model_name,
                        contents=prompt,
                        config=_build_config(model_name, use_low_thinking=False),
                    )
                    text = getattr(response, "text", None)
                    if text and text.strip():
                        st.session_state.working_gemini_model = model_name
                        st.session_state.last_api_error = ""
                        st.session_state.last_api_latency_ms = int((time.perf_counter() - t0) * 1000)
                        return text.strip()
                except Exception as inner_e:
                    e = inner_e
                    err_str = str(e)

            errors.append(f"[{model_name}] {type(e).__name__}: {err_str}")
            if st.session_state.get("working_gemini_model") == model_name:
                st.session_state.working_gemini_model = None

            if "api_key_invalid" in err_str.lower() or "401" in err_str or "403" in err_str:
                break

    st.session_state.last_api_error = " | ".join(errors) if errors else "Gemini returned an empty response."
    return None


def test_gemini_connection(api_key: Optional[str] = None) -> Tuple[bool, str]:
    if api_key is not None:
        set_api_key(api_key)
    res = _call_gemini(
        "Reply in one grimdark sentence confirming Dave is ready at the table.",
        api_key=api_key,
    )
    if res:
        model = st.session_state.get("working_gemini_model", "gemini")
        ms = st.session_state.get("last_api_latency_ms", 0)
        return True, f"({model} · {ms} ms) {res}"
    return False, st.session_state.get("last_api_error", "Unknown API failure.")


# ---------------------------------------------------------------------------
# Prologue, Turn, and Item Narration
# ---------------------------------------------------------------------------

def generate_prologue(
    character: Dict[str, Any],
    meta: Dict[str, Any],
    entities: List[Dict[str, Any]],
    api_key: Optional[str] = None,
) -> str:
    """Opening scene: focuses purely on atmosphere and terrain entry (no instant boss/ally dump)."""
    prompt = f"""
NEW CAMPAIGN PROLOGUE (Action 0 / {meta['max_turns']}):
Hero: {character['name']} — {character['archetype_name']} ({character['title']})
Background: {character['lore']}
Region: {meta['current_location']}
Starting Terrain Zone (Zone 1 of 4): {meta.get('zone_name', 'Outer Threshold')}
Terrain Description: {meta['location_desc']}

Set the tabletop opening scene in 100–130 words. The player has just entered the quiet, ominous
outer threshold of this terrain. Do NOT spawn a boss or ally yet — hint at distant sounds,
tracks, salvageable ruins, and paths leading deeper into the dark. Ask what they do first.
"""
    ai_text = _call_gemini(prompt, api_key=api_key)
    if ai_text:
        return ai_text

    return (
        f"Cold air greets **{character['name']}** at **{meta.get('zone_name', meta['current_location'])}**. "
        f"{meta['location_desc']} Distant echoes drift up from deeper tunnels. No threats have spotted you yet — "
        f"will you scout ahead, search the ruins, or push deeper into the terrain?"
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
    roll = outcome["roll_result"]
    events_summary = "\n".join(outcome["events"])

    active_cast = [e for e in entities if e["status"] in ("active", "allied")]
    cast_summary = "\n".join(
        f"- {e['name']} ({e['role'].upper()}, status={e['status']}): {e['hp']}/{e['max_hp']} HP"
        for e in active_cast
    ) or "No hostiles or NPCs currently in sight — only the surrounding terrain."

    history_lines = []
    for entry in recent_chat[-4:]:
        if entry["role"] in ("player", "dm"):
            speaker = character["name"] if entry["role"] == "player" else "Dave (DM)"
            snippet = entry["content"][:180].replace("\n", " ")
            history_lines.append(f"{speaker}: {snippet}")
    history_block = "\n".join(history_lines)

    prompt = f"""
TURN {meta['turn_counter']}/{meta['max_turns']} | ZONE {meta.get('zone_index', 0) + 1}/4: {meta.get('zone_name', '')} | STATUS: {meta['game_status']}
Region: {meta['current_location']}
Hero: {character['name']} ({character['archetype_name']}) — HP {character['hp']}/{character['max_hp']}, Sanity {character['sanity']}/{character['max_sanity']}

RECENT EXCHANGE:
{history_block}

PLAYER ACTION: "{action_text}"
DICE CHECK: {roll.stat_name} — {roll.outcome_tier} ({roll.die_roll} {roll.modifier:+d} = {roll.total} vs DC {roll.dc})

EXACT MECHANICAL OUTCOME (FOLLOW STRICTLY):
{events_summary}

PRESENT IN CURRENT ZONE:
{cast_summary}

Narrate what happens in 95–140 words. Make terrain traversal, ally reactions/gifts, and enemy attack hits or misses feel alive and tactical.
"""
    ai_text = _call_gemini(prompt, api_key=api_key)
    if ai_text:
        return ai_text

    parts = [f"**{character['name']}** acts: *\"{action_text}\"* ({roll.outcome_tier})."] + outcome["events"]
    if meta["game_status"] == "VICTORY":
        parts.append(f"Silence returns to {meta['current_location']}. You survived the nightmare.")
    elif meta["game_status"] == "DEFEAT":
        parts.append(meta["end_reason"])
    return "\n\n".join(parts)


def process_item_use(
    character: Dict[str, Any],
    meta: Dict[str, Any],
    item_name: str,
    mech_msg: str,
    interruption_events: Optional[List[str]] = None,
    api_key: Optional[str] = None,
) -> str:
    interrupt_block = "\n".join(interruption_events) if interruption_events else "No enemy attacked while you used the item."
    prompt = f"""
Hero {character['name']} used '{item_name}' in {meta.get('zone_name', meta['current_location'])} (Turn {meta['turn_counter']}/{meta['max_turns']}).
Item Effect Applied: {mech_msg}
Enemy Reaction During Item Use:
{interrupt_block}
Current Vitals: HP {character['hp']}/{character['max_hp']}, Sanity {character['sanity']}/{character['max_sanity']}.
Write 2–4 punchy sentences describing using {item_name} and any enemy attempt to strike you while distracted.
"""
    ai_text = _call_gemini(prompt, api_key=api_key)
    if ai_text:
        return ai_text

    extra = (" " + " ".join(interruption_events)) if interruption_events else ""
    return f"You deploy **{item_name}**. {mech_msg}{extra}"