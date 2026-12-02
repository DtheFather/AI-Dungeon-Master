"""
mechanics.py - Core Rules, Dice Engine, Cast Rosters, and Deterministic Turn Resolution
Handles dice rolls, stat inference, entity combat/ally interactions, trauma/affliction
tables, and item usage for Shadows of Ruin.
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
# Starting Locations & 4-Entity Scenario Casts (1 Ally + 2 Enemies + 1 Boss)
# ---------------------------------------------------------------------------

STARTING_LOCATIONS: Dict[str, Dict[str, str]] = {
    "catacombs": {
        "name": "The Sunken Catacombs of Saint Jude",
        "desc": "Flooded marble crypts choked with black stagnant water and the reek of ancient tallow. The dead do not sleep quietly here.",
        "threat": "Dire",
    },
    "gallows_village": {
        "name": "The Blighted Hab-Block of Mournfall",
        "desc": "A burned-out mid-hive slum strung with hanging corpses swaying in caustic drafts. Shadows skitter between rusted girders.",
        "threat": "Unsettling",
    },
    "ashen_citadel": {
        "name": "The Ashen Foundry of the Crimson King",
        "desc": "A jagged iron bastille belching bruised violet Warp-smoke over flooded promethium vats and blood-stained altars.",
        "threat": "Mortal",
    },
    "weeping_mire": {
        "name": "The Sump-Slums of Weeping Mire",
        "desc": "A sprawling toxic bog of luminescent chemical sludge, half-submerged pipes, and bloated things whispering beneath the grate.",
        "threat": "Dire",
    },
}

# Each scenario spawns 4 tracked entities in the temporary SQLite DB:
# 1 Ally (Act 1), 1 Vanguard Enemy (Act 1), 1 Hunter Enemy (Act 2), 1 Final Boss (Act 3)
LOCATION_CASTS: Dict[str, List[Dict[str, Any]]] = {
    "catacombs": [
        {
            "entity_key": "ally_1",
            "name": "Sister Vespera (Wounded Hospitaller)",
            "role": "ally",
            "act_spawn": 1,
            "hp": 18,
            "max_hp": 18,
            "armor_dc": 11,
            "dmg_min": 3,
            "dmg_max": 5,
            "status": "active",
            "description": "Pinned behind a rusted ossuary gate with a cracked laspistol and blessed salves. Will fight beside you if aided or rallied.",
        },
        {
            "entity_key": "enemy_1",
            "name": "Malakor the Flayed (Cultist Bone-Chanter)",
            "role": "enemy",
            "act_spawn": 1,
            "hp": 22,
            "max_hp": 22,
            "armor_dc": 12,
            "dmg_min": 3,
            "dmg_max": 6,
            "status": "active",
            "description": "Draped in tanned human hide, wielding a jagged ritual cleaver and barking blood-hymns to rally nearby zealots.",
        },
        {
            "entity_key": "enemy_2",
            "name": "Subject IX-4 (Chitinous Brood-Stalker)",
            "role": "enemy",
            "act_spawn": 2,
            "hp": 32,
            "max_hp": 32,
            "armor_dc": 13,
            "dmg_min": 5,
            "dmg_max": 9,
            "status": "hidden",
            "description": "A four-armed Genestealer hybrid clinging to ceiling pipes, dropping from darkness with monomolecular claws.",
        },
        {
            "entity_key": "boss_1",
            "name": "Arch-Patriarch Vael'gor",
            "role": "boss",
            "act_spawn": 3,
            "hp": 48,
            "max_hp": 48,
            "armor_dc": 14,
            "dmg_min": 8,
            "dmg_max": 13,
            "status": "hidden",
            "description": "The bloated xenos-psychic overlord of the sunken cathedral, radiating paralyzing dread and crushing armor like tin.",
        },
    ],
    "gallows_village": [
        {
            "entity_key": "ally_1",
            "name": "Kaelen 'Two-Fingers' (Sump Scavenger)",
            "role": "ally",
            "act_spawn": 1,
            "hp": 16,
            "max_hp": 16,
            "armor_dc": 11,
            "dmg_min": 3,
            "dmg_max": 5,
            "status": "active",
            "description": "A wiry tunnel-rat crouched behind a collapsed mag-rail car with a salvaged long-las. Knows every ambush angle.",
        },
        {
            "entity_key": "enemy_1",
            "name": "Sergeant Vane (Corrupted PDF Deserter)",
            "role": "enemy",
            "act_spawn": 1,
            "hp": 24,
            "max_hp": 24,
            "armor_dc": 12,
            "dmg_min": 4,
            "dmg_max": 6,
            "status": "active",
            "description": "Armored in scarred flak-plate, firing violet Warp-tainted las-bolts from behind welded scrap barricades.",
        },
        {
            "entity_key": "enemy_2",
            "name": "Gorgoroth the Bloated (Plague-Ogryn)",
            "role": "enemy",
            "act_spawn": 2,
            "hp": 36,
            "max_hp": 36,
            "armor_dc": 13,
            "dmg_min": 6,
            "dmg_max": 10,
            "status": "hidden",
            "description": "A nine-foot wall of rotting muscle swinging a reinforced iron girder and belching toxic spore clouds.",
        },
        {
            "entity_key": "boss_1",
            "name": "The Hollow Choir (Warp-Gheist)",
            "role": "boss",
            "act_spawn": 3,
            "hp": 46,
            "max_hp": 46,
            "armor_dc": 14,
            "dmg_min": 7,
            "dmg_max": 12,
            "status": "hidden",
            "description": "A shrieking gestalt of a hundred burned hivers floating in freezing spectral fire.",
        },
    ],
    "ashen_citadel": [
        {
            "entity_key": "ally_1",
            "name": "Tech-Adept Ferrus-9 (Rogue Lexmechanic)",
            "role": "ally",
            "act_spawn": 1,
            "hp": 18,
            "max_hp": 18,
            "armor_dc": 11,
            "dmg_min": 3,
            "dmg_max": 6,
            "status": "active",
            "description": "A half-augmetic tech-priest sparks-welding a severed blast door, armed with an arc-pistol.",
        },
        {
            "entity_key": "enemy_1",
            "name": "Butcher-Deacon Krell",
            "role": "enemy",
            "act_spawn": 1,
            "hp": 24,
            "max_hp": 24,
            "armor_dc": 12,
            "dmg_min": 4,
            "dmg_max": 7,
            "status": "active",
            "description": "Wears an iron hound-skull mask and charges relentlessly with a roaring rotary meat-saw.",
        },
        {
            "entity_key": "enemy_2",
            "name": "Enforcer Captain Thorne (Iron Cordon)",
            "role": "enemy",
            "act_spawn": 2,
            "hp": 32,
            "max_hp": 32,
            "armor_dc": 14,
            "dmg_min": 5,
            "dmg_max": 9,
            "status": "hidden",
            "description": "Clad in heavy carapace armor with a tower suppression shield and shredder combat shotgun.",
        },
        {
            "entity_key": "boss_1",
            "name": "Xar'thak the Brass Fiend (Warp-Rift Daemon)",
            "role": "boss",
            "act_spawn": 3,
            "hp": 50,
            "max_hp": 50,
            "armor_dc": 14,
            "dmg_min": 8,
            "dmg_max": 14,
            "status": "hidden",
            "description": "A horned obsidian horror stepping out of the Eternal Flame's ruptured containment altar.",
        },
    ],
    "weeping_mire": [
        {
            "entity_key": "ally_1",
            "name": "Mordecai the Pale (Exiled Chirurgeon)",
            "role": "ally",
            "act_spawn": 1,
            "hp": 16,
            "max_hp": 16,
            "armor_dc": 11,
            "dmg_min": 3,
            "dmg_max": 5,
            "status": "active",
            "description": "A ragged field-medic brewing antitoxins atop a rusted refinery pontoon. Ready to patch wounds and throw acid flasks.",
        },
        {
            "entity_key": "enemy_1",
            "name": "Skarr the Mire-Stalker (Mutant Alpha)",
            "role": "enemy",
            "act_spawn": 1,
            "hp": 22,
            "max_hp": 22,
            "armor_dc": 12,
            "dmg_min": 3,
            "dmg_max": 6,
            "status": "active",
            "description": "Three-eyed sump-mutant spitting corrosive bile from half-submerged drainage pipes.",
        },
        {
            "entity_key": "enemy_2",
            "name": "The Widow of Sump-7 (Necromundan Spider)",
            "role": "enemy",
            "act_spawn": 2,
            "hp": 34,
            "max_hp": 34,
            "armor_dc": 13,
            "dmg_min": 6,
            "dmg_max": 10,
            "status": "hidden",
            "description": "A warhorse-sized chitinous arachnid dropping silently on monofilament web-lines.",
        },
        {
            "entity_key": "boss_1",
            "name": "Lord Morbus (Nurgle Plague-Herald)",
            "role": "boss",
            "act_spawn": 3,
            "hp": 48,
            "max_hp": 48,
            "armor_dc": 14,
            "dmg_min": 8,
            "dmg_max": 13,
            "status": "hidden",
            "description": "A towering, bell-tolling harbinger of rot rising from the boiling chemical lake.",
        },
    ],
}

# Kept for backward compatibility if referenced
ARCHETYPES: Dict[str, Dict[str, Any]] = {}


# ---------------------------------------------------------------------------
# Grimdark Injury & Madness Tables
# ---------------------------------------------------------------------------

GRIM_INJURIES: List[Dict[str, str]] = [
    {"name": "Shattered Ribs", "effect": "-2 to BRAWN checks until treated."},
    {"name": "Gouged Eye", "effect": "-2 to AGILITY checks and ranged attacks."},
    {"name": "Deep Arterial Gash", "effect": "Severe laceration; use bandages to staunch."},
    {"name": "Concussive Trauma", "effect": "Ringing ears: -2 to LORE and perception checks."},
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
# Dice & Modifier Engine
# ---------------------------------------------------------------------------

def calculate_modifier(score: int) -> int:
    """Standard TTRPG attribute modifier formula: (Score - 10) // 2."""
    return (score - 10) // 2


def roll_d20(advantage: bool = False, disadvantage: bool = False) -> Tuple[int, str]:
    """Roll a d20 with optional advantage or disadvantage."""
    roll1 = random.randint(1, 20)
    if advantage and not disadvantage:
        roll2 = random.randint(1, 20)
        chosen = max(roll1, roll2)
        return chosen, f"Rolled [{roll1}, {roll2}] with Advantage -> {chosen}"
    elif disadvantage and not advantage:
        roll2 = random.randint(1, 20)
        chosen = min(roll1, roll2)
        return chosen, f"Rolled [{roll1}, {roll2}] with Disadvantage -> {chosen}"
    return roll1, f"Rolled {roll1}"


def infer_stat_from_action(action_text: str, target_role: str = "enemy") -> str:
    """Chooses the most appropriate attribute when the player leaves Skill Check on Auto."""
    text = action_text.lower()
    if any(w in text for w in ["shoot", "fire", "dodge", "duck", "dive", "sneak", "hide", "sprint", "run", "evade", "throw", "hurl", "aim", "stab", "crossbow", "pistol", "lasgun"]):
        return "AGILITY"
    if any(w in text for w in ["search", "inspect", "scan", "trap", "weak", "hack", "lock", "analyze", "study", "lore", "heal", "medicine", "pipe", "barrel", "environment"]):
        return "LORE"
    if any(w in text for w in ["talk", "persuade", "rally", "recruit", "help", "free", "resist", "pray", "chant", "intimidate", "command", "psychic", "warp", "fear"]) or target_role == "ally":
        return "WILL"
    return "BRAWN"


def perform_check(
    stat_name: str,
    stat_score: int,
    dc: int = 12,
    advantage: bool = False,
    disadvantage: bool = False,
) -> RollResult:
    """Performs a d20 stat check against a Difficulty Class (DC)."""
    die_roll, _ = roll_d20(advantage=advantage, disadvantage=disadvantage)
    modifier = calculate_modifier(stat_score)
    total = die_roll + modifier

    is_crit_success = (die_roll == 20)
    is_crit_fail = (die_roll == 1)

    if is_crit_success:
        success = True
        outcome_tier = "Critical Success (Nat 20)"
        description = "Natural 20! Flawless, devastating execution against harrowing odds."
    elif is_crit_fail:
        success = False
        outcome_tier = "Critical Failure (Nat 1)"
        description = "Natural 1! Footing slips or weapon jams at the worst possible second."
    elif total >= dc + 5:
        success = True
        outcome_tier = "Decisive Success"
        description = f"Total {total} vs DC {dc}. Clean mastery over the threat."
    elif total >= dc:
        success = True
        outcome_tier = "Marginal Success"
        description = f"Total {total} vs DC {dc}. Success purchased with gritted teeth."
    elif total >= dc - 3:
        success = False
        outcome_tier = "Near Miss"
        description = f"Total {total} vs DC {dc}. Narrowly thwarted; enemy seizes the opening."
    else:
        success = False
        outcome_tier = "Crushing Failure"
        description = f"Total {total} vs DC {dc}. Overwhelmed by the brutality of the dark."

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
# Deterministic Turn Resolution Engine (Updates Entities, Acts, Victory/Defeat)
# ---------------------------------------------------------------------------

def resolve_turn_mechanics(
    character: Dict[str, Any],
    action_text: str,
    entities: List[Dict[str, Any]],
    selected_target_key: Optional[str],
    chosen_stat: Optional[str],
    turn_number: int,
    max_turns: int = 50,
) -> Dict[str, Any]:
    """
    Executes deterministic game rules for a turn:
    1. Identifies target (selected entity, auto-detected entity, or exploration).
    2. Rolls the dice check with faction passives & tactical bonuses.
    3. Applies damage to Enemies/Boss OR recruits Allies OR resolves Exploration.
    4. Executes active Enemy/Boss counter-attacks if they survived and player missed/grazed.
    5. Advances Acts (1 -> 2 -> 3) when Act enemies fall (or at turn milestones).
    6. Checks Victory (Boss defeated) or Defeat (HP <= 0, Sanity <= 0, or Turn >= 50).

    Returns a structured outcome dictionary for the UI and Gemini narrator.
    """
    text_lower = action_text.lower()

    active_hostiles = [e for e in entities if e["role"] in ("enemy", "boss") and e["status"] == "active"]
    active_allies = [e for e in entities if e["role"] == "ally" and e["status"] in ("active", "allied")]

    # Determine target entity
    target_entity = None
    mode = "combat"  # 'combat' | 'ally' | 'explore'

    if selected_target_key == "EXPLORE":
        mode = "explore"
    elif selected_target_key and selected_target_key != "AUTO":
        for e in entities:
            if e["entity_key"] == selected_target_key and e["status"] in ("active", "allied"):
                target_entity = e
                mode = "ally" if e["role"] == "ally" else "combat"
                break
    else:
        # AUTO mode: check if player is addressing the unrecruited ally, exploring, or fighting
        unrecruited = [a for a in active_allies if a["status"] == "active"]
        ally_keywords = ["ally", "sister", "kaelen", "ferrus", "mordecai", "help", "free", "rescue", "recruit", "talk", "speak", "parley"]
        explore_keywords = ["search", "scavenge", "look around", "inspect", "rest", "examine room", "loot"]

        if unrecruited and any(k in text_lower for k in ally_keywords):
            target_entity = unrecruited[0]
            mode = "ally"
        elif active_hostiles:
            target_entity = active_hostiles[0]
            mode = "combat"
        elif any(k in text_lower for k in explore_keywords):
            mode = "explore"
        elif unrecruited:
            target_entity = unrecruited[0]
            mode = "ally"
        else:
            mode = "explore"

    # Determine Stat & DC
    target_role = target_entity["role"] if target_entity else mode
    stat_name = chosen_stat if (chosen_stat and chosen_stat in character["stats"]) else infer_stat_from_action(action_text, target_role)

    dc = target_entity["armor_dc"] if target_entity else 12
    if mode == "ally":
        dc = 11

    # Tactical creativity bonus (reward descriptive actions > 7 words)
    word_count = len(action_text.split())
    tactical_bonus = 2 if word_count >= 8 else 0

    # Faction passive stat bonuses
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
    spawned_enemy_name = None
    loot_found = None

    recruited_allies = [a for a in entities if a["role"] == "ally" and a["status"] == "allied"]

    # -----------------------------------------------------------------------
    # BRANCH A: Combat Against Enemy or Boss
    # -----------------------------------------------------------------------
    if mode == "combat" and target_entity:
        if roll_res.success:
            mod = max(0, calculate_modifier(effective_score))
            base_dmg = random.randint(7, 12) + mod
            if roll_res.is_crit_success:
                base_dmg *= 2

            ally_bonus = 0
            if recruited_allies:
                ally_bonus = random.randint(3, 5)

            damage_dealt_to_enemy = base_dmg + ally_bonus
            target_entity["hp"] = max(0, target_entity["hp"] - damage_dealt_to_enemy)

            hit_detail = f"⚔️ **HIT!** You dealt **{damage_dealt_to_enemy} DMG** to **{target_entity['name']}**"
            if ally_bonus > 0:
                hit_detail += f" (includes +{ally_bonus} assist from {recruited_allies[0]['name']})"
            hit_detail += f" ({target_entity['hp']}/{target_entity['max_hp']} HP left)."
            events.append(hit_detail)

            if target_entity["hp"] <= 0:
                target_entity["status"] = "defeated"
                enemy_defeated_name = target_entity["name"]
                events.append(f"💀 **SLAIN:** **{enemy_defeated_name}** collapses into the filth!")

                # Chaos Heretic passive: +3 HP, +5 Corruption on kill
                if "Chaos Heretic" in arch:
                    character["hp"] = min(character["max_hp"], character["hp"] + 3)
                    character["corruption"] = min(100, character.get("corruption", 0) + 5)
                    events.append("🩸 **Blood for the Blood God:** +3 HP, +5 Corruption.")
            else:
                # Surviving enemy counter-attacks ONLY on a marginal hit (total < dc + 3)
                if roll_res.total < dc + 3:
                    counter_dmg = random.randint(target_entity["dmg_min"], target_entity["dmg_max"])
                    damage_taken_by_player = counter_dmg
                    events.append(f"🩸 **COUNTER-STRIKE:** Wounded, **{target_entity['name']}** lashes back for **{counter_dmg} DMG**!")
        else:
            # Player missed — Enemy attacks cleanly!
            counter_dmg = random.randint(target_entity["dmg_min"], target_entity["dmg_max"])
            if roll_res.is_crit_fail:
                counter_dmg += 3
            damage_taken_by_player = counter_dmg
            events.append(f"💥 **ENEMY STRIKE:** Your maneuver falters! **{target_entity['name']}** hits you for **{counter_dmg} DMG**!")

    # -----------------------------------------------------------------------
    # BRANCH B: Interacting With / Recruiting an Ally
    # -----------------------------------------------------------------------
    elif mode == "ally" and target_entity:
        if target_entity["status"] == "allied":
            events.append(f"🤝 **{target_entity['name']}** stands beside you, weapon leveled at the dark.")
        elif roll_res.success:
            target_entity["status"] = "allied"
            ally_recruited_name = target_entity["name"]
            events.append(f"🤝 **ALLY RECRUITED:** **{ally_recruited_name}** joins your cause! They will deal +3–5 assist damage every combat turn.")
        else:
            events.append(f"⚠️ **{target_entity['name']}** hesitates in fear and suspicion, refusing to lower their guard yet.")
            if active_hostiles:
                attacker = active_hostiles[0]
                counter_dmg = random.randint(attacker["dmg_min"], attacker["dmg_max"])
                damage_taken_by_player = counter_dmg
                events.append(f"🩸 **AMBUSHED:** While distracted, **{attacker['name']}** strikes you for **{counter_dmg} DMG**!")

    # -----------------------------------------------------------------------
    # BRANCH C: Exploration / Tactical Positioning
    # -----------------------------------------------------------------------
    else:
        if roll_res.success:
            loot_pool = ["Coarse Bandages", "Stimm-Pack", "Salt Flask", "Laudanum Tincture"]
            loot_found = random.choice(loot_pool)
            sanity_change = 4
            events.append(f"🔍 **SCAVENGED:** You search the wreckage and recover **{loot_found}** (+4 Sanity).")
        else:
            damage_taken_by_player = random.randint(3, 5)
            sanity_change = -5
            events.append(f"⚠️ **HAZARD:** Rusted grating collapses beneath you! Taken **{damage_taken_by_player} DMG** and **-5 Sanity**.")

    # -----------------------------------------------------------------------
    # Story & Act Progression Check (Triggered by Defeating Enemies or Turn Cap)
    # -----------------------------------------------------------------------
    enemy_1 = next((e for e in entities if e["entity_key"] == "enemy_1"), None)
    enemy_2 = next((e for e in entities if e["entity_key"] == "enemy_2"), None)
    boss_1 = next((e for e in entities if e["entity_key"] == "boss_1"), None)

    # Spawn Act 2 Enemy when Enemy 1 is defeated (or turn >= 12)
    if enemy_2 and enemy_2["status"] == "hidden":
        if (enemy_1 and enemy_1["status"] == "defeated") or turn_number >= 12:
            enemy_2["status"] = "active"
            act_advanced_to = 2
            spawned_enemy_name = enemy_2["name"]
            events.append(f"🔥 **ACT II — ESCALATION:** From the deeper shadows, **{spawned_enemy_name}** ({enemy_2['hp']} HP) emerges to hunt you!")

    # Spawn Act 3 Boss when Enemy 2 is defeated (or turn >= 25)
    if boss_1 and boss_1["status"] == "hidden":
        if (enemy_2 and enemy_2["status"] == "defeated") or turn_number >= 25:
            boss_1["status"] = "active"
            act_advanced_to = 3
            spawned_enemy_name = boss_1["name"]
            events.append(f"👑 **ACT III — CLIMAX:** The chamber shakes! **{spawned_enemy_name}** ({boss_1['hp']} HP) enters the fray!")

    # -----------------------------------------------------------------------
    # Victory / Defeat Evaluation
    # -----------------------------------------------------------------------
    game_status = "ACTIVE"
    end_reason = ""

    if boss_1 and boss_1["status"] == "defeated":
        game_status = "VICTORY"
        end_reason = f"You slew {boss_1['name']} and conquered the nightmare of Hive City Tertius!"
    elif turn_number >= max_turns:
        game_status = "DEFEAT"
        end_reason = f"You exhausted all {max_turns} actions without slaying the threat. The Hive swallowed you whole."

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
        "spawned_enemy_name": spawned_enemy_name,
        "loot_found": loot_found,
        "game_status": game_status,
        "end_reason": end_reason,
    }


# ---------------------------------------------------------------------------
# Item Usage Engine
# ---------------------------------------------------------------------------

def apply_item_effect(item_name: str, character: Dict[str, Any]) -> Tuple[bool, str, Dict[str, Any]]:
    """
    Applies the effect of a consumable or tool from the character's inventory.
    Returns (success, message, updated_character).
    """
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
        heal_amt = random.randint(6, 9)
        character["hp"] = min(character["max_hp"], character["hp"] + heal_amt)
        character["injuries"] = [inj for inj in character.get("injuries", []) if "Gash" not in inj.get("name", "")]
        msg = f"Bound your wounds with coarse linen (+{heal_amt} HP)."
    elif "laudanum" in name_clean:
        sanity_amt = 20
        character["sanity"] = min(character["max_sanity"], character["sanity"] + sanity_amt)
        msg = f"Swallowed the bitter opium tincture (+{sanity_amt} Sanity)."
    elif "salt" in name_clean:
        character["hp"] = max(1, character["hp"] - 3)
        character["sanity"] = min(character["max_sanity"], character["sanity"] + 12)
        msg = "Pressed rock salt into open wounds (-3 HP, +12 Sanity)."
    elif "leech" in name_clean:
        heal_amt = 6
        character["hp"] = min(character["max_hp"], character["hp"] + heal_amt)
        character["injuries"] = [inj for inj in character.get("injuries", []) if "Rot" not in inj.get("name", "")]
        msg = f"Leeches purged infected blood (+{heal_amt} HP, Rot cured)."
    elif "ration" in name_clean or "hardtack" in name_clean or "squig" in name_clean:
        heal_amt = 5
        character["hp"] = min(character["max_hp"], character["hp"] + heal_amt)
        msg = f"Consumed harsh provisions (+{heal_amt} HP)."
    elif "stimm" in name_clean:
        heal_amt = 9
        character["hp"] = min(character["max_hp"], character["hp"] + heal_amt)
        msg = f"Injected combat stimm-pack (+{heal_amt} HP)."
    elif "blood vial" in name_clean:
        heal_amt = 10
        character["hp"] = min(character["max_hp"], character["hp"] + heal_amt)
        character["corruption"] = min(100, character.get("corruption", 0) + 10)
        msg = f"Drank sacrificial blood (+{heal_amt} HP, +10 Corruption)."
    elif "tendril" in name_clean or "biomass" in name_clean:
        heal_amt = 7
        character["hp"] = min(character["max_hp"], character["hp"] + heal_amt)
        msg = f"Consumed organic biomass (+{heal_amt} HP)."
    elif "scarab" in name_clean:
        heal_amt = 9
        character["hp"] = min(character["max_hp"], character["hp"] + heal_amt)
        if character.get("injuries"):
            character["injuries"].pop(0)
        msg = f"Repair scarabs mended damaged necrodermis (+{heal_amt} HP, injury repaired)."
    elif "reliquary" in name_clean:
        character["sanity"] = min(character["max_sanity"], character["sanity"] + 15)
        character["corruption"] = max(0, character.get("corruption", 0) - 15)
        msg = "Clutched the Saint's reliquary (+15 Sanity, -15 Corruption)."
    elif "grenade" in name_clean or "stikkbomb" in name_clean:
        msg = f"Pulled the pin on {item['name']}! Ready to blast the enemy!"
    elif "oil" in name_clean:
        msg = "Coated your weapon in pale blue Witching Oil."
    elif "smoke" in name_clean:
        msg = "Shattered a choking sulfurous Smoke Bomb."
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
    """Blocks blatant stat/item/god-mode exploits before processing a turn."""
    text = action_text.strip().lower()

    cheat_patterns = [
        "heal for ", "heal myself for", "set my hp", "infinite health", "god mode",
        "spawn ", "give myself ", "add item", "max hp", "max sanity",
        "1000 damage", "999 damage", "instantly kill all", "one shot everything",
    ]

    for pattern in cheat_patterns:
        if pattern in text:
            return True, (
                "Dave leans across the table and taps his lho-stick against the ashtray. "
                "*\"Nice try. You don't get to conjure miracles or edit your character sheet out of thin air. "
                "You're still bleeding in the dark—tell me what you ACTUALLY do.\"* "
            )

    return False, ""