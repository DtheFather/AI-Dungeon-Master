<div align="center">

# 💀 Shadows of Ruin — AI Dungeon Master
### *The Voidmaster's Table*

A grimdark, tabletop-inspired AI RPG set in the rotting depths of **Hive City Tertius** — combining **Google Gemini** for visceral narration with a deterministic **Python + SQLite** rules engine for dice checks, terrain exploration, ally recruitment, reactive combat, and inventory management.

[![Live App](https://img.shields.io/badge/Play%20Live-Streamlit-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)](https://aidungeonmaster229.streamlit.app)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Google Gemini](https://img.shields.io/badge/AI-Google%20Gemini-4285F4?style=for-the-badge&logo=google&logoColor=white)](https://aistudio.google.com/)

**[🎮 Launch Live Demo → aidungeonmaster229.streamlit.app](https://aidungeonmaster229.streamlit.app)**

</div>

---

## 📸 Screenshots

### 1. Start Screen, API Key Gate & Character Creation
Enter your Gemini API key directly on the first page, test the connection, choose your grimdark calling, and pick your starting expedition.

![Start Screen and API Key Setup](assets/start-screen.jpg)

### 2. AI Dungeon Master Narration, Dice Checks & Encounters
Every action is resolved by Python's `d20` rules engine first, then narrated by **Dave (the AI Dungeon Master)**—with scavenging, dynamic ally discoveries, and tactical targeting.

![AI Dungeon Master Gameplay](assets/gameplay-ai-dm.jpg)

### 3. Live Rucksack, Party Allies & Enemy Tracking
Recruited allies fight beside you (`+3–5` assist damage) and gift supplies, while looted and gifted items sync straight into your **Rucksack** with one-click consumable usage.

![Rucksack and Party Tracker](assets/rucksack-party.png)

---

## ✨ Key Features

- **🔑 Bring-Your-Own Gemini API Key:** Paste your Gemini API key on the start screen with a built-in **Test Key** button and low-latency model routing (`google-genai`).
- **🗺️ 4-Zone Terrain Expeditions:** Begin at the quiet outer threshold and journey deeper across **4 connected terrain zones** (e.g., *Flooded Ossuary Steps* → *Bone-Choir Cloister* → *Chitin-Webbed Cistern* → *Sunken Cathedral Sanctum*).
- **🎲 Deterministic Tabletop Engine:** Python handles all `d20` checks (`BRAWN`, `AGILITY`, `LORE`, `WILL`), `+2` tactical creativity bonuses for descriptive actions (8+ words), Defense AC, and damage math—so the AI never hallucinates HP or loot.
- **🤝 Dynamic Ally Encounters:** Discover stranded survivors while exploring. Persuade them to join your party or earn supply gifts (like *Blessed Bandages* or *Frag Grenades*) added directly to your Rucksack.
- **⚔️ Chance-Based Reactive Combat:** Enemies and bosses roll `d20 + Attack` against your **Defense AC** (`11 + AGILITY mod + Armor + Cover`). Getting distracted or using items mid-battle triggers opportunity attacks that can hit, miss, or crit.
- **🎒 Live Rucksack & Consumables:** Track weapons, armor, and scavenged/gifted consumables (*Coarse Bandages*, *Blessed Bandages*, *Laudanum Tincture*, *Stimm-Pack*, *Smoke Bomb*, *Frag Grenade*).
- **🗄️ Ephemeral SQLite Session DB:** Every 50-action campaign runs on an isolated in-memory SQLite database with full unclipped chat history, JSON save export/import, and automatic wipe on reset.

---

## 🩸 Playable Origins

Choose from **10 grimdark archetypes**, each with distinct stats, starting gear, and passive traits:

| Origin | Specialty | Passive Trait |
| :--- | :--- | :--- |
| **Grave Warden** | Heavy Tank (`BRAWN 15`) | Ignores the first 2 physical damage per attack |
| **Penitent Flagellant** | Berserker (`WILL 17`) | `+2` BRAWN modifier when below 50% HP |
| **Hex-Hunter** | Tracker (`AGILITY 16`) | `+2` LORE modifier for scouting & ambushes |
| **Plague Doctor** | Alchemist (`LORE 17`) | High Sanity + leeches & laudanum |
| **Astra Militarum Deserter** | Balanced Veteran | Lasgun, combat stimms & frag grenade |
| **Underhive Scum** | Scavenger (`AGILITY 15`) | `+2` LORE modifier for scavenging |
| **Ork Freebooter** | Melee Bruiser (`BRAWN 18`) | Massive 35 HP pool & heavy choppa |
| **Chaos Heretic (Khorne)** | Drain Bruiser (`BRAWN 16`) | Killing blows restore +3 HP (+5 Corruption) |
| **Tyranid Vanguard (Lictor)** | Ambush Predator (`AGILITY 17`) | `+3` AGILITY modifier |
| **Awakened Necron** | Undying Construct (`LORE/WILL 16`) | Regenerates 2 HP every turn |

---

## 🏗️ Project Architecture

```text
AI-Dungeon-Master/
├── app.py              # Streamlit UI, Page-1 API key gate, gameplay loop, Rucksack & modals
├── dm_engine.py        # Low-latency google-genai narrator (Dave the DM) & fast model routing
├── mechanics.py        # d20 rules engine, 4-zone journeys, reactive combat & item effects
├── state_manager.py    # In-memory SQLite session DB, 10 origins, lore codex & JSON save/load
├── requirements.txt    # Python dependencies
└── assets/             # README screenshots
```

---

## 🚀 Run Locally

### 1. Clone the repository
```bash
git clone https://github.com/DtheFather/AI-Dungeon-Master.git
cd AI-Dungeon-Master
```

### 2. Install dependencies
```bash
pip install -r requirements.txt
```

### 3. Launch the app
```bash
streamlit run app.py
```

### 4. Start playing
1. Get a free API key from [Google AI Studio](https://aistudio.google.com/apikey).
2. Paste it into the **Summon the AI Dungeon Master (Gemini API Key)** box on the first page and click **Test Key**.
3. Pick your character origin & starting threshold, then click **Cross the Threshold**.

*(Optional)* Pre-configure a key locally in `.streamlit/secrets.toml`:
```toml
GEMINI_API_KEY = "your_gemini_api_key_here"
```

---

## 🛠️ Tech Stack

- **Frontend & Deployment:** [Streamlit](https://streamlit.io/)
- **AI Narration:** [Google GenAI SDK (`google-genai`)](https://pypi.org/project/google-genai/)
- **Session Database:** Python `sqlite3` (in-memory)
- **Language:** Python 3.10+

---

## 📄 License

This project is open-source and available under the [MIT License](LICENSE).