# Dundercraft

![Two survivors watch a zombie horde gather in a rain-soaked ruined city at dusk](docs/images/horde-at-dusk.webp)

*Dundercraft concept art.*

You have time for one more supply run before dark. Do you search the next building or get home and shore up the gate? In **Dundercraft**, what you bring back from the ruins determines what you can build and who you can keep safe when the next horde arrives.

**Minecraft Java Edition 1.20.1 · Forge 47.4.28 · Java 17**

**[Download v1.0.13 for Prism Launcher][download]** · [Release notes][release] · [Mod list](#mods-in-v1013) · [Host a server](#host-a-server) · [Contributing](CONTRIBUTING.md)

## Play v1.0.13

**Prepare for horde night.** The release config schedules Undead Nights every five in-game days. Extra waves can follow the first, with elite and demolition zombies among the attackers. Between events, Zombie Awareness lets mobs investigate sound, blood scent, and light. A late trip home can bring trouble right to the gate. [Horde settings][hordes]

**Ride out the storm.** Weather2 sends localized storms across the Overworld. When one turns into a tornado, it can pick up players and tear loose blocks. A clear morning can turn into an afternoon sheltering in a ruin and waiting for a way home. [Weather, Storms & Tornadoes][weather]

**Scavenge beyond your walls.** Search Berezka's ruined towns and factories, detour through overgrown structures, and keep an eye out for armed patrols. Simple Enemy puts TaCZ-equipped soldiers in the world, and faction sites include U.S. convoys, Russian camps, and PMC compounds. Decide whether the supplies are worth crossing an occupied site. [Simple Enemy][soldiers]

**Build something worth defending.** Grow and cook food with Farmer's Delight, upgrade your armor and weapons, and turn salvage into a working base. Immersive Engineering gives you machines and power to build toward, while Applied Energistics 2 helps keep supplies organized. Play solo or split scouting, farming, and defense with friends on a dedicated server. FTB Teams and FTB Chunks let your group form a team and claim a home.

**Explore farther.** YUNG's dungeons and strongholds give you reasons to go underground. Terralith, Incendium, and Nullscape reshape all three dimensions. Build up melee gear or Ars Nouveau spells, then take on bosses from Cataclysm and Mowzie's Mobs. Start a new world to see the terrain and structures together.

| Scavenging the city | Getting ready for nightfall |
| --- | --- |
| ![A scavenger looks out from an abandoned storefront onto a vine-covered city street](docs/images/city-scavenge.webp) | ![Two survivors sort gear in a lantern-lit workshop beside crops and a fortified gate](docs/images/settlement-workshop.webp) |

*Dundercraft concept art.*

## In local playtest

The [v1.0.13 download][download] contains the released experience above. These additions are in testing.

- **A quest book with equipment milestones.** Better Questing gives early survival and scavenging a set of goals (press **Grave Accent** `` ` `` or check **Options → Controls → Key Binds** for BetterQuesting; there is no physical quest book item), laying out milestones toward firearms and perimeter defenses, industrial equipment, and eventually AE2 storage. Sophisticated Backpacks give supply runs more carrying room.
- **Different threats as hordes progress.** Playtest wave lists add crawlers and runners early, spitters in later waves, and brutes as the sequence advances. The mix draws from Mutants and Zombies and Infectious.
- **Build and defend a town.** [MCA Reborn][mca] gives villagers richer interactions and relationships, and fresh worlds start inside a walled Lost City village compound (`the_lost_city:villages_city`) with neighbors already nearby. Build homes and farms around your shelter, get to know your neighbors, and give your group a town to defend.
- **Atmospheric audio and acoustics.** Sound Physics Remastered adds block-based sound attenuation and reverb, while Biome Music and Eerie Music swap in darker ambient and biome-aware tracks.

<details>
<summary>Local playtest mod list</summary>

| Mod | What it does | Runs on |
| --- | --- | --- |
| Advanced Wall Climber API | Dependency for Mutants and Zombies. | Client + server |
| Better Questing | Pack quest book and progression milestones. | Client + server |
| Better Questing Standard Expansion | Quest task and reward types. | Client + server |
| Biome Music | Plays biome- and situation-aware background music (caves, night, water, dimensions). | Client only |
| Cupboard | Utility library required by Biome Music. | Client only |
| Dundercraft SEM Rules | Village guards and PMC weapon-drop changes. | Server only |
| Eerie Music | Replaces vanilla tracks and adds night music for Biome Music. | Client only |
| Infectious | Additional undead in playtest waves. | Client + server |
| MCA Reborn | Villager interactions and relationships for towns you build. | Client + server |
| Mutants and Zombies | Mutants, crawlers, and other wave variants. | Client + server |
| Sophisticated Backpacks | Upgradeable backpacks for supply runs. | Client + server |
| Sophisticated Core | Dependency for Sophisticated Backpacks. | Client + server |
| Sound Physics Remastered | Adds realistic sound attenuation, absorption, and acoustic reverb. | Client only |

</details>

### MCA Reborn: interacting with villagers

On first join, MCA opens character customization (`launchIntoDestiny`) while keeping you in the village compound (`allowDestinyTeleportation` is disabled). Vanilla villagers and zombie villagers are replaced by MCA villagers.

- **Talk and build rapport.** Right-click a villager to open the interaction wheel and choose **Interact** (chat, joke, greet, story, flirt). Match topics to each villager's **Personality** and current **Mood**; repeating interactions triggers temporary fatigue.
- **Gifts and friendship.** Use **Gift** (or right-click with an item) to raise hearts. Vary what you give to avoid gift desaturation, and note that buckets are blocked from villager interactions. Reaching **40 hearts** makes a villager a **Friend**.
- **Chores, hiring, and guards.** Open **Command** to tell villagers to **Follow Me**, **Stay Here**, or **Go Home**, or **Hire** them for **Work** chores (**Chopping**, **Harvesting**, **Fishing**, **Hunting**, **Prospecting**, **Cooking**—supply matching tools). In a managed village, **Special → Professions** lets you assign **Guard** or **Archer** roles and toggle **Armor** or **Combat** (`guardsTargetMonsters` is off by default; dedicated servers add PMC garrisons via Dundercraft SEM Rules).
- **Romance, marriage, and family.** Gift a **Bouquet** at **10 hearts**, an **Engagement Ring** (or Rose Gold variant) at **50 hearts**, and a **Wedding Ring** at **100 hearts** to marry. Married spouses can **Procreate** (keep a **Crib** ready; Golden Apples speed up child growth) and children can also run chores. Use a **Whistle** to call family, a **Villager Tracker** to locate named villagers, a **Matchmaker's Ring** to pair adult villagers, or **Divorce Papers** from a Cleric to separate.
- **Villages, Blueprints, and ranks.** Craft a **Blueprint** (`mca:blueprint`) and right-click inside your settlement to open the village map, villager list, and **Catalog**, or register rooms with **Add Room** / **Add Building** (at least **3 buildings** form a village). Meeting rank tasks—population, total hearts, and buildings such as a **Town Center**, **Infirmary**, **Inn**, **Armory**, **Library**, or **Graveyard**—promotes you from **Peasant** through **Merchant**, **Noble**, **Mayor**, and **Monarch**, unlocking higher marriage/birth limits, guard slots, and emerald **Taxes**.
- **Infection and revival.** Gift a Golden Apple to cure an infected villager. Dead villagers are buried in nearby **Graveyard** headstones and can be revived with a **Staff of Life** or the Grim Reaper's **Scythe**.

## Install with Prism Launcher

1. Install [Prism Launcher][prism] and download [Dundercraft-1.20.1.mrpack][download].
2. In Prism, choose **Add Instance → Import** and select the downloaded file. The pack sets Minecraft 1.20.1 and Forge 47.4.28. Select a Java 17 runtime if Prism prompts.
3. Launch the instance. For multiplayer, use the same pack revision as the server.

### Windows PowerShell installer

Run the [Prism installer][prism-script] from a Git checkout so it can copy the pack's configs and resource packs. For v1.0.13, use these commands.

```powershell
git clone --branch v1.0.13 https://github.com/tjmeltesen/Dundercraft-modpack.git
Set-Location Dundercraft-modpack
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\client\install-prism.ps1
```

The script creates or syncs the Dundercraft instance under `%APPDATA%\PrismLauncher` by default and installs Temurin 17 if needed. Refresh Prism afterward.

Oculus and Embeddium are included on the client. For optional shaders, put an Oculus-compatible shader pack in the instance's `shaderpacks` folder and select it from the in-game shader menu.

## Host a server

On Oracle Linux or Ubuntu with Git, curl, and Python 3, use the same tag as your players.

```bash
git clone --branch v1.0.13 https://github.com/tjmeltesen/Dundercraft-modpack.git ~/Dundercraft-modpack
cd ~/Dundercraft-modpack
bash server/install-oracle.sh ~/dundercraft-server
```

The installer uses Java 17 or installs Temurin 17, sets up Forge, verifies server mod downloads against SHA-512 hashes, and copies the pack configs. It writes `eula=true` to `eula.txt`, so review the [Minecraft EULA][eula] before running it.

The sync script stages bundled datapacks under `datapacks-pending` for a fresh install. To enable them before the world generates, copy them into the default world's datapack directory and start the server.

```bash
mkdir -p ~/dundercraft-server/world/datapacks
cp -r ~/dundercraft-server/datapacks-pending/. ~/dundercraft-server/world/datapacks/
~/dundercraft-server/start.sh
```

Players connect to your server address on port 25565 by default. Run `assetsync apply` in the server console after startup to publish the staged required resource pack. [AssetSync notes](server/assetsync-README.txt)

For a server tracking `main`, clone the repository without the tag flag and run the same installer. After stopping that server, run `~/dundercraft-server/update.sh` to pull changes and resync. For a release-tag checkout, switch to the desired release tag and rerun `server/install-oracle.sh`. Keep the clients on the same revision.

On the production Oracle server, pushes to `main` deploy automatically through [`.github/workflows/deploy-oracle.yml`](.github/workflows/deploy-oracle.yml) (with a `workflow_dispatch` manual trigger and `server/deploy-oracle.sh` / `server/sync-mods.sh` retained as manual fallbacks).

## Mods in v1.0.13

All 129 entries from the [v1.0.13 manifest][release-manifest], including dependencies. The manifest has exact versions, download sources, and hashes.

<details>
<summary>Weather and hordes</summary>

| Mod | What it does | Runs on |
| --- | --- | --- |
| CorgiLib | Shared code library for mods by Corgi Taco. | Client + server |
| CoroUtil | Shared code library used by Weather2 and Zombie Awareness. | Client + server |
| Data Anchor | Lets other mods attach and synchronize data on entities, chunks, and worlds. | Client + server |
| Enhanced Celestials | Adds lunar events such as Blood Moons and Harvest Moons. | Client + server |
| Horde Moon | Adds a zombie-themed moon event to Enhanced Celestials. | Client + server |
| Undead Nights - Zombie Horde Nights / Hordes | Sends waves of zombies after players on scheduled horde nights. | Client + server |
| Weather, Storms & Tornadoes | Adds localized storms, wind, and destructive tornadoes. | Client + server |
| Zombie Awareness | Lets mobs investigate sound, blood scent, and light. | Client + server |

</details>

<details>
<summary>Soldiers and military equipment</summary>

| Mod | What it does | Runs on |
| --- | --- | --- |
| Berezka API TaCZ addon | Integrates TaCZ and Simple Enemy with Berezka's structures. | Client + server |
| Berezka's library | Shared world-generation tools for Berezka's structure mods. | Client + server |
| Marbled's Arsenal (Legacy) | Adds military-style armor and tactical gear. | Client + server |
| Miscellaneous Metals (Formerly Marbled's Core) | Adds metals such as steel and titanium for mods including Marbled's Arsenal. | Client + server |
| PMC Structures | Adds private military contractor sites to the world. | Client + server |
| Russian Army Structures | Adds Russian faction camps and vehicle sites. | Client + server |
| Simple Enemy | Adds armed NPCs, including faction patrols and recruitable PMC units. | Client + server |
| Timeless and Classics Zero (TaCZ) | Adds craftable firearms, attachments, and ammunition. | Client + server |
| Turret TaCZ Addon | Adds automated defenses that use TaCZ equipment. | Client + server |
| US Army Structures | Adds U.S. faction convoys and other military sites. | Client + server |

</details>

<details>
<summary>Ruins and structures</summary>

| Mod | What it does | Runs on |
| --- | --- | --- |
| Abandoned structures | Adds small abandoned buildings and ruins. | Client + server |
| Abandoned Structures (by Berezka) | Scatters Berezka's abandoned buildings across the world. | Client + server |
| Abandoned Urban Remaster | Adds ruined urban buildings to explore. | Client + server |
| Hopo Better Ruined Portals | Reworks ruined portal structures. | Client + server |
| Hopo Better Underwater Ruins | Expands and reworks underwater ruins. | Client + server |
| Little Structures | Scatters small structures, camps, and ruins to discover. | Client + server |
| STRAYED FATES: Forsaken | Adds overgrown ruins, cabins, and watchtowers. | Client + server |
| The Lost City | Adds abandoned towns, factories, and other remnants of civilization. | Client + server |
| The Lost City Saintsrow's Pack | Adds more city structures to The Lost City. | Client + server |
| YUNG's API | Shared world-generation library for YUNG's mods. | Client + server |
| YUNG's Better Desert Temples | Rebuilds desert temples with larger layouts and new traps. | Client + server |
| YUNG's Better Dungeons | Replaces vanilla monster rooms with more elaborate dungeons. | Client + server |
| YUNG's Better Jungle Temples | Reworks jungle temples with new layouts and puzzles. | Client + server |
| YUNG's Better Mineshafts | Replaces abandoned mineshafts with larger, more varied layouts. | Client + server |
| YUNG's Better Nether Fortresses | Reworks Nether fortresses with new layouts and rooms. | Client + server |
| YUNG's Better Ocean Monuments | Rebuilds ocean monuments with more elaborate interiors. | Client + server |
| YUNG's Better Strongholds | Expands strongholds into larger underground complexes. | Client + server |
| YUNG's Better Witch Huts | Reworks witch huts with more detailed designs. | Client + server |
| YUNG's Bridges | Generates bridges across rivers and other terrain. | Client + server |
| YUNG's Extras | Adds small landmarks and variations on vanilla features. | Client + server |

</details>

<details>
<summary>Bosses and adventure</summary>

| Mod | What it does | Runs on |
| --- | --- | --- |
| AttributeFix | Raises vanilla attribute limits so values such as boss health work as configured. | Client + server |
| Bosses of Mass Destruction Forge | Adds bosses to seek out and fight. | Client + server |
| CERBON's API | Shared code library for mods by CERBON. | Client + server |
| L_Ender's Cataclysm | Adds difficult dungeons, bosses, and equipment. | Client + server |
| Lionfish-API | Provides animation tools used by mods such as Cataclysm. | Client + server |
| Mowzie's Mobs | Adds creatures with distinctive combat behaviors, including bosses. | Client + server |

</details>

<details>
<summary>Magic and melee</summary>

| Mod | What it does | Runs on |
| --- | --- | --- |
| Ars Nouveau | Lets players assemble custom spells and build magical automation. | Client + server |
| Curios API | Provides shared equipment slots for modded accessories. | Client + server |
| Fzzy Config | Provides configuration files, menus, and syncing for other mods. | Client + server |
| Geckolib | Provides animated models for modded creatures, items, and blocks. | Client + server |
| Kotlin for Forge | Lets Forge run mods written in Kotlin. | Client + server |
| Patchouli | Provides in-game guidebooks used by other mods. | Client + server |
| Simply Swords | Adds melee weapons with varied styles and special effects. | Client + server |
| Simply Tooltips | Provides styled item tooltips for supported mods. | Client only |
| Spartan Weaponry | Adds melee and ranged weapon types such as spears and crossbows. | Client + server |

</details>

<details>
<summary>Industry, power, and storage</summary>

| Mod | What it does | Runs on |
| --- | --- | --- |
| Almost Unified | Consolidates equivalent materials from different mods. | Client + server |
| Alternating Flux | Adds a higher-voltage tier for efficient long-distance power transmission. | Client + server |
| Applied Energistics 2 | Adds networked item storage and automated crafting. | Client + server |
| Ender IO | Adds conduits, machines, and automation tools. | Client + server |
| Engineer's Decor Re:Vived | Adds industrial building blocks and workshop utilities. | Client + server |
| Engineered Schematics | Shows construction guides for Immersive Engineering multiblocks. | Client + server |
| GuideME | Provides in-game guides with interactive 3D examples. | Client + server |
| Immersive Balance + Ore Doubling | Restores double output from Immersive Engineering ore processing. | Server only |
| Immersive Convergence | Shared technical library used by Immersive Technology. | Client + server |
| Immersive Engineering | Adds wires, generators, and factory machines built from multiple blocks. | Client + server |
| Immersive Fixes | Fixes bugs and backports improvements for Immersive Engineering. | Client + server |
| Immersive Petroleum | Adds oil extraction, refining, and petroleum-powered machinery. | Client + server |
| Immersive Posts | Adds extendable posts for mounting Immersive Engineering wiring. | Client + server |
| Immersive Technology | Adds more ways to generate power, including steam turbines and solar towers. | Client + server |
| Just Enough Immersive Multiblocks | Shows Immersive Engineering machines and their materials in JEI. | Client only |
| More Immersive Wires | Adds wire connections for systems including AE2 networks. | Client + server |

</details>

<details>
<summary>Food and building</summary>

| Mod | What it does | Runs on |
| --- | --- | --- |
| Athena | Provides connected textures for blocks from supported mods. | Client only |
| Chipped | Adds decorative variations of familiar blocks. | Client + server |
| Every Compat (Wood Good) | Lets supported building mods use wood types from other mods. | Client + server |
| Farmer's Delight | Adds crops, cooking tools, and more ways to prepare meals. | Client + server |
| FramedBlocks | Adds shaped blocks you can cover with other block materials. | Client + server |
| Macaw's Bridges | Adds craftable bridges and railings. | Client + server |
| Macaw's Doors | Adds doors in more woods and styles. | Client + server |
| Macaw's Fences and Walls | Adds more fence, gate, and wall designs. | Client + server |
| Macaw's Lights and Lamps | Adds lighting fixtures for interiors, streets, and paths. | Client + server |
| Macaw's Roofs | Adds shaped roof blocks for buildings. | Client + server |
| Macaw's Windows | Adds buildable windows in multiple styles. | Client + server |
| Moonlight Lib | Provides shared tools for mods such as Every Compat. | Client + server |
| Resourceful Lib | Provides shared tools for mods such as Chipped. | Client + server |

</details>

<details>
<summary>Terrain and biomes</summary>

| Mod | What it does | Runs on |
| --- | --- | --- |
| Incendium Legacy | Adds Nether terrain, biomes, structures, and challenges. | Client + server |
| Nullscape | Reshapes the End with larger terrain features and new biomes. | Client + server |
| Terralith | Adds Overworld terrain and biomes using vanilla blocks. | Client + server |

</details>

<details>
<summary>Maps, interface, and client visuals</summary>

| Mod | What it does | Runs on |
| --- | --- | --- |
| Architectury API | Lets mods share code across different mod loaders. | Client + server |
| Balm | Provides shared cross-loader tools for mods such as Waystones. | Client + server |
| Better Questing | Tiered quest book and progression tracker. | Client + server |
| Better Questing - Standard Expansion | Standard tasks and rewards for Better Questing. | Client + server |
| Cloth Config API | Provides configuration screens for other mods. | Client + server |
| Controlling | Adds search and conflict detection to the key bindings menu. | Client only |
| Entity Model Features | Lets resource packs change entity models and animations. | Client only |
| Entity Texture Features | Supports varied and emissive entity textures from resource packs. | Client only |
| Fancy Hotbar | Lets resource packs style the hotbar. | Client only |
| Fog Looks Good Now (Port) | Brings fog closer and supports different fog by cave or biome. | Client only |
| Jade | Identifies the block or entity you're looking at. | Client + server |
| JourneyMap | Maps the world as you explore and lets you mark waypoints. | Client + server |
| Just Enough Items (JEI) | Shows items, crafting recipes, and ingredient uses. | Client + server |
| MezzConfig | Provides a configuration library for mods such as JEI. | Client + server |
| Nature's Compass | Helps locate a selected biome. | Client + server |
| Polymorph | Lets you choose an output when recipes share the same inputs. | Client + server |
| Searchables | Provides search tools for mods such as Controlling. | Client only |
| Sophisticated Backpacks | Upgradeable backpacks with pickup, magnet, feeding, and compacting upgrades. | Client + server |
| Sophisticated Core | Shared core library for Sophisticated Backpacks. | Client + server |
| Waystones | Adds discoverable and craftable teleport points. | Client + server |

</details>

<details>
<summary>Multiplayer, performance, and compatibility</summary>

| Mod | What it does | Runs on |
| --- | --- | --- |
| AI Improvements: Performance Tuning | Reduces the processing cost of some mob AI tasks. | Client + server |
| Alternate Current | Makes redstone dust updates more efficient. | Server only |
| AssetSync | Distributes server-required resource packs to connected players and checks their versions. | Client + server |
| Chunky | Generates chunks ahead of time to reduce work during exploration. | Client + server |
| Clumps | Combines nearby experience orbs to reduce entity load. | Client + server |
| Dreadhollow Meteorite Compatibility Fix | Addresses an AE2 meteorite generation conflict with Terralith's Dreadhollow biome. | Client + server |
| Embeddium | Improves client rendering performance. | Client only |
| FastFurnace | Reduces the cost of finding furnace recipes. | Client + server |
| FastSuite | Speeds up recipe lookups across the crafting system. | Client + server |
| FerriteCore | Reduces memory use. | Client + server |
| Forgified Fabric API | Provides Fabric APIs on Forge for compatible Fabric mods. | Client only |
| FTB Backups 2 | Creates automatic world backups. | Server only |
| FTB Chunks | Adds a map and lets teams claim chunks. | Client + server |
| FTB Essentials | Adds server commands for homes, warps, and teleport requests. | Client + server |
| FTB Library | Provides shared code and interface tools for FTB mods. | Client + server |
| FTB Ranks | Lets server admins assign permissions by rank. | Client + server |
| FTB Teams | Lets players form teams and share access to supported features. | Client + server |
| ModernFix | Improves load times, memory use, and mod compatibility. | Client + server |
| Necronomicon API | Provides shared tools for mods by ElocinDev and other projects. | Client only |
| Noisium | Speeds up world generation. | Client + server |
| Oculus | Adds shader pack support to the Forge client. | Client only |
| Placebo | Provides shared code for mods such as FastSuite and FastFurnace. | Client + server |
| PolyLib | Provides shared code for mods such as FTB Backups 2. | Server only |
| Radium | Optimizes game logic such as entity and block ticking. | Server only |
| ServerCore | Reduces server tick load and provides performance settings. | Client + server |
| Sinytra Connector | Lets selected Fabric mods run on Forge. | Client only |
| spark | Profiles tick time, memory use, and other performance data. | Client + server |
| Too Fast | Prevents movement checks from snapping players back at high speeds. | Server only |

</details>

## Credits

- **Mod showcases** · PeteMC's [Undead Nights gallery][undead-gallery], Berezka's [The Lost City][lost-city], and Stardust Labs' [Terralith gallery][terralith] show their respective mods.
- **Resource packs** · FreshLX's [Fresh Animations][fresh], Tissou's [Zombie Pack][tissou], Dark Atmosphere 2.0, and Vorlaut's [Fancy Hotbar: Apocalypse style][hotbar].
- **README artwork** · Three original AI-generated voxel illustrations created for Dundercraft. They depict imagined scenes inspired by the pack.

[release]: https://github.com/tjmeltesen/Dundercraft-modpack/releases/tag/v1.0.13
[download]: https://github.com/tjmeltesen/Dundercraft-modpack/releases/download/v1.0.13/Dundercraft-1.20.1.mrpack
[release-manifest]: https://github.com/tjmeltesen/Dundercraft-modpack/blob/v1.0.13/mods-manifest.json
[hordes]: https://github.com/tjmeltesen/Dundercraft-modpack/blob/v1.0.13/config/undeadnights_difficulty_config.json
[weather]: https://www.curseforge.com/minecraft/mc-mods/weather-storms-tornadoes
[soldiers]: https://www.curseforge.com/minecraft/mc-mods/tacz-simple-enemy
[mca]: https://modrinth.com/mod/minecraft-comes-alive-reborn
[prism]: https://prismlauncher.org/download/
[prism-script]: https://github.com/tjmeltesen/Dundercraft-modpack/blob/v1.0.13/client/install-prism.ps1
[eula]: https://www.minecraft.net/en-us/eula
[undead-gallery]: https://modrinth.com/mod/undead-nights/gallery
[lost-city]: https://www.curseforge.com/minecraft/mc-mods/the-lost-city
[terralith]: https://modrinth.com/datapack/terralith/gallery
[fresh]: https://modrinth.com/resourcepack/fresh-animations
[tissou]: https://www.curseforge.com/minecraft/texture-packs/tissous-zombie-pack-optifine-1-7x-1-20
[hotbar]: https://www.curseforge.com/minecraft/texture-packs/fh-as
