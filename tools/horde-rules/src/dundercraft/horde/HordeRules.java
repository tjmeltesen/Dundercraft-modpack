package dundercraft.horde;

import dev.ftb.mods.ftbchunks.api.FTBChunksAPI;
import dev.ftb.mods.ftblibrary.math.ChunkDimPos;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Registry;
import net.minecraft.core.SectionPos;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.tags.StructureTags;
import net.minecraft.tags.TagKey;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.item.PrimedTnt;
import net.minecraft.world.entity.npc.Villager;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.GameRules;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.DoorBlock;
import net.minecraft.world.level.block.FenceGateBlock;
import net.minecraft.world.level.block.TntBlock;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.chunk.ChunkAccess;
import net.minecraft.world.level.chunk.ChunkStatus;
import net.minecraft.world.level.chunk.LevelChunkSection;
import net.minecraft.world.level.levelgen.structure.Structure;
import net.minecraft.world.level.levelgen.structure.StructureStart;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;
import net.minecraftforge.event.entity.EntityJoinLevelEvent;
import net.minecraftforge.event.entity.EntityMobGriefingEvent;
import net.minecraftforge.event.level.ExplosionEvent;
import net.minecraftforge.eventbus.api.Event;
import net.minecraftforge.eventbus.api.EventPriority;
import net.minecraftforge.eventbus.api.SubscribeEvent;
import net.minecraftforge.fml.common.Mod;
import net.petemc.undeadnights.UndeadNights;
import net.petemc.undeadnights.entity.DemolitionZombieEntity;

@Mod(HordeRules.ID)
@Mod.EventBusSubscriber(modid = HordeRules.ID)
public final class HordeRules {
    public static final String ID = "dundercraft_horde_rules";
    private static final String DEMOLITION_CHARGE = "DundercraftDemolitionCharge";
    private static final TagKey<Block> WEAK_BARRIERS = blockTag("horde_weak_barriers");
    private static final TagKey<Block> BREACHABLE = blockTag("horde_breachable");
    private static final TagKey<Block> PROTECTED = blockTag("horde_protected");
    private static final double BREACH_RADIUS_SQUARED = 1.75 * 1.75;
    private static final int MAX_BREACH_BLOCKS = 6;
    public static final int ANCHOR_LIGHT_RADIUS = 20;
    public static final int SCATTER_LIGHT_RADIUS = 16;
    private static final int LIGHT_Y_DOWN = 8;
    private static final int LIGHT_Y_UP = 12;
    private static final int MIN_ARTIFICIAL_LIGHT = 8;
    private static final double LIGHT_PAIR_MAX_DIST_SQ = 20.0 * 20.0;
    private static final double VILLAGER_GUARD_RADIUS = 24.0;

    private static TagKey<Block> blockTag(String name) {
        return TagKey.m_203882_(Registries.f_256747_, ResourceLocation.parse("dundercraft:" + name));
    }

    public static boolean isHordeMob(Entity entity) {
        return entity != null && !entity.m_9236_().m_5776_() && UndeadNights.serverState != null
            && UndeadNights.serverState.spawnedHordeMobs.contains(entity.m_20148_());
    }

    @SubscribeEvent(priority = EventPriority.LOWEST)
    public static void protectFromAlternateGoals(EntityMobGriefingEvent event) {
        if (isHordeMob(event.getEntity())) {
            event.setResult(Event.Result.DENY);
        }
    }

    public static boolean isSafeHordeSpawnArea(Level level, BlockPos pos, int lightRadius) {
        if (level.m_5776_() || pos == null) {
            return true;
        }
        if (level instanceof ServerLevel serverLevel && isInVillage(serverLevel, pos)) {
            return false;
        }
        return !hasClusteredLightSources(level, pos, lightRadius);
    }

    private static boolean isInVillage(ServerLevel level, BlockPos pos) {
        if (level.m_6522_(SectionPos.m_123171_(pos.m_123341_()), SectionPos.m_123171_(pos.m_123343_()), ChunkStatus.f_62326_, false) != null) {
            Registry<Structure> structures = level.m_215010_().m_220521_().m_175515_(Registries.f_256944_);
            for (StructureStart start : level.m_215010_().m_220477_(new ChunkPos(pos),
                    structure -> structures.m_203300_(structures.m_7447_(structure))
                        .map(holder -> holder.m_203656_(StructureTags.f_215889_))
                        .orElse(false))) {
                if (start.m_73601_().m_71051_(pos)) {
                    return true;
                }
            }
        }
        return !level.m_45976_(Villager.class, new AABB(pos).m_82400_(VILLAGER_GUARD_RADIUS)).isEmpty();
    }

    private static boolean isArtificialLightState(BlockState state) {
        // Require non-fluid blocks >= 8 light so natural lava pools and dim glow lichen do not block spawns.
        return state.m_60791_() >= MIN_ARTIFICIAL_LIGHT && state.m_60819_().m_76178_();
    }

    private static boolean hasClusteredLightSources(Level level, BlockPos center, int radius) {
        int minX = center.m_123341_() - radius;
        int maxX = center.m_123341_() + radius;
        int minZ = center.m_123343_() - radius;
        int maxZ = center.m_123343_() + radius;
        int minY = Math.max(level.m_141937_(), center.m_123342_() - LIGHT_Y_DOWN);
        int maxY = Math.min(level.m_151558_() - 1, center.m_123342_() + LIGHT_Y_UP);
        int radiusSq = radius * radius;
        List<BlockPos> lights = new ArrayList<>();

        int minChunkX = SectionPos.m_123171_(minX);
        int maxChunkX = SectionPos.m_123171_(maxX);
        int minChunkZ = SectionPos.m_123171_(minZ);
        int maxChunkZ = SectionPos.m_123171_(maxZ);
        int minSectionY = SectionPos.m_123171_(minY);
        int maxSectionY = SectionPos.m_123171_(maxY);

        for (int cx = minChunkX; cx <= maxChunkX; cx++) {
            for (int cz = minChunkZ; cz <= maxChunkZ; cz++) {
                ChunkAccess chunk = level.m_6522_(cx, cz, ChunkStatus.f_62326_, false);
                if (chunk == null) {
                    continue;
                }
                int baseX = cx << 4;
                int baseZ = cz << 4;
                int lxStart = Math.max(0, minX - baseX);
                int lxEnd = Math.min(15, maxX - baseX);
                int lzStart = Math.max(0, minZ - baseZ);
                int lzEnd = Math.min(15, maxZ - baseZ);

                for (int sy = minSectionY; sy <= maxSectionY; sy++) {
                    int sectionIdx = level.m_151566_(sy);
                    if (sectionIdx < 0 || sectionIdx >= level.m_151559_()) {
                        continue;
                    }
                    LevelChunkSection section = chunk.m_183278_(sectionIdx);
                    if (section == null || section.m_188008_() || !section.m_63002_(HordeRules::isArtificialLightState)) {
                        continue;
                    }
                    int baseY = sy << 4;
                    int lyStart = Math.max(0, minY - baseY);
                    int lyEnd = Math.min(15, maxY - baseY);

                    for (int ly = lyStart; ly <= lyEnd; ly++) {
                        for (int lz = lzStart; lz <= lzEnd; lz++) {
                            int dz = (baseZ + lz) - center.m_123343_();
                            for (int lx = lxStart; lx <= lxEnd; lx++) {
                                int dx = (baseX + lx) - center.m_123341_();
                                if (dx * dx + dz * dz > radiusSq) {
                                    continue;
                                }
                                if (!isArtificialLightState(section.m_62982_(lx, ly, lz))) {
                                    continue;
                                }
                                BlockPos found = new BlockPos(baseX + lx, baseY + ly, baseZ + lz);
                                for (BlockPos prev : lights) {
                                    if ((found.m_123341_() != prev.m_123341_() || found.m_123343_() != prev.m_123343_())
                                            && found.m_123331_(prev) <= LIGHT_PAIR_MAX_DIST_SQ) {
                                        return true;
                                    }
                                }
                                lights.add(found);
                            }
                        }
                    }
                }
            }
        }
        return false;
    }

    public static boolean canBreakBarrier(Entity mob, Level level, BlockPos pos) {
        if (!isHordeMob(mob) || pos == null) {
            return false;
        }
        BlockState state = level.m_8055_(pos);
        if (state.m_60734_() instanceof DoorBlock && state.m_61143_(DoorBlock.f_52727_)
            || state.m_60734_() instanceof FenceGateBlock && state.m_61143_(FenceGateBlock.f_53341_)) {
            return false;
        }
        return canDamageTerrain(level, pos, WEAK_BARRIERS);
    }

    private static boolean isProtected(Level level, BlockPos pos) {
        BlockState state = level.m_8055_(pos);
        return state.m_155947_() || level.m_7702_(pos) != null || state.m_204336_(PROTECTED)
            || state.m_60734_() instanceof TntBlock;
    }

    private static boolean canDamageTerrain(Level level, BlockPos pos, TagKey<Block> allowlist) {
        if (!level.m_46469_().m_46207_(GameRules.f_46132_) || !level.m_6857_().m_61937_(pos)
            || !level.m_8055_(pos).m_204336_(allowlist) || isProtected(level, pos)) {
            return false;
        }
        var claims = FTBChunksAPI.api();
        if (!claims.isManagerLoaded() || claims.getManager().getChunk(new ChunkDimPos(level, pos)) != null) {
            return false;
        }
        // Protect blocks directly supporting a protected block above (e.g., iron door, bed, chest).
        return !isProtected(level, pos.m_7494_());
    }

    @SubscribeEvent
    public static void rememberChargeSource(EntityJoinLevelEvent event) {
        if (!event.getLevel().m_5776_() && event.getEntity() instanceof PrimedTnt tnt
            && tnt.m_19749_() instanceof DemolitionZombieEntity owner) {
            // Vanilla TNT's owner is lost when a chunk unloads.
            tnt.getPersistentData().m_128379_(DEMOLITION_CHARGE, isHordeMob(owner));
        }
    }

    @SubscribeEvent(priority = EventPriority.LOWEST)
    public static void limitBreach(ExplosionEvent.Detonate event) {
        if (!(event.getExplosion().getExploder() instanceof PrimedTnt tnt)
            || !tnt.getPersistentData().m_128441_(DEMOLITION_CHARGE)) {
            return;
        }
        List<BlockPos> blocks = event.getAffectedBlocks();
        if (!tnt.getPersistentData().m_128471_(DEMOLITION_CHARGE)) {
            blocks.clear();
            return;
        }
        Level level = event.getLevel();
        Vec3 center = event.getExplosion().getPosition();
        Comparator<BlockPos> distance = Comparator.comparingDouble(pos -> Vec3.m_82512_(pos).m_82557_(center));
        List<BlockPos> breach = blocks.stream()
            .filter(pos -> Vec3.m_82512_(pos).m_82557_(center) <= BREACH_RADIUS_SQUARED)
            .filter(pos -> canDamageTerrain(level, pos, BREACHABLE))
            .sorted(distance.thenComparingLong(BlockPos::m_121878_))
            .limit(MAX_BREACH_BLOCKS)
            .toList();
        blocks.retainAll(breach);
    }
}
