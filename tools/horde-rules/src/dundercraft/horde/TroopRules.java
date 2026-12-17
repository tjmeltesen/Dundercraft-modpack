package dundercraft.horde;

import com.mojang.brigadier.builder.LiteralArgumentBuilder;
import com.mojang.brigadier.context.CommandContext;
import com.mojang.brigadier.exceptions.CommandSyntaxException;
import com.tacz.guns.api.TimelessAPI;
import com.tacz.guns.api.entity.IGunOperator;
import com.tacz.guns.api.event.common.EntityHurtByGunEvent;
import com.tacz.guns.api.item.IGun;
import com.tacz.guns.api.item.builder.AmmoItemBuilder;
import com.tacz.guns.api.item.builder.GunItemBuilder;
import com.tacz.guns.api.item.gun.FireMode;
import com.tacz.guns.entity.EntityKineticBullet;
import com.tacz.guns.resource.index.CommonGunIndex;
import java.util.Collection;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import net.minecraft.ChatFormatting;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.Commands;
import net.minecraft.commands.arguments.EntityArgument;
import net.minecraft.network.chat.Component;
import net.minecraft.network.chat.MutableComponent;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.sounds.SoundEvent;
import net.minecraft.sounds.SoundSource;
import net.minecraft.tags.DamageTypeTags;
import net.minecraft.util.RandomSource;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.item.ItemStack;
import net.minecraftforge.common.capabilities.ForgeCapabilities;
import net.minecraftforge.event.RegisterCommandsEvent;
import net.minecraftforge.event.entity.EntityJoinLevelEvent;
import net.minecraftforge.event.entity.living.LivingHurtEvent;
import net.minecraftforge.eventbus.api.EventPriority;
import net.minecraftforge.eventbus.api.SubscribeEvent;
import net.minecraftforge.fml.common.Mod;
import net.minecraftforge.items.IItemHandlerModifiable;
import net.minecraftforge.registries.ForgeRegistries;
import net.nekoyuni.SimpleEnemyMod.entity.unit.AbstractUnit;
import net.nekoyuni.SimpleEnemyMod.entity.unit.PmcUnitEntity;
import net.nekoyuni.SimpleEnemyMod.entity.unit.RUunitEntity;
import net.nekoyuni.SimpleEnemyMod.entity.unit.USunitEntity;
import net.petemc.undeadnights.UndeadNights;
import net.petemc.undeadnights.config.HordeConfig;
import net.petemc.undeadnights.config.MainConfig;
import net.petemc.undeadnights.config.difficulty.DifficultyLevel;
import net.petemc.undeadnights.util.RandomExtention;
import net.petemc.undeadnights.util.SpawnProcess;
import net.petemc.undeadnights.world.spawner.HordeSpawner;

/**
 * Day-gated weapon tiers, day+tier-scaled combat strength, and server-wide
 * troop raid alerts across all Simple Enemy Mod soldier unit types (PMC, RU, US).
 */
@Mod.EventBusSubscriber(modid = HordeRules.ID)
public final class TroopRules {
    private static final String LOADOUT_APPLIED_TAG = "DundercraftLoadoutApplied";
    private static final String WEAPON_TIER_TAG = "DundercraftWeaponTier";
    private static final long TICKS_PER_DAY = 24000L;
    private static final long TIER_2_DAY = 6L;
    private static final long TIER_3_DAY = 12L;
    private static final long TIER_4_DAY = 24L;
    private static final float DAMAGE_SCALE_MIN = 0.40f;
    private static final float DAMAGE_SCALE_SPAN = 0.35f;
    private static final float DAMAGE_RAMP_DAYS = 30.0f;
    private static final long RAID_ALERT_COOLDOWN_TICKS = 100L;
    private static final ResourceLocation RAID_HORN_ID = ResourceLocation.parse("minecraft:event.raid.horn");

    private static long lastRuAlertTick = -RAID_ALERT_COOLDOWN_TICKS;
    private static long lastUsAlertTick = -RAID_ALERT_COOLDOWN_TICKS;
    private static final ThreadLocal<Integer> FORCED_HORDE_ID = new ThreadLocal<>();

    private record GunSpec(ResourceLocation gunId, int ammoCount, FireMode fireMode) {
        private static GunSpec of(String id, int ammo, FireMode mode) {
            return new GunSpec(ResourceLocation.parse(id), ammo, mode);
        }
    }

    private static final List<GunSpec> RU_TIER_1 = List.of(
        GunSpec.of("tacz:glock_17", 17, FireMode.SEMI),
        GunSpec.of("tacz:taurus943", 8, FireMode.SEMI)
    );
    private static final List<GunSpec> RU_TIER_2 = List.of(
        GunSpec.of("tacz:uzi", 20, FireMode.AUTO),
        GunSpec.of("tacz:hk_mp5a5", 30, FireMode.SEMI),
        GunSpec.of("tacz:taurus943", 8, FireMode.SEMI)
    );
    private static final List<GunSpec> RU_TIER_3 = List.of(
        GunSpec.of("tacz:ak74m", 30, FireMode.SEMI),
        GunSpec.of("tacz:type_81", 30, FireMode.SEMI),
        GunSpec.of("tacz:ak47", 30, FireMode.SEMI)
    );
    private static final List<GunSpec> RU_TIER_4 = List.of(
        GunSpec.of("tacz:ak47", 30, FireMode.AUTO),
        GunSpec.of("tacz:rpk", 40, FireMode.AUTO),
        GunSpec.of("tacz:pkm", 75, FireMode.AUTO),
        GunSpec.of("tacz:svd", 10, FireMode.SEMI)
    );

    private static final List<GunSpec> US_TIER_1 = List.of(
        GunSpec.of("tacz:m9a4", 17, FireMode.SEMI),
        GunSpec.of("tacz:glock_17", 17, FireMode.SEMI)
    );
    private static final List<GunSpec> US_TIER_2 = List.of(
        GunSpec.of("tacz:hk_mp5a5", 30, FireMode.SEMI),
        GunSpec.of("tacz:hk_mp7a1", 20, FireMode.AUTO),
        GunSpec.of("tacz:ump45", 25, FireMode.AUTO)
    );
    private static final List<GunSpec> US_TIER_3 = List.of(
        GunSpec.of("tacz:m16a4", 30, FireMode.SEMI),
        GunSpec.of("tacz:m4a1", 30, FireMode.SEMI),
        GunSpec.of("tacz:scar_l", 30, FireMode.SEMI)
    );
    private static final List<GunSpec> US_TIER_4 = List.of(
        GunSpec.of("tacz:m4a1", 30, FireMode.AUTO),
        GunSpec.of("tacz:m249", 75, FireMode.AUTO),
        GunSpec.of("tacz:scar_h", 20, FireMode.SEMI),
        GunSpec.of("tacz:mk14", 10, FireMode.SEMI)
    );

    private static final List<GunSpec> PMC_TIER_1 = List.of(
        GunSpec.of("tacz:glock_17", 17, FireMode.SEMI),
        GunSpec.of("tacz:m1911", 7, FireMode.SEMI)
    );
    private static final List<GunSpec> PMC_TIER_2 = List.of(
        GunSpec.of("tacz:hk_mp5a5", 30, FireMode.SEMI),
        GunSpec.of("tacz:ump45", 25, FireMode.AUTO),
        GunSpec.of("tacz:p320", 12, FireMode.SEMI)
    );
    private static final List<GunSpec> PMC_TIER_3 = List.of(
        GunSpec.of("tacz:ak12", 30, FireMode.SEMI),
        GunSpec.of("tacz:mk18", 30, FireMode.SEMI),
        GunSpec.of("tacz:type_81", 30, FireMode.SEMI)
    );
    private static final List<GunSpec> PMC_TIER_4 = List.of(
        GunSpec.of("tacz:rpk", 40, FireMode.AUTO),
        GunSpec.of("tacz:scar_h", 20, FireMode.SEMI),
        GunSpec.of("tacz:fn_evolys", 75, FireMode.AUTO),
        GunSpec.of("tacz:ak12", 30, FireMode.AUTO)
    );

    private static final Map<String, Integer> GUN_TIER_OVERRIDES = Map.ofEntries(
        Map.entry("tacz:glock_17", 1),
        Map.entry("tacz:taurus943", 1),
        Map.entry("tacz:m9a4", 1),
        Map.entry("tacz:m1911", 1),
        Map.entry("tacz:p320", 2),
        Map.entry("tacz:uzi", 2),
        Map.entry("tacz:hk_mp5a5", 2),
        Map.entry("tacz:hk_mp7a1", 2),
        Map.entry("tacz:ump45", 2),
        Map.entry("tacz:ak74m", 3),
        Map.entry("tacz:type_81", 3),
        Map.entry("tacz:ak47", 3),
        Map.entry("tacz:m16a4", 3),
        Map.entry("tacz:m4a1", 3),
        Map.entry("tacz:scar_l", 3),
        Map.entry("tacz:ak12", 3),
        Map.entry("tacz:mk18", 3),
        Map.entry("tacz:rpk", 4),
        Map.entry("tacz:pkm", 4),
        Map.entry("tacz:svd", 4),
        Map.entry("tacz:m249", 4),
        Map.entry("tacz:scar_h", 4),
        Map.entry("tacz:mk14", 4),
        Map.entry("tacz:fn_evolys", 4)
    );

    private static final List<String> RU_ALERTS = List.of(
        "[RADIO INTERCEPT] Static breaks on the shortwave — a Russian recon squad (%d troops) has locked onto %s's position!",
        "[HIGH ALERT] Armored transport tracks rumble in the dark — a Russian assault company (%d troops) is storming %s's sector!",
        "[RED ALERT] Artillery whistles overhead! A full Russian mechanized army (%d troops) has launched an all-out siege on %s!"
    );

    private static final List<String> US_ALERTS = List.of(
        "[TACTICAL COMMS] Spotter flares light the horizon — a US forward fireteam (%d troops) is closing in on %s!",
        "[HIGH ALERT] Encrypted channels crackle with orders — a US tactical strike platoon (%d troops) is moving to overrun %s!",
        "[RED ALERT] Chopper rotors shake the skyline! A massive US expeditionary army (%d troops) is marching to crush %s!"
    );

    private TroopRules() {
    }

    public static long getElapsedDays(MinecraftServer server) {
        ServerLevel overworld = server != null ? server.m_129783_() : null;
        return overworld == null ? 0L : Math.max(0L, overworld.m_46468_() / TICKS_PER_DAY);
    }

    public static int getTierForDay(long elapsedDays) {
        if (elapsedDays >= TIER_4_DAY) {
            return 4;
        }
        if (elapsedDays >= TIER_3_DAY) {
            return 3;
        }
        if (elapsedDays >= TIER_2_DAY) {
            return 2;
        }
        return 1;
    }

    @SubscribeEvent(priority = EventPriority.LOW)
    public static void applyDayGatedLoadout(EntityJoinLevelEvent event) {
        if (event.getLevel().m_5776_() || !(event.getEntity() instanceof AbstractUnit unit)) {
            return;
        }
        var data = unit.getPersistentData();
        if (data.m_128471_(LOADOUT_APPLIED_TAG)) {
            return;
        }
        long elapsedDays = getElapsedDays(unit.m_20194_());
        int tier = getTierForDay(elapsedDays);
        List<GunSpec> pool = selectPool(unit, tier);
        RandomSource random = unit.m_217043_();
        GunSpec spec = pool.get(random.m_188503_(pool.size()));
        ItemStack gun = GunItemBuilder.create()
            .setId(spec.gunId())
            .setAmmoCount(spec.ammoCount())
            .setFireMode(spec.fireMode())
            .setCount(1)
            .build();
        if (IGun.getIGunOrNull(gun) == null) {
            return;
        }
        equipGunStack(unit, gun, spec);
        data.m_128379_(LOADOUT_APPLIED_TAG, true);
        data.m_128405_(WEAPON_TIER_TAG, tier);
    }

    private static List<GunSpec> selectPool(AbstractUnit unit, int tier) {
        if (unit instanceof RUunitEntity) {
            return switch (tier) {
                case 1 -> RU_TIER_1;
                case 2 -> RU_TIER_2;
                case 3 -> RU_TIER_3;
                default -> RU_TIER_4;
            };
        }
        if (unit instanceof USunitEntity) {
            return switch (tier) {
                case 1 -> US_TIER_1;
                case 2 -> US_TIER_2;
                case 3 -> US_TIER_3;
                default -> US_TIER_4;
            };
        }
        return switch (tier) {
            case 1 -> PMC_TIER_1;
            case 2 -> PMC_TIER_2;
            case 3 -> PMC_TIER_3;
            default -> PMC_TIER_4;
        };
    }

    private static void equipGunStack(AbstractUnit unit, ItemStack gun, GunSpec spec) {
        IGun igun = IGun.getIGunOrNull(gun);
        if (igun != null) {
            igun.setMaxDummyAmmoAmount(gun, Integer.MAX_VALUE);
            igun.setDummyAmmoAmount(gun, 9999);
        }
        if (unit instanceof PmcUnitEntity) {
            unit.getCapability(ForgeCapabilities.ITEM_HANDLER).ifPresent(handler -> {
                if (handler instanceof IItemHandlerModifiable modifiable) {
                    modifiable.setStackInSlot(0, gun.m_41777_());
                    ResourceLocation ammoId = TimelessAPI.getCommonGunIndex(spec.gunId())
                        .map(idx -> idx.getGunData().getAmmoId())
                        .orElse(null);
                    if (ammoId != null && modifiable.getSlots() > 1) {
                        ItemStack ammo = AmmoItemBuilder.create()
                            .setId(ammoId)
                            .setCount(spec.ammoCount() * 6)
                            .build();
                        modifiable.setStackInSlot(1, ammo);
                    }
                }
            });
        }
        unit.m_21008_(InteractionHand.MAIN_HAND, gun);
        IGunOperator.fromLivingEntity(unit).initialData();
    }

    @SubscribeEvent(priority = EventPriority.LOW)
    public static void scaleTroopGunDamage(EntityHurtByGunEvent.Pre event) {
        if (!(event.getAttacker() instanceof AbstractUnit unit) || unit.m_9236_().m_5776_()) {
            return;
        }
        float scale = computeDamageScale(unit, event.getGunId());
        event.setBaseAmount(event.getBaseAmount() * scale);
    }

    @SubscribeEvent(priority = EventPriority.LOW)
    public static void scaleTroopSecondaryDamage(LivingHurtEvent event) {
        if (event.getEntity().m_9236_().m_5776_()) {
            return;
        }
        var source = event.getSource();
        if (!(source.m_7639_() instanceof AbstractUnit unit)) {
            return;
        }
        // Direct kinetic bullet hits are scaled in EntityHurtByGunEvent.Pre; scale explosive ammo and melee here.
        if (source.m_7640_() instanceof EntityKineticBullet) {
            if (source.m_269533_(DamageTypeTags.f_268415_)) {
                event.setAmount(event.getAmount() * computeDamageScale(unit, null));
            }
            return;
        }
        event.setAmount(event.getAmount() * computeDamageScale(unit, null));
    }

    private static float computeDamageScale(AbstractUnit unit, ResourceLocation gunId) {
        long elapsedDays = getElapsedDays(unit.m_20194_());
        float progress = Math.min(1.0f, Math.max(0.0f, elapsedDays / DAMAGE_RAMP_DAYS));
        float dayFactor = DAMAGE_SCALE_MIN + DAMAGE_SCALE_SPAN * progress;
        int tier = resolveWeaponTier(unit, gunId);
        float tierFactor = switch (tier) {
            case 1 -> 0.90f;
            case 2 -> 0.85f;
            case 3 -> 0.78f;
            default -> 0.70f;
        };
        return dayFactor * tierFactor;
    }

    private static int resolveWeaponTier(AbstractUnit unit, ResourceLocation gunId) {
        ResourceLocation id = gunId;
        if (id == null) {
            ItemStack held = unit.m_21205_();
            IGun igun = IGun.getIGunOrNull(held);
            if (igun != null) {
                id = igun.getGunId(held);
            }
        }
        if (id != null) {
            Integer override = GUN_TIER_OVERRIDES.get(id.toString());
            if (override != null) {
                return override;
            }
            String type = TimelessAPI.getCommonGunIndex(id).map(CommonGunIndex::getType).orElse(null);
            if (type != null) {
                return switch (type) {
                    case "pistol" -> 1;
                    case "smg", "shotgun" -> 2;
                    case "rifle" -> 3;
                    default -> 4;
                };
            }
        }
        int saved = unit.getPersistentData().m_128451_(WEAPON_TIER_TAG);
        return saved >= 1 && saved <= 4 ? saved : 1;
    }

    public static void onHordeSpawned(ServerLevel level, ServerPlayer target, Set<UUID> beforeIds) {
        if (level == null || level.m_5776_() || UndeadNights.serverState == null) {
            return;
        }
        int ruCount = 0;
        int usCount = 0;
        for (UUID id : UndeadNights.serverState.spawnedHordeMobs) {
            if (beforeIds.contains(id)) {
                continue;
            }
            Entity entity = level.m_8791_(id);
            if (entity instanceof RUunitEntity) {
                ruCount++;
            } else if (entity instanceof USunitEntity) {
                usCount++;
            }
        }
        int totalTroops = ruCount + usCount;
        if (totalTroops == 0) {
            return;
        }
        boolean isRu = ruCount >= usCount;
        long now = level.m_46467_();
        if (isRu) {
            if (now - lastRuAlertTick < RAID_ALERT_COOLDOWN_TICKS) {
                return;
            }
            lastRuAlertTick = now;
        } else {
            if (now - lastUsAlertTick < RAID_ALERT_COOLDOWN_TICKS) {
                return;
            }
            lastUsAlertTick = now;
        }

        int levelIdx = resolveDifficultyTier();
        String template = (isRu ? RU_ALERTS : US_ALERTS).get(levelIdx);
        String targetName = target != null ? target.m_7755_().getString() : "the settlement";
        MutableComponent message = Component.m_237113_(String.format(template, totalTroops, targetName))
            .m_130940_(levelIdx >= 2 ? ChatFormatting.RED : ChatFormatting.GOLD);
        MinecraftServer server = level.m_7654_();
        server.m_6846_().m_240416_(message, false);

        SoundEvent horn = ForgeRegistries.SOUND_EVENTS.getValue(RAID_HORN_ID);
        if (horn != null) {
            for (ServerPlayer player : server.m_6846_().m_11314_()) {
                player.m_6330_(horn, SoundSource.HOSTILE, 0.7f, 1.0f);
            }
        }
    }

    @SubscribeEvent
    public static void registerCommands(RegisterCommandsEvent event) {
        LiteralArgumentBuilder<CommandSourceStack> summonRaid = Commands.m_82127_("summon_raid")
            .requires(source -> source.m_6761_(2))
            .executes(ctx -> summonRaid(ctx, true, null));

        for (String faction : List.of("ru", "us")) {
            boolean isRu = "ru".equals(faction);
            summonRaid.then(Commands.m_82127_(faction)
                .executes(ctx -> summonRaid(ctx, isRu, null))
                .then(Commands.m_82129_("targets", EntityArgument.m_91470_())
                    .executes(ctx -> summonRaid(ctx, isRu, EntityArgument.m_91477_(ctx, "targets")))));
        }

        event.getDispatcher().register(
            Commands.m_82127_("sem")
                .requires(source -> source.m_6761_(2))
                .then(summonRaid));
    }

    private static int summonRaid(
            CommandContext<CommandSourceStack> context,
            boolean isRu,
            Collection<ServerPlayer> explicitTargets) throws CommandSyntaxException {
        CommandSourceStack source = context.getSource();
        if (UndeadNights.serverState == null || UndeadNights.difficultyConfig == null) {
            source.m_81352_(Component.m_237113_("Undead Nights state is not initialized yet."));
            return 0;
        }
        if (HordeConfig.getConfigVariant() != 2) {
            source.m_81352_(Component.m_237113_("Troop raids require Undead Nights horde configVariant 2."));
            return 0;
        }
        int hordeId = (isRu ? 4 : 5) + resolveDifficultyTier() * 2;
        if (hordeId > HordeConfig.getHordes().size()) {
            source.m_81352_(Component.m_237113_("Configured Undead Nights hordes list is missing horde" + hordeId + "."));
            return 0;
        }

        Collection<ServerPlayer> targets;
        if (explicitTargets != null) {
            targets = explicitTargets;
        } else {
            ServerPlayer sender = source.m_230896_();
            if (sender == null) {
                source.m_81352_(Component.m_237113_(
                    "No player target; use /sem summon_raid <ru|us> <targets> or /execute as <player> run sem summon_raid [ru|us]."));
                return 0;
            }
            targets = List.of(sender);
        }

        String hordeName = HordeConfig.getHordes().get(hordeId - 1).hordeName();
        int spawnedRaids = 0;
        for (ServerPlayer target : targets) {
            if (UndeadNights.globalSpawnCounter >= MainConfig.getHordeMobsSpawnCap()) {
                source.m_81352_(Component.m_237113_(String.format(
                    "Horde mob spawn cap reached (%d/%d).",
                    UndeadNights.globalSpawnCounter, MainConfig.getHordeMobsSpawnCap())));
                break;
            }
            HordeSpawner.SpawnHordeResult result = summonHordeForPlayer(target, hordeId);
            if (result == HordeSpawner.SpawnHordeResult.DONE) {
                spawnedRaids++;
                source.m_288197_(() -> Component.m_237113_(String.format(
                    "Summoned %s (horde%d) for %s.",
                    hordeName, hordeId, target.m_7755_().getString())), true);
            } else {
                source.m_81352_(Component.m_237113_(String.format(
                    "Failed to summon %s (horde%d) for %s (no valid spawn location or spawn cap reached).",
                    hordeName, hordeId, target.m_7755_().getString())));
            }
        }
        return spawnedRaids;
    }

    public static Integer getForcedHordeId() {
        return FORCED_HORDE_ID.get();
    }

    private static HordeSpawner.SpawnHordeResult summonHordeForPlayer(ServerPlayer target, int hordeId) {
        int savedHordeId = HordeSpawner.hordeIdFromHordesConfig;
        HordeSpawner.hordeIdFromHordesConfig = hordeId;
        FORCED_HORDE_ID.set(hordeId);
        try {
            return SpawnProcess.synchronousHordeSpawner(target.m_284548_(), target, new RandomExtention());
        } finally {
            FORCED_HORDE_ID.remove();
            HordeSpawner.hordeIdFromHordesConfig = savedHordeId;
        }
    }

    private static int resolveDifficultyTier() {
        if (UndeadNights.difficultyConfig == null) {
            return 0;
        }
        DifficultyLevel current = UndeadNights.difficultyConfig.getCurrentDifficultyLevel();
        List<DifficultyLevel> levels = UndeadNights.difficultyConfig.getDifficultyLevels();
        if (current == null || levels == null || levels.isEmpty()) {
            return 0;
        }
        int idx = levels.indexOf(current);
        if (idx < 0) {
            return 0;
        }
        return Math.min(2, idx);
    }
}
