"""
state_manager.py - Temporary SQLite Session Database & Persistence Manager
Creates a dedicated in-memory SQLite database per play session to track:
  1. session_meta (actions used out of 50, act, location, threat, ACTIVE/VICTORY/DEFEAT)
  2. player_state (character sheet, vitals, inventory, injuries, afflictions)
  3. entities (3-4 tracked allies, enemies, and final boss with live HP & status)
  4. chat_history (complete unclipped session transcript)
Wipes and closes the temporary database automatically when the session ends or resets.
"""

import json
import sqlite3
from datetime import datetime
from typing import Dict, List, Optional, Tuple, Any
import streamlit as st

from mechanics import (
    STARTING_LOCATIONS,
    LOCATION_CASTS,
    roll_grim_injury,
    roll_madness_affliction,
)

MAX_SESSION_ACTIONS = 50

# ---------------------------------------------------------------------------
# Factions / Origins (Character Creation Selection)
# ---------------------------------------------------------------------------

FACTIONS: Dict[str, Dict[str, Any]] = {
    "grave_warden": {
        "name": "Grave Warden",
        "title": "Keeper of the Cold Crypts",
        "lore": (
            "Hardened by decades guarding desecrated burial vaults against ghoul-raids, "
            "corpse-thieves, and the restless dead. Wears heavy pitted iron plate forged "
            "from melted-down sarcophagi. Speaks little, hits hard, and sleeps standing up "
            "so the dead can never catch him lying down."
        ),
        "stats": {"BRAWN": 15, "AGILITY": 10, "LORE": 9, "WILL": 12},
        "max_hp": 30,
        "max_sanity": 65,
        "passive": "Unyielding Bulk: Ignore the first 2 points of physical damage from any single attack.",
        "starting_inventory": [
            {"name": "Notched Greatsword", "qty": 1, "type": "weapon", "desc": "A two-handed blade chipped from bone and iron."},
            {"name": "Pitted Iron Mail", "qty": 1, "type": "armor", "desc": "Rust-mottled mail that squeaks with each breath."},
            {"name": "Coarse Bandages", "qty": 3, "type": "consumable", "desc": "Boiled linen strips; staunches bleeding and heals 6-9 HP."},
            {"name": "Gravedigger's Lantern", "qty": 1, "type": "tool", "desc": "Burns noxious whale oil, warding shadows."},
        ],
    },
    "flagellant": {
        "name": "Penitent Flagellant",
        "title": "Vessel of Torment",
        "lore": (
            "Believes pain is the only true shield against the abyss. Chains of barbed "
            "iron wrap every limb, each link inscribed with a prayer of atonement. Wounds "
            "strengthen their fanatic zeal, turning agony into lethal fervor."
        ),
        "stats": {"BRAWN": 13, "AGILITY": 11, "LORE": 8, "WILL": 17},
        "max_hp": 26,
        "max_sanity": 55,
        "passive": "Blood Penance: Gain +2 modifier to BRAWN checks whenever Current HP is below 50%.",
        "starting_inventory": [
            {"name": "Barbed Scourge", "qty": 1, "type": "weapon", "desc": "Heavy flail tipped with rusted iron teeth."},
            {"name": "Blood-Soaked Vestments", "qty": 1, "type": "armor", "desc": "Stiffened cloth covered in holy martyr scriptures."},
            {"name": "Martyr's Reliquary", "qty": 1, "type": "consumable", "desc": "Dispels 15 Sanity loss and reduces 15 Corruption."},
            {"name": "Salt Flask", "qty": 2, "type": "consumable", "desc": "Rubbed into fresh wounds; restores 12 Sanity at the cost of 3 HP."},
        ],
    },
    "hex_hunter": {
        "name": "Hex-Hunter",
        "title": "Inquisitorial Bloodhound",
        "lore": (
            "A relentless tracker trained by the Silver Tribunal to hunt witches, mutants, "
            "and eldritch heretics through pestilential marshes and rusted pipe-mazes."
        ),
        "stats": {"BRAWN": 11, "AGILITY": 16, "LORE": 14, "WILL": 13},
        "max_hp": 24,
        "max_sanity": 80,
        "passive": "Cold Insight: +2 modifier bonus on LORE checks to detect ambushes and traps.",
        "starting_inventory": [
            {"name": "Repeater Crossbow", "qty": 1, "type": "weapon", "desc": "Compact iron mechanism firing silver-tipped quarrels."},
            {"name": "Treated Leather Jerkin", "qty": 1, "type": "armor", "desc": "Boiled leather soaked in tallow and wolfsbane."},
            {"name": "Vial of Witching Oil", "qty": 2, "type": "consumable", "desc": "Ignites cold witch-fire on blades."},
            {"name": "Smoke Bomb", "qty": 2, "type": "consumable", "desc": "Choking sulfur shroud for tactical repositioning."},
        ],
    },
    "plague_doctor": {
        "name": "Plague Doctor",
        "title": "Scholar of Decay",
        "lore": (
            "An outcast alchemist from the ruined Scholam Biologis. Behind their raven-beak "
            "rebreather mask lies an obsession with rot, blights, and forbidden surgery."
        ),
        "stats": {"BRAWN": 8, "AGILITY": 12, "LORE": 17, "WILL": 14},
        "max_hp": 22,
        "max_sanity": 85,
        "passive": "Morbid Anatomy: Surgical precision against biological horrors.",
        "starting_inventory": [
            {"name": "Bone-Saw & Scalpel", "qty": 1, "type": "weapon", "desc": "Surgical steel dulled by amputations and autopsy."},
            {"name": "Waxed Raven Robe", "qty": 1, "type": "armor", "desc": "Heavy canvas impregnated with beeswax and camphor."},
            {"name": "Leech Jar", "qty": 2, "type": "consumable", "desc": "Bloodsucking leeches that restore 6 HP and purge Rot."},
            {"name": "Laudanum Tincture", "qty": 2, "type": "consumable", "desc": "Opium extract in grain alcohol. Restores 20 Sanity."},
        ],
    },
    "rat_catcher": {
        "name": "Gutter Rat-Catcher",
        "title": "Denizen of the Under-Sewer",
        "lore": (
            "Scavenged the corpse-choked underbelly of ruined spires for decades. Nobody "
            "survives the dark sump tunnels better than them."
        ),
        "stats": {"BRAWN": 10, "AGILITY": 17, "LORE": 13, "WILL": 11},
        "max_hp": 24,
        "max_sanity": 75,
        "passive": "Sewer Instincts: Unmatched reflexes in cramped dark corridors.",
        "starting_inventory": [
            {"name": "Rusted Cleaver & Sling", "qty": 1, "type": "weapon", "desc": "Butcher's tool and a leather pouch of lead weights."},
            {"name": "Patchwork Hide Tunic", "qty": 1, "type": "armor", "desc": "Sewn together from sewer vermin hides."},
            {"name": "Stale Rations", "qty": 4, "type": "consumable", "desc": "Salted hardtack and dried offal. Heals 5 HP."},
            {"name": "Lockpick Spikes", "qty": 1, "type": "tool", "desc": "Bent needle-files for prying open rusted locks."},
        ],
    },
    "astra_militarum": {
        "name": "Astra Militarum Deserter",
        "title": "Guardsman Without a Regiment",
        "lore": (
            "Once a rank-and-file trooper in the 47th Tertius Planetary Defence Force. When the regiment "
            "was ordered into a suicide charge against a Genestealer nest without support, you broke and ran."
        ),
        "stats": {"BRAWN": 13, "AGILITY": 13, "LORE": 11, "WILL": 12},
        "max_hp": 28,
        "max_sanity": 70,
        "passive": "Drilled Discipline: Veteran ranged marksmanship and tactical cover awareness.",
        "starting_inventory": [
            {"name": "Kantrael-Pattern Lasgun", "qty": 1, "type": "weapon", "desc": "Standard-issue Imperial laser rifle."},
            {"name": "Scarred Flak Armor", "qty": 1, "type": "armor", "desc": "Battered plasteel-and-ceramite vest."},
            {"name": "Stimm-Pack", "qty": 2, "type": "consumable", "desc": "Military-grade combat stimulant. Restores 9 HP."},
            {"name": "Frag Grenade", "qty": 1, "type": "consumable", "desc": "Imperial fragmentation grenade."},
        ],
    },
    "underhive_scum": {
        "name": "Underhive Scum",
        "title": "Hive-Born Survivor",
        "lore": (
            "Born in a hab-coffin so small you couldn't stand upright until age twelve. "
            "You learned two things: how to fight dirty, and how to disappear."
        ),
        "stats": {"BRAWN": 11, "AGILITY": 15, "LORE": 14, "WILL": 10},
        "max_hp": 24,
        "max_sanity": 68,
        "passive": "Street Cunning: +2 modifier to LORE checks when scavenging or spotting ambushes.",
        "starting_inventory": [
            {"name": "Stub Autopistol", "qty": 1, "type": "weapon", "desc": "Crude, loud, devastating at close range."},
            {"name": "Mesh-Weave Vest", "qty": 1, "type": "armor", "desc": "Lightweight underlayer of woven plasteel fiber."},
            {"name": "Stale Rations", "qty": 3, "type": "consumable", "desc": "Corpse-starch nutrient bars. Heals 5 HP."},
            {"name": "Pry-Bar", "qty": 1, "type": "tool", "desc": "Iron lever for sealed hatches and skulls."},
        ],
    },
    "ork_freebooter": {
        "name": "Ork Freebooter",
        "title": "Da Biggest Lad in Da Underhive",
        "lore": (
            "A rogue Ork Boy separated from his warband during a botched boarding action. "
            "Understands that the biggest, loudest choppa wins every argument."
        ),
        "stats": {"BRAWN": 18, "AGILITY": 8, "LORE": 6, "WILL": 14},
        "max_hp": 35,
        "max_sanity": 55,
        "passive": "WAAAGH! Momentum: Brutal raw strength in close-quarters melee.",
        "starting_inventory": [
            {"name": "Choppa (Massive)", "qty": 1, "type": "weapon", "desc": "A cleaver the size of a man's torso."},
            {"name": "Scrap-Plate Armor", "qty": 1, "type": "armor", "desc": "Bolted-together junk metal."},
            {"name": "Squig-Meat Chunk", "qty": 3, "type": "consumable", "desc": "Raw alien meat. Heals 5 HP."},
            {"name": "Stikkbomb", "qty": 2, "type": "consumable", "desc": "Orky grenade of dubious manufacture."},
        ],
    },
    "chaos_heretic": {
        "name": "Chaos Heretic (Khorne)",
        "title": "Blood-Sworn of the Skull Throne",
        "lore": (
            "A devoted servant of the Blood God. The screaming in your skull only stops "
            "when your chainaxe is singing."
        ),
        "stats": {"BRAWN": 16, "AGILITY": 12, "LORE": 7, "WILL": 15},
        "max_hp": 28,
        "max_sanity": 50,
        "passive": "Blood for the Blood God: Killing blows restore 3 HP and add +5 Corruption.",
        "starting_inventory": [
            {"name": "Warp-Tainted Chainaxe", "qty": 1, "type": "weapon", "desc": "Motorized teeth glowing with Warp-fire."},
            {"name": "Flayed-Skin Mantle", "qty": 1, "type": "armor", "desc": "Cured human skin stitched into a cloak."},
            {"name": "Blood Vial", "qty": 2, "type": "consumable", "desc": "Sacrificial blood. Restores 10 HP, adds +10 Corruption."},
        ],
    },
    "tyranid_lictor": {
        "name": "Tyranid Vanguard (Lictor)",
        "title": "The Shadow That Feeds",
        "lore": (
            "A vanguard bioform of the Great Devourer separated from the Hive Mind. "
            "Infiltrate, eliminate apex prey, and consume biomass."
        ),
        "stats": {"BRAWN": 14, "AGILITY": 17, "LORE": 10, "WILL": 13},
        "max_hp": 26,
        "max_sanity": 65,
        "passive": "Chameleonic Skin: +3 modifier to AGILITY checks when ambushing or evading.",
        "starting_inventory": [
            {"name": "Mantis-Claw Talons", "qty": 1, "type": "weapon", "desc": "Rending claws of monomolecular chitin."},
            {"name": "Chitin Carapace", "qty": 1, "type": "armor", "desc": "Living biological plate armor."},
            {"name": "Feeder Tendril (Biomass)", "qty": 3, "type": "consumable", "desc": "Consume biomass to restore 7 HP."},
        ],
    },
    "necron_awakened": {
        "name": "Awakened Necron",
        "title": "Fragment of the Infinite",
        "lore": (
            "A Necron Warrior who awoke prematurely from a tomb-vault beneath Tertius. "
            "Sixty million years of sleep have corroded your memory, but not your Gauss Flayer."
        ),
        "stats": {"BRAWN": 14, "AGILITY": 9, "LORE": 16, "WILL": 16},
        "max_hp": 32,
        "max_sanity": 50,
        "passive": "Living Metal: Regenerate 2 HP per turn automatically.",
        "starting_inventory": [
            {"name": "Gauss Flayer", "qty": 1, "type": "weapon", "desc": "Strips matter at the molecular level."},
            {"name": "Necrodermis Frame", "qty": 1, "type": "armor", "desc": "Self-repairing living metal body."},
            {"name": "Repair Scarabs", "qty": 2, "type": "consumable", "desc": "Micro-constructs restoring 9 HP and mending injuries."},
        ],
    },
}

# ---------------------------------------------------------------------------
# World Lore Expansion — Comprehensive Multi-Section Codex
# ---------------------------------------------------------------------------

WORLD_LORE: Dict[str, Dict[str, str]] = {
    "The World of Hive City Tertius": {
        "Hive City Tertius — Overview": (
            "**Hive City Tertius** squats upon the blighted continent of Ashek Primus like a rusted iron tumor "
            "rising ten kilometers into a sky permanently choked with soot, acid rain, and the greasy exhaust "
            "of ten thousand promethium refineries. Ten thousand levels of corroded hab-blocks, collapsed "
            "manufactorums, and flooded underhives stacked upon one another in a vertical necropolis."
        ),
        "The Upper Spires — Gilded Decay": (
            "The **Upper Spires** occupy the top two hundred levels of the hive, sealed behind adamantine "
            "bulkheads and automated turret grids. The merchant-noble houses rule through the **Conclave of Iron**, "
            "viewing the billions below them as expendable biomass."
        ),
        "The Mid-Hive — Perpetual Warzone": (
            "The **Mid-Hive** encompasses four thousand levels of contested, crumbling infrastructure where "
            "the **Iron Fang Cartel**, **Corpse-Starch Guild**, and **Red Cog Mechanists** wage perpetual war."
        ),
        "The Underhive & Sump-Slums — Lightless Abyss": (
            "Below Hab-Level 500 lies a lightless labyrinth of collapsed corridors, flooded industrial sumps, "
            "and forgotten crypts where toxic effluent drains into luminescent chemical lakes."
        ),
    },
    "The Immaterium & Warp Corruption": {
        "The Warp & Corruption": (
            "In Tertius, centuries of unrecorded misery and dark rituals have worn the veil between realspace "
            "and the Immaterium paper-thin. Bulkheads weep dark blood and unshielded vox-casters murmur "
            "blasphemous coordinates."
        ),
        "The Four Dark Gods": (
            "**Khorne** (Lord of Rage & Slaughter), **Nurgle** (Lord of Decay & Plague), "
            "**Tzeentch** (Lord of Mutation & Sorcery), and **Slaanesh** (Lord of Excess & Obsession)."
        ),
    },
    "The Bestiary — Creatures of the Dark": {
        "ACT I — Cultists & Corrupted Guardsmen": (
            "Fanatical zealots draped in flayed hides and abandoned Planetary Defence Force troopers "
            "holding the upper tunnels with stub-pistols, cleavers, and lasguns."
        ),
        "ACT II — Genestealers, Plague-Ogryns & Spiders": (
            "Four-armed xenos brood-stalkers, nine-foot Nurgle-tainted Ogryns, and warhorse-sized "
            "Necromundan arachnids hunting through the lower sumps."
        ),
        "ACT III — Apex Bosses": (
            "**Arch-Patriarch Vael'gor**, **Xar'thak the Brass Fiend**, **The Hollow Choir**, and **Lord Morbus** — "
            "the apex horrors anchoring the nightmare of Tertius."
        ),
    },
}


# ---------------------------------------------------------------------------
# Temporary SQLite Session Database Layer
# ---------------------------------------------------------------------------

def _get_db() -> sqlite3.Connection:
    """Returns the active in-memory SQLite database for this session, creating tables if needed."""
    conn = st.session_state.get("db_conn")
    if conn is None:
        conn = sqlite3.connect(":memory:", check_same_thread=False)
        conn.row_factory = sqlite3.Row
        _create_tables(conn)
        st.session_state.db_conn = conn
    return conn


def _create_tables(conn: sqlite3.Connection) -> None:
    """Creates temporary session tables inside SQLite."""
    cur = conn.cursor()
    cur.executescript("""
        CREATE TABLE IF NOT EXISTS session_meta (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            session_id TEXT,
            game_initialized INTEGER DEFAULT 0,
            turn_counter INTEGER DEFAULT 0,
            max_turns INTEGER DEFAULT 50,
            campaign_act INTEGER DEFAULT 1,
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
            dmg_min INTEGER,
            dmg_max INTEGER,
            status TEXT,
            description TEXT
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
    """Deletes all tables and closes the temporary SQLite database when session ends/resets."""
    conn = st.session_state.get("db_conn")
    if conn is not None:
        try:
            cur = conn.cursor()
            cur.executescript("""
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
    """Initializes session state and temporary SQLite database."""
    if force_reset:
        wipe_temp_db()
        st.session_state.game_initialized = False
        st.session_state.last_api_error = ""
        st.session_state.api_key_override = st.session_state.get("api_key_override", "")

    if "game_initialized" not in st.session_state:
        st.session_state.game_initialized = False
    if "last_api_error" not in st.session_state:
        st.session_state.last_api_error = ""
    if "api_key_override" not in st.session_state:
        st.session_state.api_key_override = ""

    _get_db()


def create_character(
    name: str,
    faction_id: str,
    starting_location_id: str = "catacombs",
    custom_stats: Optional[Dict[str, int]] = None,
) -> Dict[str, Any]:
    """Wipes any old temporary DB, creates a fresh session DB, character, and 4 tracked entities."""
    wipe_temp_db()
    conn = _get_db()
    cur = conn.cursor()

    faction = FACTIONS.get(faction_id, FACTIONS["grave_warden"])
    loc = STARTING_LOCATIONS.get(starting_location_id, STARTING_LOCATIONS["catacombs"])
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
         current_location, location_desc, threat_level, game_status, end_reason)
        VALUES (1, ?, 1, 0, ?, 1, ?, ?, ?, 'ACTIVE', '')
        """,
        (session_id, MAX_SESSION_ACTIONS, loc["name"], loc["desc"], loc["threat"]),
    )

    cur.execute(
        "INSERT OR REPLACE INTO player_state (id, data_json) VALUES (1, ?)",
        (json.dumps(char),),
    )

    # Populate the 4 tracked entities (1 Ally, 2 Enemies, 1 Boss)
    cast = LOCATION_CASTS.get(starting_location_id, LOCATION_CASTS["catacombs"])
    for ent in cast:
        cur.execute(
            """
            INSERT INTO entities
            (entity_key, name, role, act_spawn, hp, max_hp, armor_dc, dmg_min, dmg_max, status, description)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                ent["entity_key"],
                ent["name"],
                ent["role"],
                ent["act_spawn"],
                ent["hp"],
                ent["max_hp"],
                ent["armor_dc"],
                ent["dmg_min"],
                ent["dmg_max"],
                ent["status"],
                ent["description"],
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
            "current_location": "The Ruins",
            "location_desc": "",
            "threat_level": "Dire",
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
    if not row:
        return None
    return json.loads(row["data_json"])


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
    return [dict(r) for r in rows]


def sync_entities(entities: List[Dict[str, Any]]) -> None:
    conn = _get_db()
    cur = conn.cursor()
    for ent in entities:
        cur.execute(
            """
            UPDATE entities
            SET hp = ?, status = ?
            WHERE entity_key = ?
            """,
            (ent["hp"], ent["status"], ent["entity_key"]),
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
# Vitals, Health & Sanity Mechanics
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
            end_reason=f"Slain in battle ({source or 'Mortal Wounds'}). Your bones join the sunken dead.",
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
            end_reason="Your mind shattered completely under the psychic weight of the Warp.",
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


def apply_corruption(amount: int) -> int:
    char = get_character()
    if not char:
        return 0
    char["corruption"] = min(char["max_corruption"], max(0, char["corruption"] + amount))
    save_character(char)
    return char["corruption"]


def add_inventory_item(name: str, qty: int = 1, item_type: str = "consumable", desc: str = "") -> None:
    char = get_character()
    if not char:
        return
    for item in char["inventory"]:
        if item["name"].lower() == name.lower():
            item["qty"] += qty
            save_character(char)
            return
    char["inventory"].append({
        "name": name,
        "qty": qty,
        "type": item_type,
        "desc": desc or f"Scavenged field supply: {name}",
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
             current_location, location_desc, threat_level, game_status, end_reason)
            VALUES (1, ?, 1, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                meta.get("session_id", "RESTORED"),
                meta.get("turn_counter", 1),
                meta.get("max_turns", MAX_SESSION_ACTIONS),
                meta.get("campaign_act", 1),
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
                (entity_key, name, role, act_spawn, hp, max_hp, armor_dc, dmg_min, dmg_max, status, description)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ent["entity_key"], ent["name"], ent["role"], ent["act_spawn"],
                    ent["hp"], ent["max_hp"], ent["armor_dc"], ent["dmg_min"],
                    ent["dmg_max"], ent["status"], ent["description"],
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
    """Wipes the temporary SQLite database and resets the app to character creation."""
    init_session_state(force_reset=True)