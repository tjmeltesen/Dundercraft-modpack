# Dundercraft 1.20.1 Modpack (Forge 47.4.28)

Common GitHub source of truth for the Minecraft **1.20.1 Forge (47.4.28)** modpack **Dundercraft** — designed to sync automatically to an **Oracle server** and install cleanly in **PrismLauncher**.

**Mods in pack:** 139 (see [Mod list](#mod-list) below).

## 1. Oracle Server Setup (Auto-Download from GitHub)

Run on your Oracle Linux / Ubuntu VM:

```bash
git clone https://github.com/tjmeltesen/Dundercraft-modpack.git ~/Dundercraft-modpack
cd ~/Dundercraft-modpack
bash server/install-oracle.sh ~/dundercraft-server
```

This automatically:
- Ensures **Java 17** (installs Eclipse Temurin 17 JRE locally if missing)
- Installs **Minecraft Forge 1.20.1-47.4.28** dedicated server
- Downloads & SHA-512 verifies all `server-only` and `both` mods from `mods-manifest.json`
- Applies `config/`, `defaultconfigs/`, `eula.txt`, `user_jvm_args.txt`, and `server.properties`
- Creates `~/dundercraft-server/start.sh` and `~/dundercraft-server/update.sh` (`git pull` + mod sync)

To update mods later after editing `mods-manifest.json` on GitHub:

```bash
~/dundercraft-server/update.sh
```

## 2. PrismLauncher Client Install

### Option A: One-Command PowerShell Auto-Sync (Recommended)
Creates or updates the `Dundercraft-1.20.1` instance in PrismLauncher (`%APPDATA%\PrismLauncher\instances\Dundercraft-1.20.1`) and installs Temurin 17 + all client mods + `config/`:

```powershell
irm https://raw.githubusercontent.com/tjmeltesen/Dundercraft-modpack/main/client/install-prism.ps1 | iex
```

### Option B: Import `.mrpack` in PrismLauncher
Download `Dundercraft-1.20.1.mrpack` from the [Releases](../../releases) page and drag-and-drop it into PrismLauncher (**Add Instance → Import**).

## Shaders (Iris → Oculus on Forge)

Iris is Fabric-only. This pack ships **Oculus** (Iris Forge port) + **Embeddium** as **client-only** mods. Install any Iris-compatible shader pack in Prism (`resourcepacks` / shaderpacks UI).

## Combat balance

- TaCZ: `defaultconfigs/tacz-server.toml` — `DamageBaseMultiplier = 0.60`, `HeadShotBaseMultiplier = 1.35`
- Cataclysm: `config/cataclysm-common.toml` — boss `health_multiplier = 2.0` (AttributeFix lifts vanilla 1024 HP cap)

## Biomes

Vanilla-block overhauls (Stardust Labs Forge jars): **Terralith** (Overworld), **Incendium** (Nether), **Nullscape** (End). Best on a **new world**; already-generated chunks keep old biomes.

## Mod list

Source of truth for files/hashes is [`mods-manifest.json`](mods-manifest.json). Sides: **client + server**, **client only**, or **server only**.

### Weather, Hordes & Apocalypse

- **Weather Storms & Tornadoes** (`weather-storms-tornadoes`, client + server) — Adds storms, tornadoes, wind, lots of particle effects and more.
- **CoroUtil** (`coroutil`, client + server) — Shared library mod for Corosus's mods
- **Undead Nights - Zombie Horde Nights / Hordes** (`undead-nights`, client + server) — This Mod adds Horde Nights to the game, with hordes of Zombies hunting the player in a Zombie Apocalypse.
- **Mutants and Zombies** (`mutants-and-zombies`, client + server) — Extra mutant/zombie variants (crawlers, spitters, brutes) wired into Undead Nights horde waves; requires Advanced Wall Climber API.
- **Advanced Wall Climber API** (`advanced-wall-climber-api`, client + server) — Climbing API required by Mutants and Zombies crawlers.
- **Infectious - Zombie Apocalypse** (`infectious-zombie-apocalypse`, client + server) — Large zombie variant pack used in Undead Nights waves. Pack defaults: Infectious structures disabled via datapack; `enableInfection` gamerule false; Infectious guns/heavy gear gated behind Tier 2 Decursio.
- **First Aid** (`first-aid`, client + server) — Body-part health (head/body/limbs). Pack defaults in `defaultconfigs/firstaid-server.toml`: `allowNaturalRegeneration = true` with `naturalRegenMultiplier = 0.35`, `sleepHealPercentage = 0.5`, friendly random damage distribution; bandages/plasters still matter for targeted limb healing.
- **Zombie Awareness** (`zombie-awareness`, client + server) — Smarter more aware zombies (and others), they track you down via blood scent, sound, and light source awareness
- **Enhanced Celestials** (`enhanced-celestials`, client + server) — A mod adding new Lunar Events like blood moons and harvest moons!
- **Horde Moon** (`horde-moon`, client + server) — An add-on for Enhanced Celestials, adding a Zombie Horde Moon
- **CorgiLib** (`corgilib`, client + server) — A library mod containing code used across Corgi Taco's mods.
- **Data Anchor** (`data-anchor`, client + server) — Simple mod with helpful data attaching and networking utilities including attaching data to entities, chunks, players, and worlds with low boilerplate code. Its own system built from the ground up for multiloader...
- **More Zombie Variants** (`more-zombie-variants`, client + server) — This mod replaces vanilla zombies with over 35 unique looks — some are tough guys, some are ladies with custom sounds. You can even tweak spawn rates and extra zombie counts in the config file!

### Guns, Soldiers & Faction Structures

- **[TaCZ] Timeless and Classics Zero** (`timeless-and-classics-zero`, client + server) — The most Immersive and Customizable modern FPS experience in Minecraft - A complete Remaster of the TaC gun mod by the original team.
- **Turret TaCZ Addon** (`turret-tacz`, client + server) — Automated TaCZ-compatible turrets for Minecraft Forge 1.20.1, including direct-fire emplacements, advanced placement previews, and an 81mm mortar. (Some textures are still placeholders.)
- **Simple Enemy** (`simple-enemy`, client + server) — An Addon that works with TaCZ and adds NPCs to the game equipped with weapons from the latter mod, with the goal of balancing the presence of weapons in the game. Now you will have a reason to carry a weapon. Pack sets `enableVillageGarrison = false` in `config/sem-common.toml` so SEM soldiers do not spawn in villages (structure/faction spawns elsewhere unchanged).
- **MCA Reborn** (`minecraft-comes-alive-reborn`, client + server) — Replaces/enhances villagers with MCA characters (interaction, relationships). Universal Forge/Fabric 7.7.3 for 1.20.1; no Architectury required.
- **Berezka's library** (`berezka-library`, client + server) — API/library for Berezka structure mods.
- **The Lost City** (`the-lost-city`, client + server) — Abandoned ruined towns and outposts (Berezka).
- **Abandoned Structures (by Berezka)** (`abandoned-structures-by-berezka`, client + server) — 4 abandoned structures powered by Berezka API
- **The Lost City Saintsrow's Pack** (`tls-saintsrows-pack`, client + server) — Extra city structure pack addon for The Lost City
- **Abandoned Urban Remaster** (`abandoned-urban-remaster`, client + server) — Abandoned urban buildings and ruins
- **Berezka API TaCZ addon** (`the-lost-city-and-tacz`, client + server) — TaCZ/Simple Enemy bridge for Berezka Lost City structures.
- **Russian Army Structures** (`russian-army-structures`, client + server) — Russian faction camps/vehicles for Simple Enemy + TaCZ.
- **US Army Structures** (`us-army-structures`, client + server) — US faction convoys/outposts for Simple Enemy + TaCZ.
- **PMC Structures** (`pmc-structures`, client + server) — PMC compounds for Simple Enemy + TaCZ.
- **Marbled's Arsenal (Legacy)** (`marbleds-arsenal`, client + server) — A mod that adds modern military and tactical armors
- **Miscellaneous Metals (Formerly Marbled's Core)** (`miscellaneous-metals`, client + server) — A mod that adds Steel/Titanium materials for Marbled's Mods, but can be used standalone too

### Bosses & Adventure

- **L_Ender's Cataclysm** (`l_enders-cataclysm`, client + server) — Cataclysm is a mod that adds difficult dungeons, challenging boss-fights and powerful items.
- **Lionfish-API** (`lionfish-api`, client + server) — Very Light Animation Api
- **Bosses of Mass Destruction Forge** (`bosses-of-mass-destruction-forge`, client + server) — WIP mod that adds boss fights to Minecraft
- **CERBON's API** (`cerbons-api`, client + server) — A library mod for CERBON's Minecraft Mods
- **Mowzie's Mobs** (`mowzies-mobs`, client + server) — Mowzie's Mobs adds a variety of fictional creatures to Minecraft, priding itself in unique AI, rich atmosphere, and fluid animations. Prove your might against new bosses and enemies and claim their magical abilities...
- **AttributeFix** (`attributefix`, client + server) — Removes arbitrary limits on Minecraft's attribute system. Fixes MANY mods!

### Structures (YUNG & Berezka The Lost City)

- **YUNG's API** (`yungs-api`, client + server) — Library mod for YUNG's mods.
- **YUNG's Better Dungeons** (`yungs-better-dungeons`, client + server) — A complete redesign of Minecraft's dungeons!
- **YUNG's Better Nether Fortresses** (`yungs-better-nether-fortresses`, client + server) — A complete redesign of Minecraft's Nether fortresses!
- **YUNG's Better Strongholds** (`yungs-better-strongholds`, client + server) — A complete redesign of Minecraft's strongholds!
- **YUNG's Better Mineshafts** (`yungs-better-mineshafts`, client + server) — A long-awaited and much-needed abandoned mineshaft overhaul!
- **Little Structures** (`little-structures`, client + server) — 30+ small atmospheric vanilla-friendly ruins & camps
- **STRAYED FATES: Forsaken** (`strayed-fates-forsaken`, client + server) — Overgrown/abandoned watchtowers, cabins, and ruins
- **Abandoned structures** (`abandoned-structures`, client + server) — Small abandoned houses and ruins
- **Hopo Better Ruined Portals** (`hopo-better-ruined-portals`, client + server) — Overhauled ruined portals
- **Hopo Better Underwater Ruins** (`hopo-better-underwater-ruins`, client + server) — Overhauled ocean ruins
- **YUNG's Better Desert Temples** (`yungs-better-desert-temples`, client + server) — Overhauled desert temples
- **YUNG's Better Ocean Monuments** (`yungs-better-ocean-monuments`, client + server) — Overhauled ocean monuments
- **YUNG's Better Witch Huts** (`yungs-better-witch-huts`, client + server) — Overhauled swamp witch huts
- **YUNG's Better Jungle Temples** (`yungs-better-jungle-temples`, client + server) — Overhauled jungle temples
- **YUNG's Bridges** (`yungs-bridges`, client + server) — Naturally generated bridges
- **YUNG's Extras** (`yungs-extras`, client + server) — Extra vanilla+ structures and desert wells/features
- **The Lost City** (`the-lost-city` + `berezka-library`, client + server) — Compact abandoned towns/roads (Berezka). McJty Lost Cities removed.

### Magic & Melee

- **Ars Nouveau** (`ars-nouveau`, client + server) — Craft spells and construct magical automations
- **Geckolib** (`geckolib`, client + server) — A 3D animation library for entities, blocks, items, armor, and more!
- **Patchouli** (`patchouli`, client + server) — Accessible, Data-Driven, Dependency-Free Documentation for Minecraft Modders and Pack Makers
- **Curios API** (`curios`, client + server) — A flexible and expandable accessory/equipment API for users and developers.
- **Simply Swords** (`simply-swords`, client + server) — Adds Spears, Glaives, Chakrams, Katanas, Greathammer/axes, Rapiers, and many more weapons!
- **Simply Tooltips** (`simply-tooltips`, client only) — Modern data driven tooltip rendering
- **Fzzy Config** (`fzzy-config`, client + server) — Config API with automatic GUIs, powerful validation options, server-client sync, and more!
- **Spartan Weaponry** (`spartan-weaponry`, client + server) — Weapons Galore! A whole new arsenal of weaponry made for Minecraft!
- **Kotlin for Forge** (`kotlin-for-forge`, client + server) — Adds a Kotlin language loader and provides some optional utilities.

### Tech, Power & Storage

- **Immersive Engineering** (`immersiveengineering`, client + server) — Retrofuturism, industry and multiblocks!
- **Immersive Petroleum** (`immersivepetroleum`, client + server) — Adds oil and oil processing to Immersive Engineering
- **Immersive Convergence** (`immersive-convergence`, client + server) — API required by Immersive Technology
- **Immersive Technology** (`mct-immersive-technology`, client + server) — Steam boilers, turbines, alternators, and solar towers for IE
- **Immersive Fixes** (`immersive-fixes`, client + server) — Bug fixes and QoL backports for IE 1.20.1
- **More Immersive Wires** (`more-immersive-wires`, client + server) — IE wire relays & cables for AE2 ME networks
- **Immersive Posts** (`immersiveposts`, client + server) — Extendable treated-wood, aluminum, and steel utility posts
- **Alternating Flux** (`alternating-flux-neoforge`, client + server) — Long-distance, low-loss super-high-voltage IE power tier
- **Engineered Schematics** (`engineered-schematics`, client + server) — Holographic build guides for IE multiblocks
- **Just Enough Immersive Multiblocks** (`jei-multiblocks`, client only) — JEI recipes and material lists for IE multiblocks
- **Engineer's Decor Re:Vived** (`engineers-decor-revived`, client + server) — Industrial workshop decor, hoppers, and machines
- **Immersive Balance + Ore Doubling** (`immersive-engineering-ore-doubling`, server only) — Restores 2x IE ore doubling
- **Applied Energistics 2** (`ae2`, client + server) — AE2: A popular automation and storage mod
- **GuideME** (`guideme`, client + server) — A guidebook toolkit for mods and modpack makers alike with comfortable markdown formatting, and live 3d scenes!
- **Ender IO** (`enderio`, client + server) — Ender IO is a full-featured tech mod. It has armor, tools, weapons, machines, conduits, inventory management, mobs, etc.
- **Almost Unified** (`almostunified`, client + server) — Unify all resources.

### Building & Decoration

- **Chipped** (`chipped`, client + server) — Every block deserves a friend.
- **Athena** (`athena-ctm`, client only) — A crossplatform (Forge/Fabric) solution to connected block textures for 1.19.4+
- **Resourceful Lib** (`resourceful-lib`, client + server) — Resourceful Lib
- **Macaw's Roofs** (`macaws-roofs`, client + server) — Build roofs with actual roofs instead of stairs!
- **Macaw's Bridges** (`macaws-bridges`, client + server) — A simple mod that adds a lot of bridges!
- **Macaw's Windows** (`macaws-windows`, client + server) — Adds lots of Windows, Mosaic Glass, Blinds, Shutters, Curtains and more...!
- **Macaw's Doors** (`macaws-doors`, client + server) — Adds vanilla doors with every wood color and new unique doors! Such as western, garage, shoji and more...!
- **Macaw's Fences and Walls** (`macaws-fences-and-walls`, client + server) — Adds new vanilla styled fences, walls and gates!
- **Macaw's Lights and Lamps** (`macaws-lights-and-lamps`, client + server) — Adds vanilla styled lamps, torches, street lamps, paper lamps, wall lamps, slabs... Make your world brighter!
- **FramedBlocks** (`framedblocks`, client + server) — Fancy building blocks
- **Every Compat (Wood Good)** (`every-compat`, client + server) — Universal Wood Compat: Quark, Twilight Forest, Twigs, Another Furniture, Farmers Delight, Macaw's,  Valhelsia, Architects Palette, Deco Blocks, Crayfish FM
- **Moonlight Lib** (`moonlight`, client + server) — dynamic data pack and registration, villager activities, custom map marker and a lot more
- **Farmer's Delight** (`farmers-delight`, client + server) — A cozy expansion to farming and cooking!

### Biomes (vanilla-block overhauls)

- **Terralith** (`terralith`, client + server) — Explore almost 100 new biomes consisting of both realism and light fantasy, using just Vanilla blocks. Complete with several immersive structures to compliment the overhauled terrain.
- **Incendium Legacy** (`incendium`, client + server) — A nether biome overhaul combined with challenging structures to conquer, unique weapons to obtain, and tricky mobs to defeat.
- **Nullscape** (`nullscape`, client + server) — Transforms the boring Vanilla end into an alien dimension with the most surreal terrain imaginable. Topped with a couple of new biomes to add to the experience, whilst keeping the end desolate.

### QoL, Map & UI

- **JourneyMap** (`journeymap`, client + server) — Real-time map used for mapping in-game or your browser as you explore.
- **Waystones** (`waystones`, client + server) — Teleport from waystone to waystone or craft magical scrolls to warp.
- **Balm** (`balm`, client + server) — Abstraction Layer for Multi-Loader Mods
- **Nature's Compass** (`natures-compass`, client + server) — Allows you to locate biomes anywhere in the world.
- **Just Enough Items (JEI)** (`jei`, client + server) — View Items and Recipes
- **MezzConfig** (`mezzconfig`, client + server) — Simple configuration library for Minecraft Mods
- **Jade 🔍** (`jade`, client + server) — Shows information about what you are looking at. (Hwyla/Waila fork for Minecraft 1.16+)
- **Polymorph** (`polymorph`, client + server) — No more recipe conflicts! Adds an option to choose the crafting result if more than one is available.
- **Controlling** (`controlling`, client only) — Adds a search bar to the Key-Bindings menu
- **Searchables** (`searchables`, client only) — Searchables is a library mod that adds helper methods that allow for searching and filtering elements based on components, as well as offering built in auto-complete functionality.
- **Architectury API** (`architectury-api`, client + server) — An intermediary api aimed to ease developing multiplatform mods.
- **Cloth Config API** (`cloth-config`, client + server) — Configuration Library for Minecraft Mods
- **Sophisticated Core** (`sophisticated-core`, client + server) — Shared core library for Sophisticated Backpacks
- **Sophisticated Backpacks** (`sophisticated-backpacks`, client + server) — Upgradeable backpacks with pickup, magnet, feeding, and compacting upgrades
- **Better Questing** (`better-questing`, client + server) — Tiered quest book and progression tracker
- **Better Questing - Standard Expansion** (`better-questing-standard-expansion`, client + server) — Standard tasks and rewards (crafting, retrieval, hunt, location, command) for Better Questing
- **Decursio Stages** (`decursio-stages`, client + server) — Stage command rewards from Better Questing milestones (item restriction locks disabled; restrictions folder empty)
- **[ETF] Entity Texture Features** (`entitytexturefeatures`, client only) — Emissive, Random & Custom texture support for entities in resourcepacks just like Optifine but for Fabric

### Performance, Backups & Server Utilities

- **ModernFix** (`modernfix`, client + server) — All-in-one mod that improves performance, reduces memory usage, and fixes many bugs. Compatible with all your favorite performance mods!
- **FerriteCore** (`ferrite-core`, client + server) — Memory usage optimizations
- **Embeddium** (`embeddium`, client only) — A powerful, mod-friendly, FOSS client performance mod for NeoForge
- **Oculus** (`oculus`, client only) — Unofficial Fork of "Iris", made to work with FML
- **Radium** (`radium`, server only) — Radium is an Unofficial Fork of CaffeineMC's "Lithium", made to work with Forge Mod Loader.
- **AI Improvements: Performance Tuning** (`ai-improvements`, client + server) — Performance improvements for vanilla AI, with  the ability to turn off certain AI behaviors
- **Chunky** (`chunky`, client + server) — Pre-generates chunks, quickly and efficiently
- **spark** (`spark`, client + server) — spark is a performance profiler for Minecraft clients, servers and proxies.
- **Clumps** (`clumps`, client + server) — Clumps XP orbs together to reduce lag
- **Noisium** (`noisium`, client + server) — Optimises worldgen performance for a better gameplay experience.
- **Too Fast** (`too-fast`, server only) — Removes vanilla "moved too quickly!" rubberbanding during tornados/fast travel
- **ServerCore** (`servercore`, client + server) — A mod that aims to optimize the minecraft server.
- **Alternate Current** (`alternate-current`, server only) — An efficient and non-locational redstone dust implementation
- **Placebo** (`placebo`, client + server) — Placebo is a library used by most of my mods. It does not provide any game-relevant features on its own (save for maybe a couple debug commands).
- **FastFurnace** (`fastfurnace`, client + server) — Performance optimizations for the furnace
- **FastSuite** (`fastsuite`, client + server) — Optimizations for the entire recipe system!
- **FTB Library** (`ftb-library`, client + server) — Shared library required by FTB mods.
- **FTB Teams** (`ftb-teams`, client + server) — Team/party system used by FTB Chunks and related mods.
- **FTB Chunks** (`ftb-chunks`, client + server) — Chunk claiming and map overlay for teams.
- **FTB Essentials** (`ftb-essentials`, client + server) — Common server commands (homes, warps, RTP, etc.).
- **FTB Ranks** (`ftb-ranks`, client + server) — Permission ranks for servers.
- **FTB Backups 2** (`ftb-backups-2`, server only) — Scheduled automatic world backups.
- **PolyLib** (`polylib`, server only) — A Minecraft lib used for all of CreeperHosts mods

