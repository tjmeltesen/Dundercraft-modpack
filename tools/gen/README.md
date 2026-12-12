# Rebuild the Better Questing book

Edit `quests.json` and run the generator with a JDK 17 or newer, BetterQuesting Forge 4.0.71 and Gson 2.10.1. From the repo root in PowerShell, set `$bqJar` and `$gsonJar` to the installed jar paths.

```powershell
$classes = Join-Path $env:TEMP 'dundercraft-questbook-classes'
New-Item -ItemType Directory -Force $classes | Out-Null
$questbookClasspath = "$classes;$bqJar;$gsonJar"
javac --release 17 -cp $questbookClasspath -d $classes tools/gen/GenQuests.java
java -cp $questbookClasspath GenQuests tools/gen/quests.json config/betterquesting/data
```

Commit changes to the spec and the generated XBT together. The spec uses reference IDs and the generator writes `(ref << 8) | 1`. Keep existing quest, task and reward IDs stable because saved progress uses them. Chapter IDs follow display order. If you delete data from the spec, also remove its generated file.

Decursio Stages item restriction locks were removed (empty `config/decursio_stages/restrictions`). Milestone quests 5, 10 and 19 still grant stage command rewards as guidance only; JEI and pickup/use are not gated. Quest and chapter visibility is `NORMAL` so the book shows the unlocked frontier instead of painting the whole tree gray (`ALWAYS`). Settings must write `editmode` (all lowercase): BetterQuesting lowercases property IDs, so `editMode` never loads, edit mode stays on, and every quest stays LOCKED/gray.

In Forge, BetterQuesting 4.0.71 draws book text from its own Java SansSerif atlas. The client config trims the book margins, and the onboarding quests use bold step headings and short paragraphs. Minecraft's Unicode font setting and the pack's texture resources do not select the book font.

BetterQuesting 4.0.71 and Standard Expansion 4.0.36 provide no direct JEI or NEI lookup for quest stacks. Search the item name in the pack's JEI inventory overlay and hover the result. The pack uses **R** for recipes, **U** for uses and **Ctrl+O** to toggle the overlay.
