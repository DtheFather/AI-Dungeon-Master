"""
mechanics.py - Tabletop Rules, Terrain Zones, Dynamic Encounters & Reactive Combat
"""

import random
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple, Any

# ---------------------------------------------------------------------------
# Data Classes
# ---------------------------------------------------------------------------

@dataclass
class RollResult:
    stat_name: str
    die_roll: int
    modifier: int
    total: int
    dc: int
    success: bool
    is_crit_success: bool
    is_crit_fail: bool
    outcome_tier: str
    description: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "stat_name": self.stat_name,
            "die_roll": self.die_roll,
            "modifier": self.modifier,
            "total": self.total,
            "dc": self.dc,
            "success": self.success,
            "is_crit_success": self.is_crit_success,
            "is_crit_fail": self.is_crit_fail,
            "outcome_tier": self.outcome_tier,
            "description": self.description,
        }


# ---------------------------------------------------------------------------
# Starting Locations & 4-Stage Terrain Journeys
# ---------------------------------------------------------------------------

STARTING_LOCATIONS: Dict[str, Dict[str, str]] = {
    "catacombs": {
        "name": "The Sunken Catacombs of Saint Jude",
        "desc": "Flooded marble crypts choked with black stagnant water and ancient tallow smoke.",
        "threat": "Unsettling",
    },
    "gallows_village": {
        "name": "The Blighted Hab-Block of Mournfall",
        "desc": "A burned-out mid-hive slum strung with swaying chains and rusted overhead walkways.",
        "threat": "Unsettling",
    },
    "ashen_citadel": {
        "name": "The Ashen Foundry of the Crimson King",
        "desc": "A jagged iron bastille belching violet Warp-smoke over promethium vats and catwalks.",
        "threat": "Dire",
    },
    "weeping_mire": {
        "name": "The Sump-Slums of Weeping Mire",
        "desc": "A toxic bog of luminescent sludge, half-submerged pipes, and creaking refinery pontoons.",
        "threat": "Unsettling",
    },
}

LOCATION_ZONES: Dict[str, List[Dict[str, str]]] = {
    "catacombs": [
        {"name": "Flooded Ossuary Steps", "desc": "Knee-deep black water laps against cracked reliquary alcoves and drowned lanterns.", "threat": "Unsettling"},
        {"name": "The Bone-Choir Cloister", "desc": "Collapsed iron gates and blood-scrawled pillars echo with whispered hymns.", "threat": "Dire"},
        {"name": "Chitin-Webbed Cistern", "desc": "Dripping coolant pipes overhead conceal slick cocoons and claw-scarred masonry.", "threat": "Dire"},
        {"name": "Sunken Cathedral Sanctum", "desc": "A vast drowned nave lit by psychic frost where the apex horror waits on its bone throne.", "threat": "Mortal"},
    ],
    "gallows_village": [
        {"name": "Derelict Mag-Rail Platform", "desc": "Rusted carriages and shattered lumen-globes frame the approach into Mournfall.", "threat": "Unsettling"},
        {"name": "Barricaded Hab-Corridor", "desc": "Welded scrap-metal choke points smell of ozone, burnt las-cells, and wet ash.", "threat": "Dire"},
        {"name": "Collapsed Vat-Works", "desc": "Green spores drift over shattered steel girders and bloated chemical drums.", "threat": "Dire"},
        {"name": "The Burned Chapel Spire", "desc": "Freezing spectral flames coil around a blackened bell tower echoing with a hundred voices.", "threat": "Mortal"},
    ],
    "ashen_citadel": [
        {"name": "Promethium Intake Gate", "desc": "Hissing steam valves and soot-blackened gantries overlook rivers of burning sludge.", "threat": "Unsettling"},
        {"name": "The Slaughter-Kiln Floor", "desc": "Rusted meat-hooks sway above roaring furnaces and stained grating.", "threat": "Dire"},
        {"name": "Iron Cordon Security Deck", "desc": "Shattered blast doors and spent shotgun shells mark a brutal last stand.", "threat": "Dire"},
        {"name": "Altar of the Ruptured Flame", "desc": "Cracked containment coils spit lightning around a bleeding obsidian tear in reality.", "threat": "Mortal"},
    ],
    "weeping_mire": [
        {"name": "Rusted Refinery Pontoons", "desc": "Slick iron walkways creak over glowing chemical eddies and tangled pipework.", "threat": "Unsettling"},
        {"name": "Sump-Pipe Spillway", "desc": "Corrosive runoff pours from gaping drainage culverts scarred by mutant claws.", "threat": "Dire"},
        {"name": "The Webbed Pump-Station", "desc": "Monofilament silk stretches between silent turbines high above the bog.", "threat": "Dire"},
        {"name": "Boiling Cauldron Basin", "desc": "Pestilent fog rises from a sunken lake as a rusted plague-bell tolls in the dark.", "threat": "Mortal"},
    ],
}

# All entities begin HIDDEN and appear organically as the player journeys through terrain zones!
LOCATION_CASTS: Dict[str, List[Dict[str, Any]]] = {
    "catacombs": [
        {
            "entity_key": "ally_1",
            "name": "Sister Vespera (Wounded Hospitaller)",
            "role": "ally",
            "act_spawn": 1,
            "hp": 18, "max_hp": 18, "armor_dc": 11, "atk_bonus": 3, "dmg_min": 3, "dmg_max": 5,
            "status": "hidden",
            "description": "Sheltering inside a cracked ossuary alcove with a laspistol and blessed medical supplies.",
            "gift_item": {"name": "Blessed Bandages", "qty": 1, "type": "consumable", "desc": "Sanctified field dressings from Sister Vespera (+7-10 HP)."},
            "drop_loot": None,
        },
        {
            "entity_key": "enemy_1",
            "name": "Malakor the Flayed (Cultist Bone-Chanter)",
            "role": "enemy",
            "act_spawn": 1,
            "hp": 22, "max_hp": 22, "armor_dc": 12, "atk_bonus": 4, "dmg_min": 4, "dmg_max": 7,
            "status": "hidden",
            "description": "Draped in tanned hide, stalking the cloister with a jagged ritual cleaver.",
            "gift_item": None,
            "drop_loot": {"name": "Laudanum Tincture", "qty": 1, "type": "consumable", "desc": "Looted opium vial (+20 Sanity)."},
        },
        {
            "entity_key": "enemy_2",
            "name": "Subject IX-4 (Chitinous Brood-Stalker)",
            "role": "enemy",
            "act_spawn": 2,
            "hp": 32, "max_hp": 32, "armor_dc": 13, "atk_bonus": 5, "dmg_min": 5, "dmg_max": 9,
            "status": "hidden",
            "description": "A four-armed xenos hybrid clinging to ceiling pipes with monomolecular claws.",
            "gift_item": None,
            "drop_loot": {"name": "Stimm-Pack", "qty": 1, "type": "consumable", "desc": "Salvaged combat stimulant (+9 HP)."},
        },
        {
            "entity_key": "boss_1",
            "name": "Arch-Patriarch Vael'gor",
            "role": "boss",
            "act_spawn": 3,
            "hp": 48, "max_hp": 48, "armor_dc": 14, "atk_bonus": 6, "dmg_min": 7, "dmg_max": 12,
            "status": "hidden",
            "description": "The psychic xenos overlord of the sunken cathedral, radiating crushing dread.",
            "gift_item": None,
            "drop_loot": None,
        },
    ],
    "gallows_village": [
        {
            "entity_key": "ally_1",
            "name": "Kaelen 'Two-Fingers' (Sump Scavenger)",
            "role": "ally",
            "act_spawn": 1,
            "hp": 16, "max_hp": 16, "armor_dc": 11, "atk_bonus": 3, "dmg_min": 3, "dmg_max": 5,
            "status": "hidden",
            "description": "A wiry tunnel-rat perched in a collapsed mag-rail car with a salvaged long-las.",
            "gift_item": {"name": "Frag Grenade", "qty": 1, "type": "consumable", "desc": "Kaelen's spare explosive (deals 10-14 DMG to active foes)."},
            "drop_loot": None,
        },
        {
            "entity_key": "enemy_1",
            "name": "Sergeant Vane (Corrupted PDF Deserter)",
            "role": "enemy",
            "act_spawn": 1,
            "hp": 24, "max_hp": 24, "armor_dc": 12, "atk_bonus": 4, "dmg_min": 4, "dmg_max": 7,
            "status": "hidden",
            "description": "Armored in scarred flak-plate, firing violet Warp-tainted las-bolts.",
            "gift_item": None,
            "drop_loot": {"name": "Stimm-Pack", "qty": 1, "type": "consumable", "desc": "Imperial combat stimulant (+9 HP)."},
        },
        {
            "entity_key": "enemy_2",
            "name": "Gorgoroth the Bloated (Plague-Ogryn)",
            "role": "enemy",
            "act_spawn": 2,
            "hp": 36, "max_hp": 36, "armor_dc": 13, "atk_bonus": 5, "dmg_min": 6, "dmg_max": 10,
            "status": "hidden",
            "description": "A nine-foot wall of rotting muscle swinging a reinforced iron girder.",
            "gift_item": None,
            "drop_loot": {"name": "Martyr's Reliquary", "qty": 1, "type": "consumable", "desc": "Restores 15 Sanity and purges 15 Corruption."},
        },
        {
            "entity_key": "boss_1",
            "name": "The Hollow Choir (Warp-Gheist)",
            "role": "boss",
            "act_spawn": 3,
            "hp": 46, "max_hp": 46, "armor_dc": 14, "atk_bonus": 6, "dmg_min": 7, "dmg_max": 12,
            "status": "hidden",
            "description": "A shrieking gestalt of burned hivers floating in freezing spectral fire.",
            "gift_item": None,
            "drop_loot": None,
        },
    ],
    "ashen_citadel": [
        {
            "entity_key": "ally_1",
            "name": "Tech-Adept Ferrus-9 (Rogue Lexmechanic)",
            "role": "ally",
            "act_spawn": 1,
            "hp": 18, "max_hp": 18, "armor_dc": 11, "atk_bonus": 3, "dmg_min": 3, "dmg_max": 6,
            "status": "hidden",
            "description": "A half-augmetic tech-priest salvaging power cells behind a severed blast door.",
            "gift_item": {"name": "Stimm-Pack", "qty": 1, "type": "consumable", "desc": "High-grade Mechanicus stimulant (+9 HP)."},
            "drop_loot": None,
        },
        {
            "entity_key": "enemy_1",
            "name": "Butcher-Deacon Krell",
            "role": "enemy",
            "act_spawn": 1,
            "hp": 24, "max_hp": 24, "armor_dc": 12, "atk_bonus": 4, "dmg_min": 4, "dmg_max": 7,
            "status": "hidden",
            "description": "Wears an iron hound-skull mask and charges with a roaring rotary meat-saw.",
            "gift_item": None,
            "drop_loot": {"name": "Coarse Bandages", "qty": 1, "type": "consumable", "desc": "Field bandages (+6-9 HP)."},
        },
        {
            "entity_key": "enemy_2",
            "name": "Enforcer Captain Thorne (Iron Cordon)",
            "role": "enemy",
            "act_spawn": 2,
            "hp": 32, "max_hp": 32, "armor_dc": 14, "atk_bonus": 5, "dmg_min": 5, "dmg_max": 9,
            "status": "hidden",
            "description": "Clad in carapace plate with a suppression shield and combat shotgun.",
            "gift_item": None,
            "drop_loot": {"name": "Frag Grenade", "qty": 1, "type": "consumable", "desc": "Enforcer breech grenade (10-14 DMG to active foes)."},
        },
        {
            "entity_key": "boss_1",
            "name": "Xar'thak the Brass Fiend (Warp-Rift Daemon)",
            "role": "boss",
            "act_spawn": 3,
            "hp": 50, "max_hp": 50, "armor_dc": 14, "atk_bonus": 6, "dmg_min": 8, "dmg_max": 13,
            "status": "hidden",
            "description": "A horned obsidian horror stepping from the ruptured containment altar.",
            "gift_item": None,
            "drop_loot": None,
        },
    ],
    "weeping_mire": [
        {
            "entity_key": "ally_1",
            "name": "Mordecai the Pale (Exiled Chirurgeon)",
            "role": "ally",
            "act_spawn": 1,
            "hp": 16, "max_hp": 16, "armor_dc": 11, "atk_bonus": 3, "dmg_min": 3, "dmg_max": 5,
            "status": "hidden",
            "description": "A ragged field-medic brewing antitoxins atop a rusted refinery pontoon.",
            "gift_item": {"name": "Laudanum Tincture", "qty": 1, "type": "consumable", "desc": "Mordecai's calming tonic (+20 Sanity)."},
            "drop_loot": None,
        },
        {
            "entity_key": "enemy_1",
            "name": "Skarr the Mire-Stalker (Mutant Alpha)",
            "role": "enemy",
            "act_spawn": 1,
            "hp": 22, "max_hp": 22, "armor_dc": 12, "atk_bonus": 4, "dmg_min": 4, "dmg_max": 6,
            "status": "hidden",
            "description": "Three-eyed sump-mutant spitting corrosive bile from drainage pipes.",
            "gift_item": None,
            "drop_loot": {"name": "Leech Jar", "qty": 1, "type": "consumable", "desc": "Purges rot and heals 6 HP."},
        },
        {
            "entity_key": "enemy_2",
            "name": "The Widow of Sump-7 (Necromundan Spider)",
            "role": "enemy",
            "act_spawn": 2,
            "hp": 34, "max_hp": 34, "armor_dc": 13, "atk_bonus": 5, "dmg_min": 6, "dmg_max": 10,
            "status": "hidden",
            "description": "A warhorse-sized chitinous arachnid dropping silently on monofilament silk.",
            "gift_item": None,
            "drop_loot": {"name": "Stimm-Pack", "qty": 1, "type": "consumable", "desc": "Recovered combat stimulant (+9 HP)."},
        },
        {
            "entity_key": "boss_1",
            "name": "Lord Morbus (Nurgle Plague-Herald)",
            "role": "boss",
            "act_spawn": 3,
            "hp": 48, "max_hp": 48, "armor_dc": 14, "atk_bonus": 6, "dmg_min": 8, "dmg_max": 13,
            "status": "hidden",
            "description": "A towering, bell-tolling harbinger of rot rising from the boiling lake.",
            "gift_item": None,
            "drop_loot": None,
        },
    ],
}

SCAVENGE_LOOT_TABLE: List[Dict[str, Any]] = [
    {"name": "Coarse Bandages", "qty": 1, "type": "consumable", "desc": "Boiled linen strips; staunches bleeding (+6-9 HP)."},
    {"name": "Stimm-Pack", "qty": 1, "type": "consumable", "desc": "Combat stimulant (+9 HP)."},
    {"name": "Laudanum Tincture", "qty": 1, "type": "consumable", "desc": "Opium tincture (+20 Sanity)."},
    {"name": "Salt Flask", "qty": 1, "type": "consumable", "desc": "Harsh focus (-3 HP, +12 Sanity)."},
    {"name": "Frag Grenade", "qty": 1, "type": "consumable", "desc": "Throwable explosive (10-14 DMG to active foes)."},
    {"name": "Smoke Bomb", "qty": 1, "type": "consumable", "desc": "Sulfur smoke shroud (+4 Defense AC on enemy's next strike)."},
]

ARCHETYPES: Dict[str, Dict[str, Any]] = {}

GRIM_INJURIES: List[Dict[str, str]] = [
    {"name": "Shattered Ribs", "effect": "-2 to BRAWN checks until treated."},
    {"name": "Gouged Eye", "effect": "-2 to AGILITY checks and ranged attacks."},
    {"name": "Deep Arterial Gash", "effect": "Severe laceration; use bandages to staunch."},
    {"name": "Concussive Trauma", "effect": "Ringing ears: -2 to LORE checks."},
    {"name": "Severed Achilles Tendon", "effect": "Crippled movement: harder to evade strikes."},
    {"name": "Festering Trench Rot", "effect": "Corrupted wound; purge with leeches or stimms."},
]

MADNESS_AFFLICTIONS: List[Dict[str, str]] = [
    {"name": "Paranoid Delusions", "effect": "Sees betrayal in every shadow."},
    {"name": "Morbid Bloodlust", "effect": "Compelled toward reckless violence."},
    {"name": "Eldritch Whispers", "effect": "Blasphemous voices echo inside your skull."},
    {"name": "Night Terrors", "effect": "Haunted by visions of the Immaterium."},
    {"name": "Irrational Phobia (Darkness)", "effect": "Panic rises whenever lumens flicker."},
]


# ---------------------------------------------------------------------------
# Dice, Modifiers & Player Defense AC
# ---------------------------------------------------------------------------

def calculate_modifier(score: int) -> int:
    return (score - 10) // 2


def calculate_player_ac(character: Dict[str, Any]) -> int:
    """Computes Player Defense AC against enemy attack rolls."""
    agility_mod = calculate_modifier(character["stats"].get("AGILITY", 10))
    has_armor = any(item.get("type") == "armor" for item in character.get("inventory", []))
    armor_bonus = 2 if has_armor else 0
    smoke_bonus = character.get("temp_ac_bonus", 0)
    return max(10, 11 + agility_mod + armor_bonus + smoke_bonus)


def roll_d20(advantage: bool = False, disadvantage: bool = False) -> Tuple[int, str]:
    roll1 = random.randint(1, 20)
    if advantage and not disadvantage:
        roll2 = random.randint(1, 20)
        chosen = max(roll1, roll2)
        return chosen, f"[{roll1}, {roll2}] -> {chosen}"
    if disadvantage and not advantage:
        roll2 = random.randint(1, 20)
        chosen = min(roll1, roll2)
        return chosen, f"[{roll1}, {roll2}] -> {chosen}"
    return roll1, f"{roll1}"


def infer_stat_from_action(action_text: str, target_role: str = "explore") -> str:
    text = action_text.lower()
    if any(w in text for w in ["shoot", "fire", "dodge", "duck", "dive", "sneak", "hide", "sprint", "run", "evade", "throw", "aim", "stab", "crossbow", "pistol", "lasgun", "climb", "creep"]):
        return "AGILITY"
    if any(w in text for w in ["search", "inspect", "scan", "trap", "weak", "hack", "lock", "analyze", "study", "lore", "heal", "track", "map", "scavenge", "loot", "examine"]):
        return "LORE"
    if any(w in text for w in ["talk", "persuade", "convince", "rally", "recruit", "help", "free", "resist", "pray", "chant", "intimidate", "command", "psychic", "warp", "barter", "trade", "ask"]) or target_role == "ally":
        return "WILL"
    return "BRAWN"


def perform_check(
    stat_name: str,
    stat_score: int,
    dc: int = 12,
    advantage: bool = False,
    disadvantage: bool = False,
) -> RollResult:
    die_roll, _ = roll_d20(advantage=advantage, disadvantage=disadvantage)
    modifier = calculate_modifier(stat_score)
    total = die_roll + modifier

    is_crit_success = (die_roll == 20)
    is_crit_fail = (die_roll == 1)

    if is_crit_success:
        success, outcome_tier = True, "Critical Success (Nat 20)"
        description = "Natural 20! Flawless execution."
    elif is_crit_fail:
        success, outcome_tier = False, "Critical Failure (Nat 1)"
        description = "Natural 1! A costly slip at the worst second."
    elif total >= dc + 5:
        success, outcome_tier = True, "Decisive Success"
        description = f"Total {total} vs DC {dc}."
    elif total >= dc:
        success, outcome_tier = True, "Marginal Success"
        description = f"Total {total} vs DC {dc}."
    elif total >= dc - 3:
        success, outcome_tier = False, "Near Miss"
        description = f"Total {total} vs DC {dc}."
    else:
        success, outcome_tier = False, "Crushing Failure"
        description = f"Total {total} vs DC {dc}."

    return RollResult(
        stat_name=stat_name,
        die_roll=die_roll,
        modifier=modifier,
        total=total,
        dc=dc,
        success=success,
        is_crit_success=is_crit_success,
        is_crit_fail=is_crit_fail,
        outcome_tier=outcome_tier,
        description=description,
    )


def roll_grim_injury() -> Dict[str, str]:
    return random.choice(GRIM_INJURIES)


def roll_madness_affliction() -> Dict[str, str]:
    return random.choice(MADNESS_AFFLICTIONS)


# ---------------------------------------------------------------------------
# Chance-Based Enemy & Boss Attack Resolution
# ---------------------------------------------------------------------------

def resolve_enemy_attack(
    attacker: Dict[str, Any],
    character: Dict[str, Any],
    distracted: bool = False,
    reason_label: str = "Enemy Turn",
) -> Tuple[int, str]:
    """
    Rolls an enemy/boss attack against Player AC so every hostile strike has a real
    chance to hit, miss, or critically strike.
    """
    player_ac = calculate_player_ac(character)
    atk_bonus = attacker.get("atk_bonus", 4) + (2 if distracted else 0)
    die, _ = roll_d20(advantage=distracted)
    total = die + atk_bonus

    # Consume temporary smoke/cover AC bonus after one hostile attack
    if character.get("temp_ac_bonus", 0) > 0:
        character["temp_ac_bonus"] = 0

    tag = f"({reason_label}) " if reason_label else ""
    if die == 1 or (die != 20 and total < player_ac):
        return 0, (
            f"🛡️ **EVADED!** {tag}**{attacker['name']}** attacks "
            f"(Rolled {die} +{atk_bonus} = {total} vs your AC {player_ac}) — **MISSED!**"
        )

    dmg = random.randint(attacker["dmg_min"], attacker["dmg_max"])
    if die == 20:
        dmg = int(dmg * 1.5)
        return dmg, (
            f"💀 **CRITICAL HIT!** {tag}**{attacker['name']}** rolls a **Nat 20** "
            f"(vs your AC {player_ac}) and slams you for **{dmg} DMG**!"
        )

    return dmg, (
        f"🩸 **HOSTILE HIT!** {tag}**{attacker['name']}** strikes "
        f"(Rolled {die} +{atk_bonus} = {total} vs your AC {player_ac}) for **{dmg} DMG**!"
    )


def resolve_combat_interruption(
    character: Dict[str, Any],
    entities: List[Dict[str, Any]],
    reason: str = "using an item mid-combat",
) -> Tuple[int, List[str]]:
    """If an enemy/boss is active while the player rummages in their Rucksack, it rolls an attack."""
    active_hostiles = [e for e in entities if e["role"] in ("enemy", "boss") and e["status"] == "active"]
    if not active_hostiles:
        return 0, []

    attacker = active_hostiles[0]
    dmg, msg = resolve_enemy_attack(
        attacker,
        character,
        distracted=True,
        reason_label=f"Opportunity Attack while {reason}",
    )
    return dmg, [msg]


# ---------------------------------------------------------------------------
# Tabletop Turn Resolution Engine
# ---------------------------------------------------------------------------

def resolve_turn_mechanics(
    character: Dict[str, Any],
    action_text: str,
    entities: List[Dict[str, Any]],
    selected_target_key: Optional[str],
    chosen_stat: Optional[str],
    turn_number: int,
    max_turns: int = 50,
    current_zone_index: int = 0,
    location_id: str = "catacombs",
) -> Dict[str, Any]:
    text_lower = action_text.lower()
    zones = LOCATION_ZONES.get(location_id, LOCATION_ZONES["catacombs"])
    zone_index = min(max(0, current_zone_index), len(zones) - 1)

    active_hostiles = [e for e in entities if e["role"] in ("enemy", "boss") and e["status"] == "active"]
    active_allies = [e for e in entities if e["role"] == "ally" and e["status"] in ("active", "allied")]

    enemy_1 = next((e for e in entities if e["entity_key"] == "enemy_1"), None)
    enemy_2 = next((e for e in entities if e["entity_key"] == "enemy_2"), None)
    boss_1 = next((e for e in entities if e["entity_key"] == "boss_1"), None)
    ally_1 = next((e for e in entities if e["entity_key"] == "ally_1"), None)

    # Determine player intent/mode
    target_entity = None
    mode = "journey"  # 'journey' | 'explore' | 'ally' | 'combat'

    travel_keywords = ["move", "walk", "advance", "proceed", "head deeper", "push deeper", "go deeper", "journey", "travel", "press on", "enter", "climb", "follow"]
    explore_keywords = ["search", "scavenge", "loot", "inspect", "look around", "examine", "scout", "check", "rest"]
    ally_keywords = ["ally", "sister", "kaelen", "ferrus", "mordecai", "help", "convince", "persuade", "recruit", "talk", "speak", "parley", "ask", "trade", "gift", "party"]

    if selected_target_key == "JOURNEY":
        mode = "journey"
    elif selected_target_key == "EXPLORE":
        mode = "explore"
    elif selected_target_key and selected_target_key != "AUTO":
        for e in entities:
            if e["entity_key"] == selected_target_key and e["status"] in ("active", "allied"):
                target_entity = e
                mode = "ally" if e["role"] == "ally" else "combat"
                break
    else:
        unrecruited = [a for a in active_allies if a["status"] == "active"]
        if unrecruited and any(k in text_lower for k in ally_keywords):
            target_entity = unrecruited[0]
            mode = "ally"
        elif any(k in text_lower for k in explore_keywords) and not any(w in text_lower for w in ["attack", "strike", "shoot", "kill", "slash", "fire"]):
            mode = "explore"
        elif any(k in text_lower for k in travel_keywords) and not active_hostiles:
            mode = "journey"
        elif active_hostiles:
            target_entity = active_hostiles[0]
            mode = "combat"
        elif unrecruited:
            target_entity = unrecruited[0]
            mode = "ally"
        elif any(k in text_lower for k in travel_keywords):
            mode = "journey"
        else:
            mode = "journey" if random.random() < 0.55 else "explore"

    target_role = target_entity["role"] if target_entity else mode
    stat_name = chosen_stat if (chosen_stat and chosen_stat in character["stats"]) else infer_stat_from_action(action_text, target_role)

    dc = target_entity["armor_dc"] if target_entity else (11 if mode in ("journey", "explore") else 12)
    if mode == "ally":
        dc = 12

    word_count = len(action_text.split())
    tactical_bonus = 2 if word_count >= 8 else 0

    effective_score = character["stats"].get(stat_name, 10) + tactical_bonus
    arch = character.get("archetype_name", "")
    if "Flagellant" in arch and stat_name == "BRAWN" and character["hp"] < (character["max_hp"] * 0.5):
        effective_score += 4
    elif ("Hex-Hunter" in arch or "Underhive Scum" in arch) and stat_name == "LORE":
        effective_score += 4
    elif "Tyranid" in arch and stat_name == "AGILITY":
        effective_score += 6

    roll_res = perform_check(stat_name, effective_score, dc=dc)

    events: List[str] = []
    damage_dealt_to_enemy = 0
    damage_taken_by_player = 0
    sanity_change = 0
    enemy_defeated_name = None
    ally_recruited_name = None
    act_advanced_to = None
    new_zone_index = zone_index
    loot_found: List[Dict[str, Any]] = []

    recruited_allies = [a for a in entities if a["role"] == "ally" and a["status"] == "allied"]
    player_distracted_in_combat = False

    # -----------------------------------------------------------------------
    # BRANCH A: Combat Against an Active Enemy or Boss
    # -----------------------------------------------------------------------
    if mode == "combat" and target_entity:
        if roll_res.success:
            mod = max(0, calculate_modifier(effective_score))
            base_dmg = random.randint(7, 12) + mod
            if roll_res.is_crit_success:
                base_dmg *= 2

            ally_bonus = random.randint(3, 5) if recruited_allies else 0
            damage_dealt_to_enemy = base_dmg + ally_bonus
            target_entity["hp"] = max(0, target_entity["hp"] - damage_dealt_to_enemy)

            hit_detail = f"⚔️ **HIT!** You dealt **{damage_dealt_to_enemy} DMG** to **{target_entity['name']}**"
            if ally_bonus > 0:
                hit_detail += f" (+{ally_bonus} assist from {recruited_allies[0]['name']})"
            hit_detail += f" ({target_entity['hp']}/{target_entity['max_hp']} HP left)."
            events.append(hit_detail)

            if target_entity["hp"] <= 0:
                target_entity["status"] = "defeated"
                enemy_defeated_name = target_entity["name"]
                events.append(f"💀 **SLAIN:** **{enemy_defeated_name}** collapses!")

                if target_entity.get("drop_loot"):
                    drop = dict(target_entity["drop_loot"])
                    loot_found.append(drop)
                    events.append(f"🎒 **LOOT DROPPED:** Recovered **{drop['name']}** (added to Rucksack).")

                if "Chaos Heretic" in arch:
                    character["hp"] = min(character["max_hp"], character["hp"] + 3)
                    character["corruption"] = min(100, character.get("corruption", 0) + 5)
                    events.append("🩸 **Blood for the Blood God:** +3 HP, +5 Corruption.")
        else:
            events.append(f"❌ **MISSED!** Your attack against **{target_entity['name']}** fails to connect.")

    # -----------------------------------------------------------------------
    # BRANCH B: Ally Interaction (Convince to Join Party OR Receive Gift Item)
    # -----------------------------------------------------------------------
    elif mode == "ally" and target_entity:
        player_distracted_in_combat = bool(active_hostiles)
        gift = target_entity.get("gift_item")

        if target_entity["status"] == "allied":
            if gift and not target_entity.get("gift_given"):
                target_entity["gift_given"] = 1
                loot_found.append(dict(gift))
                events.append(f"🎁 **PARTY SUPPLY:** **{target_entity['name']}** hands you **{gift['name']}** (added to Rucksack).")
            else:
                events.append(f"🤝 **{target_entity['name']}** watches your flank, ready to strike.")
        elif roll_res.total >= dc + 2 or roll_res.is_crit_success:
            target_entity["status"] = "allied"
            ally_recruited_name = target_entity["name"]
            events.append(f"🤝 **CONVINCED!** **{ally_recruited_name}** joins your party (+3–5 assist DMG every attack)!")
            if gift and not target_entity.get("gift_given"):
                target_entity["gift_given"] = 1
                loot_found.append(dict(gift))
                events.append(f"🎁 **ALLY GIFT:** They also share **{gift['name']}** (added to Rucksack)!")
        elif roll_res.success:
            if gift and not target_entity.get("gift_given"):
                target_entity["gift_given"] = 1
                loot_found.append(dict(gift))
                events.append(
                    f"🎁 **ALLY GIFT (NOT YET RECRUITED):** **{target_entity['name']}** isn't ready to march beside you yet, "
                    f"but gives you **{gift['name']}** (added to Rucksack) to help you survive!"
                )
            else:
                target_entity["status"] = "allied"
                ally_recruited_name = target_entity["name"]
                events.append(f"🤝 **CONVINCED!** After your persistence, **{ally_recruited_name}** agrees to join your party!")
        else:
            events.append(f"⚠️ **UNCONVINCED:** **{target_entity['name']}** stays guarded and refuses to join for now.")

    # -----------------------------------------------------------------------
    # BRANCH C: Journey Deeper Through Terrain OR Scavenge Current Zone
    # -----------------------------------------------------------------------
    else:
        player_distracted_in_combat = bool(active_hostiles)

        if active_hostiles and mode == "journey":
            if roll_res.success:
                events.append("🏃 **TACTICAL DISENGAGE:** You weave through cover and carve space away from the enemy.")
            else:
                events.append("⚠️ **BLOCKED PATH:** Active hostiles cut off your advance — you must deal with them or evade!")
        elif mode == "explore":
            if roll_res.success:
                item = dict(random.choice(SCAVENGE_LOOT_TABLE))
                loot_found.append(item)
                sanity_change = 3
                events.append(f"🎒 **SCAVENGED:** You search the terrain and find **{item['name']}** (added to Rucksack, +3 Sanity).")

                # Exploring can also uncover a stranded ally in Zone 0 or 1!
                if ally_1 and ally_1["status"] == "hidden" and zone_index <= 1 and random.random() < 0.55:
                    ally_1["status"] = "active"
                    events.append(f"🤝 **ENCOUNTER:** Amid the ruins you spot **{ally_1['name']}**! Try talking to convince them to join or share supplies.")
            else:
                if not active_hostiles:
                    damage_taken_by_player += random.randint(2, 4)
                    sanity_change = -4
                    events.append(f"⚠️ **TERRAIN HAZARD:** Collapsing grating scrapes you for **{damage_taken_by_player} DMG** and **-4 Sanity**.")
                else:
                    events.append("⚠️ **FAILED SCAVENGE:** You find nothing usable while under pressure!")
        else:
            # JOURNEY DEEPER INTO THE TERRAIN
            if zone_index < len(zones) - 1:
                new_zone_index = zone_index + 1
                next_zone = zones[new_zone_index]
                events.append(f"🧭 **TERRAIN ADVANCED (Zone {new_zone_index + 1}/4):** You push into **{next_zone['name']}** — {next_zone['desc']}")

                # Trigger organic zone encounters as you travel!
                if new_zone_index == 1:
                    if ally_1 and ally_1["status"] == "hidden":
                        ally_1["status"] = "active"
                        events.append(f"🤝 **WANDERING ALLY FOUND:** You encounter **{ally_1['name']}** taking cover nearby. You can try to recruit them or ask for supplies.")
                    if enemy_1 and enemy_1["status"] == "hidden":
                        enemy_1["status"] = "active"
                        events.append(f"⚔️ **MOB ENCOUNTER:** **{enemy_1['name']}** ({enemy_1['hp']} HP) emerges from the shadows blocking the route!")
                elif new_zone_index == 2:
                    if enemy_2 and enemy_2["status"] == "hidden":
                        enemy_2["status"] = "active"
                        act_advanced_to = 2
                        events.append(f"🔥 **ACT II AMBUSH:** **{enemy_2['name']}** ({enemy_2['hp']} HP) drops into the zone to hunt you!")
                elif new_zone_index == 3:
                    if boss_1 and boss_1["status"] == "hidden":
                        boss_1["status"] = "active"
                        act_advanced_to = 3
                        events.append(f"👑 **BOSS LAIR REACHED:** The air freezes — **{boss_1['name']}** ({boss_1['hp']} HP) rises to face you!")
            else:
                # Already in the final zone — ensure the boss appears if hidden
                if boss_1 and boss_1["status"] == "hidden":
                    boss_1["status"] = "active"
                    act_advanced_to = 3
                    events.append(f"👑 **BOSS EMERGES:** **{boss_1['name']}** ({boss_1['hp']} HP) steps out of the sanctum darkness!")
                else:
                    events.append(f"🧭 You maneuver for better footing inside **{zones[new_zone_index]['name']}**.")

    # -----------------------------------------------------------------------
    # REACTIVE ENEMY / BOSS TURN (Chance-Based Attack Against Player AC!)
    # Triggers whenever an enemy/boss is still alive in the scene and either:
    # - Player did something else (explored, talked to ally, moved) while facing them, OR
    # - Player fought them and they survived (skipped only on a clean Crit Success stun)
    # -----------------------------------------------------------------------
    surviving_hostiles = [e for e in entities if e["role"] in ("enemy", "boss") and e["status"] == "active"]
    if surviving_hostiles and mode != "journey_fresh_spawn":
        just_spawned_now = (new_zone_index != zone_index)
        if not just_spawned_now:
            attacker = target_entity if (target_entity in surviving_hostiles) else surviving_hostiles[0]
            stunned_by_crit = (mode == "combat" and roll_res.is_crit_success)

            if stunned_by_crit:
                events.append(f"⚡ **STAGGERED:** Your critical blow reels **{attacker['name']}**, costing them their counter-attack!")
            else:
                reason = "Boss/Enemy Attacks While You're Distracted" if player_distracted_in_combat else "Counter-Attack"
                hit_dmg, atk_log = resolve_enemy_attack(
                    attacker=attacker,
                    character=character,
                    distracted=player_distracted_in_combat,
                    reason_label=reason,
                )
                damage_taken_by_player += hit_dmg
                events.append(atk_log)

    # -----------------------------------------------------------------------
    # Victory / Defeat Evaluation
    # -----------------------------------------------------------------------
    game_status = "ACTIVE"
    end_reason = ""

    if boss_1 and boss_1["status"] == "defeated":
        game_status = "VICTORY"
        end_reason = f"You slew {boss_1['name']} and conquered {STARTING_LOCATIONS[location_id]['name']}!"
    elif turn_number >= max_turns:
        game_status = "DEFEAT"
        end_reason = f"You exhausted all {max_turns} actions before defeating the final threat."

    return {
        "mode": mode,
        "target_entity": target_entity,
        "roll_result": roll_res,
        "tactical_bonus": tactical_bonus,
        "events": events,
        "damage_dealt_to_enemy": damage_dealt_to_enemy,
        "damage_taken_by_player": damage_taken_by_player,
        "sanity_change": sanity_change,
        "enemy_defeated_name": enemy_defeated_name,
        "ally_recruited_name": ally_recruited_name,
        "act_advanced_to": act_advanced_to,
        "new_zone_index": new_zone_index,
        "loot_found": loot_found,
        "game_status": game_status,
        "end_reason": end_reason,
    }


# ---------------------------------------------------------------------------
# Item Usage Engine
# ---------------------------------------------------------------------------

def apply_item_effect(
    item_name: str,
    character: Dict[str, Any],
    active_hostiles: Optional[List[Dict[str, Any]]] = None,
) -> Tuple[bool, str, Dict[str, Any]]:
    name_clean = item_name.strip().lower()
    inv = character.get("inventory", [])

    target_idx = None
    for idx, itm in enumerate(inv):
        if itm["name"].lower() == name_clean or name_clean in itm["name"].lower():
            target_idx = idx
            break

    if target_idx is None:
        return False, f"You do not possess '{item_name}'.", character

    item = inv[target_idx]

    if "bandage" in name_clean:
        heal_amt = random.randint(7, 10) if "blessed" in name_clean else random.randint(6, 9)
        character["hp"] = min(character["max_hp"], character["hp"] + heal_amt)
        character["injuries"] = [inj for inj in character.get("injuries", []) if "Gash" not in inj.get("name", "")]
        msg = f"Bound your wounds with {item['name']} (+{heal_amt} HP)."
    elif "laudanum" in name_clean:
        character["sanity"] = min(character["max_sanity"], character["sanity"] + 20)
        msg = "Swallowed the bitter opium tincture (+20 Sanity)."
    elif "salt" in name_clean:
        character["hp"] = max(1, character["hp"] - 3)
        character["sanity"] = min(character["max_sanity"], character["sanity"] + 12)
        msg = "Pressed rock salt into wounds (-3 HP, +12 Sanity)."
    elif "leech" in name_clean:
        character["hp"] = min(character["max_hp"], character["hp"] + 6)
        character["injuries"] = [inj for inj in character.get("injuries", []) if "Rot" not in inj.get("name", "")]
        msg = "Leeches purged infected blood (+6 HP, Rot cured)."
    elif "ration" in name_clean or "hardtack" in name_clean or "squig" in name_clean:
        character["hp"] = min(character["max_hp"], character["hp"] + 5)
        msg = "Consumed harsh provisions (+5 HP)."
    elif "stimm" in name_clean:
        character["hp"] = min(character["max_hp"], character["hp"] + 9)
        msg = "Injected combat stimm-pack (+9 HP)."
    elif "blood vial" in name_clean:
        character["hp"] = min(character["max_hp"], character["hp"] + 10)
        character["corruption"] = min(100, character.get("corruption", 0) + 10)
        msg = "Drank sacrificial blood (+10 HP, +10 Corruption)."
    elif "tendril" in name_clean or "biomass" in name_clean:
        character["hp"] = min(character["max_hp"], character["hp"] + 7)
        msg = "Consumed organic biomass (+7 HP)."
    elif "scarab" in name_clean:
        character["hp"] = min(character["max_hp"], character["hp"] + 9)
        if character.get("injuries"):
            character["injuries"].pop(0)
        msg = "Repair scarabs mended necrodermis (+9 HP, injury repaired)."
    elif "reliquary" in name_clean:
        character["sanity"] = min(character["max_sanity"], character["sanity"] + 15)
        character["corruption"] = max(0, character.get("corruption", 0) - 15)
        msg = "Clutched the Saint's reliquary (+15 Sanity, -15 Corruption)."
    elif "grenade" in name_clean or "stikkbomb" in name_clean:
        if active_hostiles:
            foe = active_hostiles[0]
            blast_dmg = random.randint(10, 14)
            foe["hp"] = max(0, foe["hp"] - blast_dmg)
            if foe["hp"] <= 0:
                foe["status"] = "defeated"
            msg = f"Hurled {item['name']}! Blasted **{foe['name']}** for **{blast_dmg} DMG** ({foe['hp']}/{foe['max_hp']} HP left)."
        else:
            msg = f"Detonated {item['name']} into the empty dark — no enemies were in range!"
    elif "smoke" in name_clean:
        character["temp_ac_bonus"] = 4
        msg = "Shattered a Smoke Bomb (+4 Defense AC against the next enemy attack)."
    elif "oil" in name_clean:
        character["temp_ac_bonus"] = 2
        msg = "Coated your weapon in pale blue Witching Oil (+2 Defense AC on next exchange)."
    else:
        msg = f"Used {item['name']}."

    if item.get("type") == "consumable" or "qty" in item:
        item["qty"] -= 1
        if item["qty"] <= 0:
            inv.pop(target_idx)

    character["inventory"] = inv
    return True, msg, character


# ---------------------------------------------------------------------------
# Anti-Cheat Input Guardrail
# ---------------------------------------------------------------------------

def validate_player_action(action_text: str) -> Tuple[bool, str]:
    text = action_text.strip().lower()
    cheat_patterns = [
        "heal for ", "heal myself for", "set my hp", "infinite health", "god mode",
        "spawn ", "give myself ", "add item", "max hp", "max sanity",
        "1000 damage", "999 damage", "instantly kill all", "one shot everything",
    ]
    for pattern in cheat_patterns:
        if pattern in text:
            return True, (
                "Dave taps his lho-stick against the ashtray. "
                "*\"Nice try. You don't edit your character sheet out of thin air—tell me what you ACTUALLY do.\"*"
            )
    return False, ""