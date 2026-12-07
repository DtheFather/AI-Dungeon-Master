"""
app.py - Shadows of Ruin (Grimdark AI RPG)
Backed by a temporary in-memory SQLite session database tracking:
- Up to 50 player actions per session
- 4 tracked cast members (1 Recruitable Ally, 2 Escalating Enemies, 1 Final Boss)
- Complete unclipped chat history
- Deterministic Victory & Defeat popups with session DB wipe
"""

import streamlit as st

import mechanics
import state_manager
import dm_engine

# ---------------------------------------------------------------------------
# Page Configuration & Gothic CSS
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="Shadows of Ruin - Grimdark RPG",
    page_icon="💀",
    layout="wide",
    initial_sidebar_state="expanded",
)

GRIMDARK_CSS = """
<style>
.stApp {
    background-color: #0b0c10;
    color: #c5c6c7;
    font-family: 'Cinzel', 'Georgia', serif;
}
h1, h2, h3, h4, h5 {
    color: #d4af37 !important;
    text-shadow: 2px 2px 4px #000000;
    font-family: 'Georgia', serif;
    letter-spacing: 1px;
}
.grim-banner {
    background: linear-gradient(180deg, #1f1414 0%, #0e0c0c 100%);
    border-left: 5px solid #8b0000;
    border-bottom: 1px solid #331111;
    padding: 16px 22px;
    border-radius: 4px;
    margin-bottom: 16px;
    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.7);
}
.grim-location {
    font-size: 1.25rem;
    font-weight: bold;
    color: #e2d9c8;
}
.threat-pill {
    display: inline-block;
    padding: 3px 10px;
    border-radius: 3px;
    font-size: 0.8rem;
    font-weight: bold;
    text-transform: uppercase;
}
.threat-unsettling { background-color: #4a3e1b; color: #f5d061; border: 1px solid #735f24; }
.threat-dire { background-color: #5c2b18; color: #ff8c52; border: 1px solid #8f3e1e; }
.threat-mortal { background-color: #521111; color: #ff5252; border: 1px solid #801818; }
.narrator-card {
    background: #14161d;
    border-left: 4px solid #c29b38;
    border: 1px solid #232733;
    border-left-width: 4px;
    border-left-color: #c29b38;
    border-radius: 4px;
    padding: 14px 18px;
    margin: 10px 0;
    font-size: 1.02rem;
    line-height: 1.6;
    color: #ddd6c8;
}
.player-card {
    background: #181d24;
    border: 1px solid #28303d;
    border-right: 4px solid #4a90e2;
    border-radius: 4px;
    padding: 10px 16px;
    margin: 8px 0;
    font-style: italic;
    color: #b0c4de;
}
.entity-card-enemy {
    background: #221215;
    border: 1px solid #6e1e26;
    border-radius: 4px;
    padding: 10px 12px;
}
.entity-card-boss {
    background: #24102b;
    border: 1px solid #7d2699;
    border-radius: 4px;
    padding: 10px 12px;
}
.entity-card-ally {
    background: #122419;
    border: 1px solid #286e42;
    border-radius: 4px;
    padding: 10px 12px;
}
.entity-card-defeated {
    background: #141414;
    border: 1px solid #333333;
    border-radius: 4px;
    padding: 10px 12px;
    opacity: 0.55;
}
.act-badge {
    display: inline-block;
    padding: 3px 10px;
    border-radius: 3px;
    font-size: 0.8rem;
    font-weight: bold;
    text-transform: uppercase;
}
.act-1 { background: #2b3a2b; color: #85e085; border: 1px solid #3e5c3e; }
.act-2 { background: #4a3e1b; color: #f5d061; border: 1px solid #735f24; }
.act-3 { background: #521111; color: #ff5252; border: 1px solid #801818; }
</style>
"""

st.markdown(GRIMDARK_CSS, unsafe_allow_html=True)
state_manager.init_session_state()


# ---------------------------------------------------------------------------
# Victory & Defeat Modal Popups
# ---------------------------------------------------------------------------

def _render_outcome_summary(meta: dict, char: dict, entities: list):
    slain = [e["name"] for e in entities if e["role"] in ("enemy", "boss") and e["status"] == "defeated"]
    allies = [e["name"] for e in entities if e["role"] == "ally" and e["status"] == "allied"]

    st.markdown(f"**{meta.get('end_reason', '')}**")
    st.divider()
    c1, c2, c3 = st.columns(3)
    c1.metric("Actions Used", f"{meta['turn_counter']} / {meta['max_turns']}")
    c2.metric("Final HP", f"{char['hp']} / {char['max_hp']}")
    c3.metric("Final Sanity", f"{char['sanity']} / {char['max_sanity']}")

    st.markdown(f"**Enemies & Boss Slain ({len(slain)}):** {', '.join(slain) if slain else 'None'}")
    st.markdown(f"**Allies Recruited ({len(allies)}):** {', '.join(allies) if allies else 'None'}")
    st.caption(f"Temporary Session DB `{meta['session_id']}` will be deleted when you start a new run.")

    if st.button("🗑️ Delete Session DB & Start New Run", use_container_width=True, type="primary", key="modal_wipe_btn"):
        state_manager.reset_game()
        st.rerun()


if hasattr(st, "dialog"):
    @st.dialog("🏆 VICTORY — THE NIGHTMARE FALLS")
    def show_victory_popup(meta: dict, char: dict, entities: list):
        _render_outcome_summary(meta, char, entities)

    @st.dialog("💀 DEFEAT — CLAIMED BY THE DARK")
    def show_defeat_popup(meta: dict, char: dict, entities: list):
        _render_outcome_summary(meta, char, entities)


# ---------------------------------------------------------------------------
# Shared Rules & Codex Renderers
# ---------------------------------------------------------------------------

def render_rules_content():
    st.subheader("📖 Rules of Engagement")
    st.markdown("""
- **50-Action Limit:** You have **50 actions** per session to survive, recruit allies, and slay the Act III Boss.
- **Tracked Cast (4 Entities):** Every campaign spawns **1 Recruitable Ally**, **1 Act-I Enemy**, **1 Act-II Escalation Enemy**, and **1 Act-III Boss** in a temporary session database.
- **Tactical Creativity Bonus:** Writing descriptive actions (8+ words) grants a **+2 tactical bonus** to your roll!
- **Victory:** Defeat the Act-III Final Boss before running out of HP, Sanity, or your 50 actions.
- **Defeat:** Drop to **0 HP**, **0 Sanity**, or exhaust all **50 actions**.
    """)


def render_codex_lore():
    st.subheader("🏛️ The Codex of Tertius")
    for category_name, entries in state_manager.WORLD_LORE.items():
        st.markdown(f"#### 📜 {category_name}")
        for entry_title, entry_body in entries.items():
            with st.expander(f"📍 {entry_title}", expanded=False):
                st.markdown(entry_body)


# ---------------------------------------------------------------------------
# Pre-Game Character Creation (First Page with API Key Gate)
# ---------------------------------------------------------------------------

def render_character_creation():
    st.markdown("""
    <div style="text-align: center; padding: 20px 0 10px 0;">
        <h1 style="font-size: 2.6rem; margin-bottom: 0;">💀 THE VOIDMASTER'S TABLE</h1>
        <p style="color: #9e8e78; font-size: 1.05rem; letter-spacing: 2px;">
            GRIMDARK AI DUNGEON MASTER &bull; 50-ACTION CAMPAIGN
        </p>
    </div>
    """, unsafe_allow_html=True)

    # --- Prominent API Key Entry Box on the First Page ---
    with st.container(border=True):
        st.subheader("🔑 Summon the AI Dungeon Master (Gemini API Key)")
        curr_key = dm_engine.get_api_key() or ""

        k_col1, k_col2 = st.columns([4, 1], vertical_alignment="bottom")
        with k_col1:
            api_key_input = st.text_input(
                "Enter your Gemini API Key to play:",
                value=curr_key,
                type="password",
                placeholder="AIzaSy...",
                key="start_page_api_key",
            )
        with k_col2:
            test_clicked = st.button("🔌 Test Key", use_container_width=True)

        dm_engine.set_api_key(api_key_input)

        if test_clicked:
            if not api_key_input.strip():
                st.error("Please paste your Gemini API key first.")
            else:
                with st.spinner("Contacting Dave via Gemini..."):
                    ok, msg = dm_engine.test_gemini_connection(api_key_input.strip())
                if ok:
                    st.success(f"🔮 Connected! {msg}")
                else:
                    st.error(f"Connection failed: {msg}")
        elif api_key_input.strip():
            st.caption("🔮 API Key ready. Configure your character below and click **Start Playing**.")
        else:
            st.caption("⚠️ Paste a valid Gemini API key above to start playing with the AI Dungeon Master.")

    tab_origin, tab_rules, tab_lore = st.tabs(["🩸 Select Origin", "📖 How to Play", "🏛️ Lore & Bestiary"])

    with tab_origin:
        col1, col2 = st.columns([1, 1], gap="large")

        with col1:
            st.subheader("1. Inscribe Your Identity")
            char_name = st.text_input("Name of the Doomed Wanderer:", value="Gideon the Flayed")

            st.subheader("2. Select Your Calling")
            faction_options = {k: f"{v['name']} — {v['title']}" for k, v in state_manager.FACTIONS.items()}
            chosen_faction_key = st.selectbox(
                "Select Character Origin:",
                options=list(faction_options.keys()),
                format_func=lambda k: faction_options[k],
            )

            faction_info = state_manager.FACTIONS[chosen_faction_key]
            st.markdown(f"**Lore:** {faction_info['lore']}")
            st.markdown(f"**Special Trait:** :red[{faction_info['passive']}]")

            stats_cols = st.columns(4)
            for idx, stat in enumerate(["BRAWN", "AGILITY", "LORE", "WILL"]):
                val = faction_info["stats"].get(stat, 10)
                mod = mechanics.calculate_modifier(val)
                stats_cols[idx].metric(label=stat, value=val, delta=f"{mod:+d}")

        with col2:
            st.subheader("3. Select Your Starting Threshold")
            loc_options = {k: v["name"] for k, v in mechanics.STARTING_LOCATIONS.items()}
            chosen_loc_key = st.selectbox(
                "Where does your torment commence?",
                options=list(loc_options.keys()),
                format_func=lambda k: loc_options[k],
            )

            loc_info = mechanics.STARTING_LOCATIONS[chosen_loc_key]
            st.info(f"**{loc_info['name']}** (Threat: {loc_info['threat']})\n\n{loc_info['desc']}")

            cast_preview = mechanics.LOCATION_CASTS[chosen_loc_key]
            st.markdown("##### Scenario Cast (4 Tracked Entities):")
            for ent in cast_preview:
                icon = "🤝" if ent["role"] == "ally" else ("👑" if ent["role"] == "boss" else "⚔️")
                st.caption(f"{icon} **{ent['name']}** ({ent['role'].upper()} &bull; {ent['hp']} HP)")

            st.divider()

            if st.button("⚔️ START PLAYING — CROSS THE THRESHOLD", use_container_width=True, type="primary"):
                entered_key = api_key_input.strip()
                if not entered_key:
                    st.error("🔑 Please enter your Gemini API key in the box at the top of the page before starting.")
                else:
                    dm_engine.set_api_key(entered_key)
                    with st.spinner("Summoning Dave & generating campaign prologue..."):
                        char = state_manager.create_character(
                            name=char_name,
                            faction_id=chosen_faction_key,
                            starting_location_id=chosen_loc_key,
                        )
                        meta = state_manager.get_session_meta()
                        entities = state_manager.get_entities()
                        prologue = dm_engine.generate_prologue(
                            char, meta, entities, api_key=entered_key
                        )

                    # If the API key failed, stay on page 1 and surface the exact error
                    if st.session_state.get("last_api_error"):
                        err = st.session_state.last_api_error
                        state_manager.reset_game()
                        st.session_state.last_api_error = err
                        st.error(f"❌ Could not start Gemini Dungeon Master: {err}")
                    else:
                        state_manager.add_story_entry("dm", prologue)
                        st.rerun()

    with tab_rules:
        render_rules_content()

    with tab_lore:
        render_codex_lore()

# ---------------------------------------------------------------------------
# Sidebar: Character Sheet, 50-Action Gauge & Temp DB Controls
# ---------------------------------------------------------------------------

def render_sidebar():
    char = state_manager.get_character()
    meta = state_manager.get_session_meta()
    if not char:
        return

    with st.sidebar:
        st.markdown(f"""
        <div style="border-bottom: 2px solid #8b0000; padding-bottom: 8px; margin-bottom: 10px;">
            <h3 style="margin-bottom: 0;">{char['name']}</h3>
            <span style="color: #9e8e78; font-size: 0.9rem;">{char['archetype_name']}</span>
        </div>
        """, unsafe_allow_html=True)

        # Action Budget Progress (X / 50)
        turns_used = meta["turn_counter"]
        max_turns = meta["max_turns"]
        remaining = max(0, max_turns - turns_used)
        st.caption(f"⏳ **Actions:** {turns_used} / {max_turns} ({remaining} remaining)")
        st.progress(min(1.0, turns_used / max(1, max_turns)))

        st.markdown("#### 🩸 Vitals")
        st.caption(f"Health: **{char['hp']} / {char['max_hp']}**")
        st.progress(max(0.0, min(1.0, char["hp"] / max(1, char["max_hp"]))))

        st.caption(f"Sanity: **{char['sanity']} / {char['max_sanity']}**")
        st.progress(max(0.0, min(1.0, char["sanity"] / max(1, char["max_sanity"]))))

        st.caption(f"Corruption: **{char.get('corruption', 0)} / 100**")
        st.progress(max(0.0, min(1.0, char.get("corruption", 0) / 100.0)))

        st.divider()

        st.markdown("#### ⚔️ Attributes")
        s_cols = st.columns(4)
        for idx, (s_name, s_val) in enumerate(char["stats"].items()):
            mod = mechanics.calculate_modifier(s_val)
            with s_cols[idx]:
                st.caption(s_name)
                st.markdown(f"**{s_val}** (`{mod:+d}`)")

        if char.get("passive"):
            st.caption(f"Passive: {char['passive']}")

        st.divider()

        # Temporary DB & API Diagnostics
        with st.expander("🗄️ Session DB & API Controls", expanded=False):
            st.caption(f"Temp SQLite ID: `{meta['session_id']}`")

            curr_key = dm_engine.get_api_key() or ""
            key_input = st.text_input(
                "Gemini API Key:",
                value=curr_key,
                type="password",
                placeholder="AIzaSy...",
                key="sidebar_api_key",
            )
            if key_input.strip() and key_input.strip() != curr_key:
                dm_engine.set_api_key(key_input)
                st.success("API Key updated!")

            if st.button("🔌 Test Gemini Connection", use_container_width=True):
                ok, msg = dm_engine.test_gemini_connection(key_input.strip() or None)
                if ok:
                    st.success(f"Connected! {msg}")
                else:
                    st.error(f"Connection failed: {msg}")

            st.download_button(
                label="💾 Export Session JSON",
                data=state_manager.export_save_json(),
                file_name=f"grimdark_{char['name'].replace(' ', '_')}.json",
                mime="application/json",
                use_container_width=True,
            )

            uploaded_save = st.file_uploader("Restore Save JSON:", type=["json"])
            if uploaded_save and st.button("Load Uploaded Save"):
                if state_manager.import_save_json(uploaded_save.read().decode("utf-8")):
                    st.success("Session restored!")
                    st.rerun()
                else:
                    st.error("Invalid save file.")

            st.divider()
            if st.button("🗑️ End & Wipe Session DB", use_container_width=True):
                state_manager.reset_game()
                st.rerun()


# ---------------------------------------------------------------------------
# Main Campaign Gameplay View
# ---------------------------------------------------------------------------

def render_campaign():
    char = state_manager.get_character()
    meta = state_manager.get_session_meta()
    entities = state_manager.get_entities()
    if not char:
        return

    # Persistent API Error Banner (so errors never vanish silently on rerun)
    if st.session_state.get("last_api_error"):
        st.warning(
            f"⚠️ **Gemini API Notice (Running State-Aware Offline Narrator):** `{st.session_state.last_api_error}` "
            "— Check your API key in **🗄️ Session DB & API Controls** in the sidebar."
        )

    # Header Banner
    act = meta["campaign_act"]
    act_labels = {1: "ACT I — VANGUARD", 2: "ACT II — ESCALATION", 3: "ACT III — FINAL BOSS"}
    threat_class = f"threat-{meta['threat_level'].lower()}"
    remaining = max(0, meta["max_turns"] - meta["turn_counter"])

    st.markdown(f"""
    <div class="grim-banner">
        <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px;">
            <div>
                <span style="color: #9e8e78; font-size: 0.8rem; text-transform: uppercase;">Current Domain</span>
                <div class="grim-location">📍 {meta['current_location']}</div>
            </div>
            <div>
                <span class="act-badge act-{act}">{act_labels.get(act, 'ACT I')}</span>
                <span class="threat-pill {threat_class}">Threat: {meta['threat_level']}</span>
                <span style="color: #d4af37; margin-left: 12px; font-weight: bold;">
                    Action {meta['turn_counter']} / {meta['max_turns']} ({remaining} left)
                </span>
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # --- Victory / Defeat Screen & Modal Trigger ---
    game_status = meta["game_status"]
    if game_status == "VICTORY":
        st.success(f"### 🏆 VICTORY — {meta['end_reason']}")
        if hasattr(st, "dialog"):
            show_victory_popup(meta, char, entities)
        if st.button("🗑️ Delete Session DB & Start New Campaign", use_container_width=True, type="primary"):
            state_manager.reset_game()
            st.rerun()
        _render_full_chat(char)
        return

    if game_status == "DEFEAT":
        st.error(f"### 💀 DEFEAT — {meta['end_reason']}")
        if hasattr(st, "dialog"):
            show_defeat_popup(meta, char, entities)
        if st.button("🗑️ Delete Session DB & Try Again", use_container_width=True, type="primary"):
            state_manager.reset_game()
            st.rerun()
        _render_full_chat(char)
        return

    # --- Active Cast Tracker Bar (Visible Allies, Enemies, Boss) ---
    visible_entities = [e for e in entities if e["status"] != "hidden"]
    if visible_entities:
        st.markdown("##### 🎭 Active Cast & Threats in Scene")
        cols = st.columns(len(visible_entities))
        for idx, ent in enumerate(visible_entities):
            with cols[idx]:
                if ent["status"] == "defeated":
                    card_cls = "entity-card-defeated"
                    badge = "💀 DEFEATED"
                elif ent["role"] == "ally":
                    card_cls = "entity-card-ally"
                    badge = "🤝 ALLIED (+3-5 DMG)" if ent["status"] == "allied" else "🤝 POTENTIAL ALLY"
                elif ent["role"] == "boss":
                    card_cls = "entity-card-boss"
                    badge = f"👑 BOSS (DC {ent['armor_dc']})"
                else:
                    card_cls = "entity-card-enemy"
                    badge = f"⚔️ HOSTILE (DC {ent['armor_dc']})"

                st.markdown(
                    f"""
                    <div class="{card_cls}">
                        <div style="font-size: 0.75rem; font-weight: bold; color: #d4af37;">{badge}</div>
                        <div style="font-weight: bold; color: #ffffff; margin: 2px 0;">{ent['name']}</div>
                        <div style="font-size: 0.85rem;">HP: {ent['hp']} / {ent['max_hp']}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                st.progress(max(0.0, min(1.0, ent["hp"] / max(1, ent["max_hp"]))))

    # --- Main In-Game Tabs ---
    tab_play, tab_rucksack, tab_rules, tab_lore = st.tabs(
        ["🎙️ Vox-Comm (Full Chat)", "🎒 Rucksack", "📖 Rules", "🏛️ Lore"]
    )

    with tab_play:
        _render_full_chat(char)

        st.divider()
        st.markdown("### ⚔️ Declare Your Action")

        # Build target selector from live SQLite entities
        target_options = {"AUTO": "🎯 Auto (Smart Target)"}
        for ent in visible_entities:
            if ent["status"] in ("active", "allied"):
                icon = "🤝" if ent["role"] == "ally" else ("👑" if ent["role"] == "boss" else "⚔️")
                target_options[ent["entity_key"]] = f"{icon} {ent['name']} ({ent['hp']} HP)"
        target_options["EXPLORE"] = "🔍 Explore / Scavenge Area"

        with st.form(key="action_form", clear_on_submit=True):
            c_in, c_tgt, c_stat = st.columns([3, 1.4, 1.1])
            with c_in:
                user_input = st.text_input(
                    "Your action:",
                    placeholder="e.g. I flank behind the rusted pillars and fire at Malakor's head...",
                    label_visibility="collapsed",
                )
            with c_tgt:
                chosen_target = st.selectbox(
                    "Target:",
                    options=list(target_options.keys()),
                    format_func=lambda k: target_options[k],
                )
            with c_stat:
                chosen_stat = st.selectbox(
                    "Attribute:",
                    ["Auto"] + list(char["stats"].keys()),
                )

            submitted = st.form_submit_button("🔥 Execute Action", use_container_width=True, type="primary")
            if submitted and user_input and user_input.strip():
                _process_player_action(
                    action_text=user_input.strip(),
                    selected_target_key=chosen_target,
                    chosen_stat=None if chosen_stat == "Auto" else chosen_stat,
                )

    with tab_rucksack:
        st.subheader("🎒 Rucksack & Equipment")
        inv = char.get("inventory", [])
        if inv:
            for item in inv:
                c1, c2 = st.columns([3, 1])
                with c1:
                    st.markdown(f"**{item['name']}** (x{item.get('qty', 1)})")
                    if item.get("desc"):
                        st.caption(item["desc"])
                with c2:
                    if item.get("type") == "consumable":
                        if st.button("Use", key=f"use_{item['name']}"):
                            _, mech_msg, updated_char = mechanics.apply_item_effect(item["name"], char)
                            state_manager.save_character(updated_char)
                            state_manager.add_story_entry("mechanic", f"🧪 **ITEM USED ({item['name']})**: {mech_msg}")
                            with st.spinner(f"Using {item['name']}..."):
                                nar = dm_engine.process_item_use(updated_char, meta, item["name"], mech_msg)
                            state_manager.add_story_entry("dm", nar)
                            st.rerun()
        else:
            st.caption("Your pockets are empty.")

    with tab_rules:
        render_rules_content()

    with tab_lore:
        render_codex_lore()


# ---------------------------------------------------------------------------
# Full Unclipped Chat Renderer (Reads All Entries from Temp SQLite DB)
# ---------------------------------------------------------------------------

def _render_full_chat(char: dict):
    """Renders the entire session chat history from SQLite so nothing is ever hidden or deleted."""
    history = state_manager.get_full_chat_history()
    chat_box = st.container(height=480)
    with chat_box:
        if not history:
            st.caption("No transmissions yet.")
            return
        for entry in history:
            role = entry["role"]
            content = entry["content"]
            ts = entry.get("timestamp", "")

            if role == "dm":
                st.markdown(f"""
                <div class="narrator-card">
                    <div style="font-size: 0.78rem; color: #8c7c68; margin-bottom: 4px;">
                        DAVE (DUNGEON MASTER) &bull; {ts}
                    </div>
                    {content}
                </div>
                """, unsafe_allow_html=True)
            elif role == "player":
                st.markdown(f"""
                <div class="player-card">
                    <div style="font-size: 0.78rem; color: #5a769a; margin-bottom: 2px;">
                        {char['name']} &bull; {ts}
                    </div>
                    "{content}"
                </div>
                """, unsafe_allow_html=True)
            elif role == "mechanic":
                st.markdown(f"""
                <div style="background: #111419; border-left: 3px solid #555e70; padding: 7px 12px; margin: 5px 0; font-size: 0.9rem;">
                    {content}
                </div>
                """, unsafe_allow_html=True)
            elif role == "alert":
                st.markdown(f"""
                <div style="background: #241111; border-left: 3px solid #a82525; padding: 7px 12px; margin: 5px 0; font-size: 0.92rem;">
                    {content}
                </div>
                """, unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Turn Processing Pipeline
# ---------------------------------------------------------------------------

def _process_player_action(
    action_text: str,
    selected_target_key: str,
    chosen_stat: str = None,
):
    char = state_manager.get_character()
    meta = state_manager.get_session_meta()
    entities = state_manager.get_entities()

    if not char or meta["game_status"] != "ACTIVE":
        return

    # 1. Anti-cheat check
    is_cheating, rejection_msg = mechanics.validate_player_action(action_text)
    if is_cheating:
        state_manager.add_story_entry("dm", rejection_msg)
        st.rerun()
        return

    # 2. Increment Action Counter (up to 50)
    new_turn = meta["turn_counter"] + 1
    state_manager.update_session_meta(turn_counter=new_turn)
    state_manager.add_story_entry("player", action_text)

    # Necron passive regeneration
    if "Necron" in char.get("archetype_name", "") and char["hp"] < char["max_hp"]:
        state_manager.apply_healing(2)
        char = state_manager.get_character()

    # 3. Deterministic Mechanics Resolution (Combat, Allies, Act Progression, Win/Loss)
    outcome = mechanics.resolve_turn_mechanics(
        character=char,
        action_text=action_text,
        entities=entities,
        selected_target_key=selected_target_key,
        chosen_stat=chosen_stat,
        turn_number=new_turn,
        max_turns=meta["max_turns"],
    )

    # Sync updated entity HP/status back to SQLite
    state_manager.sync_entities(entities)
    state_manager.save_character(char)

    # Log dice roll & mechanical events
    roll = outcome["roll_result"]
    bonus_note = f" (+{outcome['tactical_bonus']} Tactical)" if outcome["tactical_bonus"] else ""
    state_manager.add_story_entry(
        "mechanic",
        f"🎲 **{roll.stat_name} Check** (DC {roll.dc}{bonus_note}): **{roll.outcome_tier}** "
        f"[Rolled {roll.die_roll} {roll.modifier:+d} = {roll.total}]\n\n" + "\n".join(outcome["events"]),
        roll_result=roll.to_dict(),
    )

    # Apply player damage/sanity/loot from outcome
    if outcome["damage_taken_by_player"] > 0:
        _, injury, _ = state_manager.apply_damage(outcome["damage_taken_by_player"], source="Enemy Counter-Strike")
        if injury:
            state_manager.add_story_entry("alert", f"🩸 **GRIEVOUS INJURY:** {injury['name']} — {injury['effect']}")

    if outcome["sanity_change"] > 0:
        state_manager.apply_sanity_gain(outcome["sanity_change"])
    elif outcome["sanity_change"] < 0:
        _, aff, _ = state_manager.apply_sanity_loss(abs(outcome["sanity_change"]), source="Hazard")
        if aff:
            state_manager.add_story_entry("alert", f"🧠 **AFFLICTION:** {aff['name']} — {aff['effect']}")

    loot = outcome.get("loot_found")
    if isinstance(loot, list):
        for item in loot:
            state_manager.add_inventory_item(item)
    elif loot:
        state_manager.add_inventory_item(loot)

    # Update Act & Game Status in SQLite (preserve DEFEAT if player just died from damage)
    latest_meta = state_manager.get_session_meta()
    updates = {}
    if outcome["act_advanced_to"]:
        updates["campaign_act"] = outcome["act_advanced_to"]
        updates["threat_level"] = "Mortal" if outcome["act_advanced_to"] == 3 else "Dire"

    if latest_meta["game_status"] == "ACTIVE" and outcome["game_status"] != "ACTIVE":
        updates["game_status"] = outcome["game_status"]
        updates["end_reason"] = outcome["end_reason"]

    if updates:
        state_manager.update_session_meta(**updates)

    # 4. Narrate Turn via Gemini (with full SQLite context)
    updated_char = state_manager.get_character()
    updated_meta = state_manager.get_session_meta()
    updated_entities = state_manager.get_entities()
    recent_chat = state_manager.get_full_chat_history()

    with st.spinner("Dave is narrating the outcome..."):
        narrative = dm_engine.narrate_turn(
            character=updated_char,
            meta=updated_meta,
            entities=updated_entities,
            action_text=action_text,
            outcome=outcome,
            recent_chat=recent_chat,
        )
        state_manager.add_story_entry("dm", narrative)

    st.rerun()


# ---------------------------------------------------------------------------
# Entry Point
# ---------------------------------------------------------------------------

def main():
    if not st.session_state.get("game_initialized", False):
        render_character_creation()
    else:
        render_sidebar()
        render_campaign()


if __name__ == "__main__":
    main()