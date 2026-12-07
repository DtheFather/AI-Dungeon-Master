"""
state_manager.py - Temporary SQLite Session Database & Persistence Manager
Tracks terrain zone progression, player state & Rucksack inventory, hidden/active
entities (allies with gifts, mobs with drops, boss), and full chat history.
"""

import json
import sqlite3
from datetime import datetime
from typing import Dict, List, Optional, Tuple, Any, Union
import streamlit as st

from mechanics import (
    STARTING_LOCATIONS,
    LOCATION_ZONES,
    LOCATION_CASTS,
    roll_grim_injury,
    roll_madness_affliction,
)

MAX_SESSION_ACTIONS = 50

# ---------------------------------------------------------------------------
# Factions / Origins
# ---------------------------------------------------------------------------

FACTIONS: Dict[str, Dict[str, Any]] = {
    "grave_warden": {
        "name": "Grave Warden",
        "title": "Keeper of the Cold Crypts",
        "lore": "Hardened by decades guarding desecrated burial vaults against ghoul-raids and the restless dead.",
        "stats": {"BRAWN": 15, "AGILITY": 10, "LORE": 9, "WILL": 12},
        "max_hp": 30,
        "max_sanity": 65,
        "passive": "Unyielding Bulk: Ignore the first 2 points of physical damage from any single attack.",
        "starting_inventory": [
            {"name": "Notched Greatsword", "qty": 1, "type": "weapon", "desc": "A two-handed blade chipped from bone and iron."},
            {"name": "Pitted Iron Mail", "qty": 1, "type": "armor", "desc": "Rust-mottled mail (+2 Defense AC)."},
            {"name": "Coarse Bandages", "qty": 3, "type": "consumable", "desc": "Boiled linen strips; heals 6-9 HP."},
            {"name": "Gravedigger's Lantern", "qty": 1, "type": "tool", "desc": "Burns whale oil, warding shadows."},
        ],
    },
    "flagellant": {
        "name": "Penitent Flagellant",
        "title": "Vessel of Torment",
        "lore": "Believes pain is the only shield against the abyss. Wounds fuel lethal fanatic fervor.",
        "stats": {"BRAWN": 13, "AGILITY": 11, "LORE": 8, "WILL": 17},
        "max_hp": 26,
        "max_sanity": 55,
        "passive": "Blood Penance: +2 modifier to BRAWN checks when HP is below 50%.",
        "starting_inventory": [
            {"name": "Barbed Scourge", "qty": 1, "type": "weapon", "desc": "Heavy flail tipped with rusted iron teeth."},
            {"name": "Blood-Soaked Vestments", "qty": 1, "type": "armor", "desc": "Stiffened martyr cloth (+2 Defense AC)."},
            {"name": "Martyr's Reliquary", "qty": 1, "type": "consumable", "desc": "Restores 15 Sanity and -15 Corruption."},
            {"name": "Salt Flask", "qty": 2, "type": "consumable", "desc": "Restores 12 Sanity at the cost of 3 HP."},
        ],
    },
    "hex_hunter": {
        "name": "Hex-Hunter",
        "title": "Inquisitorial Bloodhound",
        "lore": "A relentless tracker trained to hunt witches, mutants, and eldritch heretics through the underhive.",
        "stats": {"BRAWN": 11, "AGILITY": 16, "LORE": 14, "WILL": 13},
        "max_hp": 24,
        "max_sanity": 80,
        "passive": "Cold Insight: +2 modifier bonus on LORE checks to scout and spot ambushes.",
        "starting_inventory": [
            {"name": "Repeater Crossbow", "qty": 1, "type": "weapon", "desc": "Compact mechanism firing silver-tipped quarrels."},
            {"name": "Treated Leather Jerkin", "qty": 1, "type": "armor", "desc": "Boiled leather soaked in wolfsbane (+2 Defense AC)."},
            {"name": "Vial of Witching Oil", "qty": 2, "type": "consumable", "desc": "Grants +2 Defense AC on the next exchange."},
            {"name": "Smoke Bomb", "qty": 2, "type": "consumable", "desc": "Sulfur shroud (+4 Defense AC vs next strike)."},
        ],
    },
    "plague_doctor": {
        "name": "Plague Doctor",
        "title": "Scholar of Decay",
        "lore": "An outcast alchemist from the ruined Scholam Biologis obsessed with rot and forbidden surgery.",
        "stats": {"BRAWN": 8, "AGILITY": 12, "LORE": 17, "WILL": 14},
        "max_hp": 22,
        "max_sanity": 85,
        "passive": "Morbid Anatomy: Surgical precision against biological horrors.",
        "starting_inventory": [
            {"name": "Bone-Saw & Scalpel", "qty": 1, "type": "weapon", "desc": "Surgical steel dulled by autopsy."},
            {"name": "Waxed Raven Robe", "qty": 1, "type": "armor", "desc": "Heavy waxed canvas (+2 Defense AC)."},
            {"name": "Leech Jar", "qty": 2, "type": "consumable", "desc": "Restores 6 HP and purges Rot."},
            {"name": "Laudanum Tincture", "qty": 2, "type": "consumable", "desc": "Opium extract (+20 Sanity)."},
        ],
    },
    "astra_militarum": {
        "name": "Astra Militarum Deserter",
        "title": "Guardsman Without a Regiment",
        "lore": "Once a trooper in the 47th Tertius PDF who broke from a suicide charge against a Genestealer nest.",
        "stats": {"BRAWN": 13, "AGILITY": 13, "LORE": 11, "WILL": 12},
        "max_hp": 28,
        "max_sanity": 70,
        "passive": "Drilled Discipline: Veteran ranged marksmanship and cover awareness.",
        "starting_inventory": [
            {"name": "Kantrael-Pattern Lasgun", "qty": 1, "type": "weapon", "desc": "Standard-issue Imperial laser rifle."},
            {"name": "Scarred Flak Armor", "qty": 1, "type": "armor", "desc": "Battered plasteel vest (+2 Defense AC)."},
            {"name": "Stimm-Pack", "qty": 2, "type": "consumable", "desc": "Combat stimulant (+9 HP)."},
            {"name": "Frag Grenade", "qty": 1, "type": "consumable", "desc": "Explosive grenade (10-14 DMG to active foes)."},
        ],
    },
    "underhive_scum": {
        "name": "Underhive Scum",
        "title": "Hive-Born Survivor",
        "lore": "Born in a hab-coffin. Learned two things: how to fight dirty, and how to disappear.",
        "stats": {"BRAWN": 11, "AGILITY": 15, "LORE": 14, "WILL": 10},
        "max_hp": 24,
        "max_sanity": 68,
        "passive": "Street Cunning: +2 modifier to LORE checks when scavenging or spotting ambushes.",
        "starting_inventory": [
            {"name": "Stub Autopistol", "qty": 1, "type": "weapon", "desc": "Crude, loud, devastating at close range."},
            {"name": "Mesh-Weave Vest", "qty": 1, "type": "armor", "desc": "Woven plasteel fiber (+2 Defense AC)."},
            {"name": "Stale Rations", "qty": 3, "type": "consumable", "desc": "Corpse-starch bars (+5 HP)."},
            {"name": "Pry-Bar", "qty": 1, "type": "tool", "desc": "Iron lever for sealed hatches."},
        ],
    },
    "ork_freebooter": {
        "name": "Ork Freebooter",
        "title": "Da Biggest Lad in Da Underhive",
        "lore": "A rogue Ork Boy separated from his warband who trusts a massive choppa over diplomacy.",
        "stats": {"BRAWN": 18, "AGILITY": 8, "LORE": 6, "WILL": 14},
        "max_hp": 35,
        "max_sanity": 55,
        "passive": "WAAAGH! Momentum: Brutal raw strength in close-quarters melee.",
        "starting_inventory": [
            {"name": "Choppa (Massive)", "qty": 1, "type": "weapon", "desc": "A cleaver the size of a man's torso."},
            {"name": "Scrap-Plate Armor", "qty": 1, "type": "armor", "desc": "Bolted junk metal (+2 Defense AC)."},
            {"name": "Squig-Meat Chunk", "qty": 3, "type": "consumable", "desc": "Raw alien meat (+5 HP)."},
            {"name": "Stikkbomb", "qty": 2, "type": "consumable", "desc": "Orky grenade (10-14 DMG to active foes)."},
        ],
    },
    "chaos_heretic": {
        "name": "Chaos Heretic (Khorne)",
        "title": "Blood-Sworn of the Skull Throne",
        "lore": "A devoted servant of the Blood God whose chainaxe sings for slaughter.",
        "stats": {"BRAWN": 16, "AGILITY": 12, "LORE": 7, "WILL": 15},
        "max_hp": 28,
        "max_sanity": 50,
        "passive": "Blood for the Blood God: Killing blows restore 3 HP and add +5 Corruption.",
        "starting_inventory": [
            {"name": "Warp-Tainted Chainaxe", "qty": 1, "type": "weapon", "desc": "Motorized teeth glowing with Warp-fire."},
            {"name": "Flayed-Skin Mantle", "qty": 1, "type": "armor", "desc": "Cured mantle (+2 Defense AC)."},
            {"name": "Blood Vial", "qty": 2, "type": "consumable", "desc": "Restores 10 HP, +10 Corruption."},
        ],
    },
    "tyranid_lictor": {
        "name": "Tyranid Vanguard (Lictor)",
        "title": "The Shadow That Feeds",
        "lore": "A vanguard bioform separated from the Hive Mind. Stalk, ambush, and feed.",
        "stats": {"BRAWN": 14, "AGILITY": 17, "LORE": 10, "WILL": 13},
        "max_hp": 26,
        "max_sanity": 65,
        "passive": "Chameleonic Skin: +3 modifier to AGILITY checks.",
        "starting_inventory": [
            {"name": "Mantis-Claw Talons", "qty": 1, "type": "weapon", "desc": "Rending monomolecular claws."},
            {"name": "Chitin Carapace", "qty": 1, "type": "armor", "desc": "Living biological armor (+2 Defense AC)."},
            {"name": "Feeder Tendril (Biomass)", "qty": 3, "type": "consumable", "desc": "Consume biomass (+7 HP)."},
        ],
    },
    "necron_awakened": {
        "name": "Awakened Necron",
        "title": "Fragment of the Infinite",
        "lore": "Awoke prematurely beneath Tertius with corroded memory and an intact Gauss Flayer.",
        "stats": {"BRAWN": 14, "AGILITY": 9, "LORE": 16, "WILL": 16},
        "max_hp": 32,
        "max_sanity": 50,
        "passive": "Living Metal: Regenerate 2 HP per turn automatically.",
        "starting_inventory": [
            {"name": "Gauss Flayer", "qty": 1, "type": "weapon", "desc": "Strips matter at the molecular level."},
            {"name": "Necrodermis Frame", "qty": 1, "type": "armor", "desc": "Living metal body (+2 Defense AC)."},
            {"name": "Repair Scarabs", "qty": 2, "type": "consumable", "desc": "Restores 9 HP and mends an injury."},
        ],
    },
}

WORLD_LORE: Dict[str, Dict[str, str]] = {
    "The World of Hive City Tertius": {
        "Hive City Tertius — Overview": (
            "**Hive City Tertius** rises ten kilometers into a soot-choked sky across ten thousand levels of "
            "hab-blocks, rotting manufactorums, and flooded underhive crypts."
        ),
        "The Underhive & Sump-Slums": (
            "Below Hab-Level 500 lies a lightless labyrinth of collapsed corridors, toxic sumps, and forgotten shrines."
        ),
    },
    "The Bestiary — Creatures of the Dark": {
        "Zone I–II — Cultists & Stranded Survivors": "Zealots, deserters, and desperate survivors hiding among the ruins.",
        "Zone III — Apex Hunters": "Genestealer hybrids, Plague-Ogryns, and Necromundan spiders stalking the deep dark.",
        "Zone IV — Final Bosses": "Arch-Patriarch Vael'gor, Xar'thak the Brass Fiend, The Hollow Choir, and Lord Morbus.",
    },
}


# ---------------------------------------------------------------------------
# Temporary SQLite Session Database Layer
# ---------------------------------------------------------------------------

def _get_db() -> sqlite3.Connection:
    conn = st.session_state.get("db_conn")
    if conn is None:
        conn = sqlite3.connect(":memory:", check_same_thread=False)
        conn.row_factory = sqlite3.Row
        _create_tables(conn)
        st.session_state.db_conn = conn
    return conn


def _create_tables(conn: sqlite3.Connection) -> None:
    cur = conn.cursor()
    cur.executescript("""
        CREATE TABLE IF NOT EXISTS session_meta (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            session_id TEXT,
            game_initialized INTEGER DEFAULT 0,
            turn_counter INTEGER DEFAULT 0,
            max_turns INTEGER DEFAULT 50,
            campaign_act INTEGER DEFAULT 1,
            location_id TEXT DEFAULT 'catacombs',
            zone_index INTEGER DEFAULT 0,
            zone_name TEXT DEFAULT '',
            current_location TEXT,
            location_desc TEXT,
            threat_level TEXT,
            game_status TEXT DEFAULT 'ACTIVE',
            end_reason TEXT DEFAULT ''
        );

        CREATE TABLE IF NOT EXISTS player_state (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            data_json TEXT
        );

        CREATE TABLE IF NOT EXISTS entities (
            entity_key TEXT PRIMARY KEY,
            name TEXT,
            role TEXT,
            act_spawn INTEGER,
            hp INTEGER,
            max_hp INTEGER,
            armor_dc INTEGER,
            atk_bonus INTEGER DEFAULT 4,
            dmg_min INTEGER,
            dmg_max INTEGER,
            status TEXT,
            description TEXT,
            gift_given INTEGER DEFAULT 0,
            gift_item_json TEXT,
            drop_loot_json TEXT
        );

        CREATE TABLE IF NOT EXISTS chat_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            role TEXT,
            content TEXT,
            timestamp TEXT,
            roll_json TEXT
        );
    """)
    conn.commit()


def wipe_temp_db() -> None:
    conn = st.session_state.get("db_conn")
    if conn is not None:
        try:
            conn.executescript("""
                DROP TABLE IF EXISTS chat_history;
                DROP TABLE IF EXISTS entities;
                DROP TABLE IF EXISTS player_state;
                DROP TABLE IF EXISTS session_meta;
            """)
            conn.commit()
            conn.close()
        except Exception:
            pass
    st.session_state.db_conn = None


# ---------------------------------------------------------------------------
# Session Initialization & Lifecycle
# ---------------------------------------------------------------------------

def init_session_state(force_reset: bool = False) -> None:
    if force_reset:
        wipe_temp_db()
        st.session_state.game_initialized = False
        st.session_state.last_api_error = ""
        st.session_state.api_key_override = st.session_state.get("api_key_override", "")

    for k, default in [
        ("game_initialized", False),
        ("last_api_error", ""),
        ("api_key_override", ""),
        ("selected_gemini_model", "Auto (Fastest)"),
        ("last_api_latency_ms", 0),
    ]:
        if k not in st.session_state:
            st.session_state[k] = default

    _get_db()


def create_character(
    name: str,
    faction_id: str,
    starting_location_id: str = "catacombs",
    custom_stats: Optional[Dict[str, int]] = None,
) -> Dict[str, Any]:
    wipe_temp_db()
    conn = _get_db()
    cur = conn.cursor()

    faction = FACTIONS.get(faction_id, FACTIONS["grave_warden"])
    loc = STARTING_LOCATIONS.get(starting_location_id, STARTING_LOCATIONS["catacombs"])
    zones = LOCATION_ZONES.get(starting_location_id, LOCATION_ZONES["catacombs"])
    first_zone = zones[0]
    stats = dict(custom_stats) if custom_stats else dict(faction["stats"])

    char = {
        "name": name.strip() or "The Wanderer",
        "archetype_id": faction_id,
        "archetype_name": faction["name"],
        "title": faction["title"],
        "lore": faction["lore"],
        "stats": stats,
        "hp": faction["max_hp"],
        "max_hp": faction["max_hp"],
        "sanity": faction["max_sanity"],
        "max_sanity": faction["max_sanity"],
        "corruption": 0,
        "max_corruption": 100,
        "temp_ac_bonus": 0,
        "inventory": [dict(item) for item in faction["starting_inventory"]],
        "injuries": [],
        "afflictions": [],
        "passive": faction["passive"],
        "is_alive": True,
        "is_insane": False,
    }

    session_id = datetime.now().strftime("RUN-%Y%m%d-%H%M%S")
    cur.execute(
        """
        INSERT OR REPLACE INTO session_meta
        (id, session_id, game_initialized, turn_counter, max_turns, campaign_act,
         location_id, zone_index, zone_name, current_location, location_desc, threat_level, game_status, end_reason)
        VALUES (1, ?, 1, 0, ?, 1, ?, 0, ?, ?, ?, ?, 'ACTIVE', '')
        """,
        (
            session_id,
            MAX_SESSION_ACTIONS,
            starting_location_id,
            first_zone["name"],
            loc["name"],
            first_zone["desc"],
            first_zone["threat"],
        ),
    )

    cur.execute(
        "INSERT OR REPLACE INTO player_state (id, data_json) VALUES (1, ?)",
        (json.dumps(char),),
    )

    cast = LOCATION_CASTS.get(starting_location_id, LOCATION_CASTS["catacombs"])
    for ent in cast:
        cur.execute(
            """
            INSERT INTO entities
            (entity_key, name, role, act_spawn, hp, max_hp, armor_dc, atk_bonus,
             dmg_min, dmg_max, status, description, gift_given, gift_item_json, drop_loot_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)
            """,
            (
                ent["entity_key"],
                ent["name"],
                ent["role"],
                ent["act_spawn"],
                ent["hp"],
                ent["max_hp"],
                ent["armor_dc"],
                ent.get("atk_bonus", 4),
                ent["dmg_min"],
                ent["dmg_max"],
                ent["status"],
                ent["description"],
                json.dumps(ent["gift_item"]) if ent.get("gift_item") else None,
                json.dumps(ent["drop_loot"]) if ent.get("drop_loot") else None,
            ),
        )

    conn.commit()
    st.session_state.game_initialized = True
    st.session_state.last_api_error = ""
    return char


# ---------------------------------------------------------------------------
# Database Getters & Updaters
# ---------------------------------------------------------------------------

def get_session_meta() -> Dict[str, Any]:
    conn = _get_db()
    row = conn.execute("SELECT * FROM session_meta WHERE id = 1").fetchone()
    if not row:
        return {
            "session_id": "NONE",
            "game_initialized": 0,
            "turn_counter": 0,
            "max_turns": MAX_SESSION_ACTIONS,
            "campaign_act": 1,
            "location_id": "catacombs",
            "zone_index": 0,
            "zone_name": "Outer Threshold",
            "current_location": "The Ruins",
            "location_desc": "",
            "threat_level": "Unsettling",
            "game_status": "ACTIVE",
            "end_reason": "",
        }
    return dict(row)


def update_session_meta(**kwargs: Any) -> None:
    if not kwargs:
        return
    conn = _get_db()
    cols = ", ".join(f"{k} = ?" for k in kwargs.keys())
    vals = list(kwargs.values())
    conn.execute(f"UPDATE session_meta SET {cols} WHERE id = 1", vals)
    conn.commit()


def get_character() -> Optional[Dict[str, Any]]:
    conn = _get_db()
    row = conn.execute("SELECT data_json FROM player_state WHERE id = 1").fetchone()
    return json.loads(row["data_json"]) if row else None


def save_character(char: Dict[str, Any]) -> None:
    conn = _get_db()
    conn.execute(
        "INSERT OR REPLACE INTO player_state (id, data_json) VALUES (1, ?)",
        (json.dumps(char),),
    )
    conn.commit()


def get_entities() -> List[Dict[str, Any]]:
    conn = _get_db()
    rows = conn.execute("SELECT * FROM entities ORDER BY act_spawn ASC, entity_key ASC").fetchall()
    result = []
    for r in rows:
        item = dict(r)
        item["gift_item"] = json.loads(item["gift_item_json"]) if item.get("gift_item_json") else None
        item["drop_loot"] = json.loads(item["drop_loot_json"]) if item.get("drop_loot_json") else None
        result.append(item)
    return result


def sync_entities(entities: List[Dict[str, Any]]) -> None:
    conn = _get_db()
    cur = conn.cursor()
    for ent in entities:
        cur.execute(
            """
            UPDATE entities
            SET hp = ?, status = ?, gift_given = ?
            WHERE entity_key = ?
            """,
            (ent["hp"], ent["status"], int(ent.get("gift_given", 0)), ent["entity_key"]),
        )
    conn.commit()


def add_story_entry(
    role: str,
    content: str,
    roll_result: Optional[Dict[str, Any]] = None,
) -> None:
    conn = _get_db()
    conn.execute(
        "INSERT INTO chat_history (role, content, timestamp, roll_json) VALUES (?, ?, ?, ?)",
        (
            role,
            content,
            datetime.now().strftime("%H:%M:%S"),
            json.dumps(roll_result) if roll_result else None,
        ),
    )
    conn.commit()


def get_full_chat_history() -> List[Dict[str, Any]]:
    conn = _get_db()
    rows = conn.execute("SELECT * FROM chat_history ORDER BY id ASC").fetchall()
    result = []
    for r in rows:
        item = dict(r)
        item["roll"] = json.loads(item["roll_json"]) if item.get("roll_json") else None
        result.append(item)
    return result


# ---------------------------------------------------------------------------
# Vitals & Rucksack Inventory Management
# ---------------------------------------------------------------------------

def apply_damage(amount: int, source: str = "") -> Tuple[int, Optional[Dict[str, str]], bool]:
    char = get_character()
    if not char:
        return 0, None, False

    if "Grave Warden" in char.get("archetype_name", "") and amount > 2:
        amount = max(1, amount - 2)

    actual_dmg = max(1, amount)
    char["hp"] = max(0, char["hp"] - actual_dmg)

    injury_gained = None
    if actual_dmg >= 8 or (0 < char["hp"] <= char["max_hp"] * 0.25):
        if len(char["injuries"]) < 4:
            new_inj = roll_grim_injury()
            if new_inj["name"] not in [i["name"] for i in char["injuries"]]:
                char["injuries"].append(new_inj)
                injury_gained = new_inj

    is_fatal = False
    if char["hp"] <= 0:
        char["is_alive"] = False
        is_fatal = True
        update_session_meta(
            game_status="DEFEAT",
            end_reason=f"Slain in battle ({source or 'Mortal Wounds'}).",
        )

    save_character(char)
    return char["hp"], injury_gained, is_fatal


def apply_healing(amount: int) -> int:
    char = get_character()
    if not char:
        return 0
    char["hp"] = min(char["max_hp"], char["hp"] + amount)
    if char["hp"] > 0:
        char["is_alive"] = True
    save_character(char)
    return char["hp"]


def apply_sanity_loss(amount: int, source: str = "") -> Tuple[int, Optional[Dict[str, str]], bool]:
    char = get_character()
    if not char:
        return 0, None, False

    actual_loss = max(1, amount)
    char["sanity"] = max(0, char["sanity"] - actual_loss)

    affliction_gained = None
    if actual_loss >= 12 or (0 < char["sanity"] <= char["max_sanity"] * 0.3):
        if len(char["afflictions"]) < 4:
            new_aff = roll_madness_affliction()
            if new_aff["name"] not in [a["name"] for a in char["afflictions"]]:
                char["afflictions"].append(new_aff)
                affliction_gained = new_aff

    is_mad = False
    if char["sanity"] <= 0:
        char["is_insane"] = True
        is_mad = True
        update_session_meta(
            game_status="DEFEAT",
            end_reason="Your mind shattered under the psychic weight of the Warp.",
        )

    save_character(char)
    return char["sanity"], affliction_gained, is_mad


def apply_sanity_gain(amount: int) -> int:
    char = get_character()
    if not char:
        return 0
    char["sanity"] = min(char["max_sanity"], char["sanity"] + amount)
    if char["sanity"] > 0:
        char["is_insane"] = False
    save_character(char)
    return char["sanity"]


def add_inventory_item(
    item_or_name: Union[str, Dict[str, Any]],
    qty: int = 1,
    item_type: str = "consumable",
    desc: str = "",
) -> None:
    """Adds a string item or rich item dict to the player's Rucksack immediately."""
    char = get_character()
    if not char:
        return

    if isinstance(item_or_name, dict):
        name = item_or_name["name"]
        qty = item_or_name.get("qty", 1)
        item_type = item_or_name.get("type", "consumable")
        desc = item_or_name.get("desc", "")
    else:
        name = item_or_name

    for item in char["inventory"]:
        if item["name"].lower() == name.lower():
            item["qty"] = item.get("qty", 1) + qty
            save_character(char)
            return

    char["inventory"].append({
        "name": name,
        "qty": qty,
        "type": item_type,
        "desc": desc or f"Recovered field supply: {name}",
    })
    save_character(char)


# ---------------------------------------------------------------------------
# Save / Load & Reset
# ---------------------------------------------------------------------------

def export_save_json() -> str:
    payload = {
        "session_meta": get_session_meta(),
        "character": get_character(),
        "entities": get_entities(),
        "chat_history": get_full_chat_history(),
        "saved_at": datetime.now().isoformat(),
    }
    return json.dumps(payload, indent=2)


def import_save_json(json_str: str) -> bool:
    try:
        data = json.loads(json_str)
        if not data.get("character") or not data.get("session_meta"):
            return False
        wipe_temp_db()
        conn = _get_db()
        cur = conn.cursor()

        meta = data["session_meta"]
        cur.execute(
            """
            INSERT INTO session_meta
            (id, session_id, game_initialized, turn_counter, max_turns, campaign_act,
             location_id, zone_index, zone_name, current_location, location_desc, threat_level, game_status, end_reason)
            VALUES (1, ?, 1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                meta.get("session_id", "RESTORED"),
                meta.get("turn_counter", 1),
                meta.get("max_turns", MAX_SESSION_ACTIONS),
                meta.get("campaign_act", 1),
                meta.get("location_id", "catacombs"),
                meta.get("zone_index", 0),
                meta.get("zone_name", "Outer Threshold"),
                meta.get("current_location", "The Ruins"),
                meta.get("location_desc", ""),
                meta.get("threat_level", "Dire"),
                meta.get("game_status", "ACTIVE"),
                meta.get("end_reason", ""),
            ),
        )
        cur.execute(
            "INSERT INTO player_state (id, data_json) VALUES (1, ?)",
            (json.dumps(data["character"]),),
        )
        for ent in data.get("entities", []):
            cur.execute(
                """
                INSERT INTO entities
                (entity_key, name, role, act_spawn, hp, max_hp, armor_dc, atk_bonus,
                 dmg_min, dmg_max, status, description, gift_given, gift_item_json, drop_loot_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ent["entity_key"], ent["name"], ent["role"], ent["act_spawn"],
                    ent["hp"], ent["max_hp"], ent["armor_dc"], ent.get("atk_bonus", 4),
                    ent["dmg_min"], ent["dmg_max"], ent["status"], ent["description"],
                    int(ent.get("gift_given", 0)),
                    json.dumps(ent["gift_item"]) if ent.get("gift_item") else None,
                    json.dumps(ent["drop_loot"]) if ent.get("drop_loot") else None,
                ),
            )
        for entry in data.get("chat_history", []):
            cur.execute(
                "INSERT INTO chat_history (role, content, timestamp, roll_json) VALUES (?, ?, ?, ?)",
                (
                    entry["role"],
                    entry["content"],
                    entry.get("timestamp", ""),
                    json.dumps(entry["roll"]) if entry.get("roll") else None,
                ),
            )
        conn.commit()
        st.session_state.game_initialized = True
        return True
    except Exception:
        return False


def reset_game() -> None:
    init_session_state(force_reset=True)