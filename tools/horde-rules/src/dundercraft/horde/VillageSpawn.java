package dundercraft.horde;

import com.mojang.datafixers.util.Pair;
import java.util.HashSet;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Holder;
import net.minecraft.core.HolderSet;
import net.minecraft.core.Registry;
import net.minecraft.core.registries.Registries;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.nbt.NbtUtils;
import net.minecraft.nbt.Tag;
import net.minecraft.resources.ResourceKey;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.level.GameRules;
import net.minecraft.world.level.block.PointedDripstoneBlock;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.level.levelgen.structure.Structure;
import net.minecraft.world.level.saveddata.SavedData;
import net.minecraftforge.event.entity.player.PlayerEvent;
import net.minecraftforge.event.server.ServerStartedEvent;
import net.minecraftforge.eventbus.api.SubscribeEvent;
import net.minecraftforge.fml.common.Mod;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

/**
 * Relocates fresh-world Overworld spawn into the nearest Lost City village compound
 * ({@code the_lost_city:villages_city}) and places first-time players in its courtyard.
 */
@Mod.EventBusSubscriber(modid = HordeRules.ID)
public final class VillageSpawn {
    private static final Logger LOG = LoggerFactory.getLogger(VillageSpawn.class);
    private static final ResourceLocation VILLAGE_CITY_ID = ResourceLocation.parse("the_lost_city:villages_city");
    private static final String DATA_ID = "dundercraft_village_spawn";
    private static final long FRESH_WORLD_MAX_TICKS = 200L;
    private static final int STRUCTURE_SEARCH_RADIUS = 100;
    private static final int COURTYARD_SEARCH_RADIUS_BLOCKS = 24;
    private static final int COMPOUND_SPAWN_RADIUS = 2;
    private static final double INITIAL_SNAP_DISTANCE_SQ = 16.0 * 16.0;

    private VillageSpawn() {
    }

    @SubscribeEvent
    public static void onServerStarted(ServerStartedEvent event) {
        MinecraftServer server = event.getServer();
        ServerLevel overworld = server.m_129783_();
        if (overworld == null) {
            return;
        }
        SpawnState state = getState(overworld);
        if (state.relocated || overworld.m_46467_() >= FRESH_WORLD_MAX_TICKS) {
            return;
        }
        state.relocated = true;
        Optional<BlockPos> found = locateCompoundSpawn(overworld);
        if (found.isEmpty()) {
            state.m_77762_();
            LOG.warn("No {} found within search radius {}; keeping default spawn.",
                VILLAGE_CITY_ID, STRUCTURE_SEARCH_RADIUS);
            return;
        }
        BlockPos spawnPos = found.get();
        state.spawnPos = spawnPos;
        state.m_77762_();
        overworld.m_8733_(spawnPos, 0.0f);
        overworld.m_46469_().m_46170_(GameRules.f_46147_).m_151489_(COMPOUND_SPAWN_RADIUS, server);
        LOG.info("Set Overworld spawn inside {} at {}, {}, {}",
            VILLAGE_CITY_ID, spawnPos.m_123341_(), spawnPos.m_123342_(), spawnPos.m_123343_());
    }

    @SubscribeEvent
    public static void onPlayerLoggedIn(PlayerEvent.PlayerLoggedInEvent event) {
        if (!(event.getEntity() instanceof ServerPlayer player)) {
            return;
        }
        ServerLevel overworld = player.f_8924_.m_129783_();
        if (overworld == null) {
            return;
        }
        SpawnState state = getState(overworld);
        UUID uuid = player.m_20148_();
        if (state.spawnPos == null || !state.spawnedPlayers.add(uuid)) {
            return;
        }
        state.m_77762_();
        if (player.m_8961_() == null
                && (player.m_284548_() != overworld || player.m_20183_().m_123331_(state.spawnPos) > INITIAL_SNAP_DISTANCE_SQ)) {
            player.m_8999_(overworld,
                state.spawnPos.m_123341_() + 0.5,
                state.spawnPos.m_123342_(),
                state.spawnPos.m_123343_() + 0.5,
                player.m_146908_(),
                player.m_146909_());
        }
    }

    private static SpawnState getState(ServerLevel overworld) {
        return overworld.m_8895_().m_164861_(SpawnState::load, SpawnState::new, DATA_ID);
    }

    private static Optional<BlockPos> locateCompoundSpawn(ServerLevel overworld) {
        Registry<Structure> structures = overworld.m_9598_().m_175515_(Registries.f_256944_);
        ResourceKey<Structure> key = ResourceKey.m_135785_(Registries.f_256944_, VILLAGE_CITY_ID);
        Optional<Holder.Reference<Structure>> holder = structures.m_203636_(key);
        if (holder.isEmpty()) {
            return Optional.empty();
        }
        Pair<BlockPos, Holder<Structure>> match = overworld.m_7726_().m_8481_().m_223037_(
            overworld, HolderSet.m_205809_(holder.get()), overworld.m_220360_(), STRUCTURE_SEARCH_RADIUS, false);
        if (match == null) {
            LOG.warn("Structure search returned null for {}", VILLAGE_CITY_ID);
            return Optional.empty();
        }
        BlockPos origin = match.getFirst();
        Structure structure = holder.get().m_203334_();
        overworld.m_6325_(origin.m_123341_() >> 4, origin.m_123343_() >> 4);
        BlockPos courtyard = findSafeCourtyardPos(overworld, origin, structure);
        if (courtyard != null) {
            return Optional.of(courtyard);
        }
        int y = overworld.m_6924_(Heightmap.Types.MOTION_BLOCKING_NO_LEAVES, origin.m_123341_(), origin.m_123343_());
        LOG.info("Courtyard spiral fallback at {} -> y={}", origin, y);
        return y > overworld.m_141937_() ? Optional.of(new BlockPos(origin.m_123341_(), y, origin.m_123343_())) : Optional.empty();
    }

    private static BlockPos findSafeCourtyardPos(ServerLevel overworld, BlockPos center, Structure structure) {
        int cx = center.m_123341_();
        int cz = center.m_123343_();
        for (int r = 0; r <= COURTYARD_SEARCH_RADIUS_BLOCKS; r++) {
            for (int dx = -r; dx <= r; dx++) {
                for (int dz = -r; dz <= r; dz++) {
                    if (Math.max(Math.abs(dx), Math.abs(dz)) != r) {
                        continue;
                    }
                    int x = cx + dx;
                    int z = cz + dz;
                    overworld.m_6325_(x >> 4, z >> 4);
                    int y = overworld.m_6924_(Heightmap.Types.MOTION_BLOCKING_NO_LEAVES, x, z);
                    if (y <= overworld.m_141937_()) {
                        continue;
                    }
                    BlockPos feet = new BlockPos(x, y, z);
                    if (!overworld.m_215010_().m_220494_(feet, structure).m_73603_()) {
                        continue;
                    }
                    if (isSafeStandingSpot(overworld, feet)) {
                        return feet;
                    }
                }
            }
        }
        return null;
    }

    private static boolean isSafeStandingSpot(ServerLevel level, BlockPos feet) {
        if (!level.m_45527_(feet)) {
            return false;
        }
        BlockState below = level.m_8055_(feet.m_7495_());
        if (!below.m_280555_() || below.m_60734_() instanceof PointedDripstoneBlock) {
            return false;
        }
        BlockState atFeet = level.m_8055_(feet);
        BlockState atHead = level.m_8055_(feet.m_7494_());
        return atFeet.m_60819_().m_76178_() && !atFeet.m_280555_() && !atHead.m_280555_();
    }

    private static final class SpawnState extends SavedData {
        private boolean relocated;
        private BlockPos spawnPos;
        private final Set<UUID> spawnedPlayers = new HashSet<>();

        private static SpawnState load(CompoundTag tag) {
            SpawnState state = new SpawnState();
            state.relocated = tag.m_128471_("relocated");
            if (tag.m_128441_("spawnPos")) {
                state.spawnPos = NbtUtils.m_129239_(tag.m_128469_("spawnPos"));
            }
            ListTag players = tag.m_128437_("players", 11); // NBT TAG_INT_ARRAY
            for (Tag entry : players) {
                state.spawnedPlayers.add(NbtUtils.m_129233_(entry));
            }
            return state;
        }

        @Override
        public CompoundTag m_7176_(CompoundTag tag) {
            tag.m_128379_("relocated", relocated);
            if (spawnPos != null) {
                tag.m_128365_("spawnPos", NbtUtils.m_129224_(spawnPos));
            }
            ListTag players = new ListTag();
            for (UUID uuid : spawnedPlayers) {
                players.add(NbtUtils.m_129226_(uuid));
            }
            tag.m_128365_("players", players);
            return tag;
        }
    }
}
