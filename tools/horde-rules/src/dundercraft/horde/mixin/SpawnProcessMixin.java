package dundercraft.horde.mixin;

import dundercraft.horde.TroopRules;
import java.util.HashSet;
import java.util.Set;
import java.util.UUID;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.petemc.undeadnights.UndeadNights;
import net.petemc.undeadnights.util.RandomExtention;
import net.petemc.undeadnights.util.SpawnProcess;
import net.petemc.undeadnights.world.spawner.HordeSpawner;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

@Mixin(value = SpawnProcess.class, remap = false)
abstract class SpawnProcessMixin {
    @Unique
    private static final ThreadLocal<Set<UUID>> DUNDERCRAFT$BEFORE_SPAWN = new ThreadLocal<>();

    @Inject(method = "spawnHordeImplementation", at = @At("HEAD"))
    private static void snapshotHordeMobs(
            ServerLevel level, ServerPlayer player, RandomExtention random, BlockPos preFoundPos,
            CallbackInfoReturnable<HordeSpawner.SpawnHordeResult> cir) {
        if (UndeadNights.serverState != null) {
            DUNDERCRAFT$BEFORE_SPAWN.set(new HashSet<>(UndeadNights.serverState.spawnedHordeMobs));
        } else {
            DUNDERCRAFT$BEFORE_SPAWN.remove();
        }
    }

    @Inject(method = "spawnHordeImplementation", at = @At("RETURN"))
    private static void announceTroopRaid(
            ServerLevel level, ServerPlayer player, RandomExtention random, BlockPos preFoundPos,
            CallbackInfoReturnable<HordeSpawner.SpawnHordeResult> cir) {
        Set<UUID> before = DUNDERCRAFT$BEFORE_SPAWN.get();
        DUNDERCRAFT$BEFORE_SPAWN.remove();
        if (before != null && cir.getReturnValue() == HordeSpawner.SpawnHordeResult.DONE
                && UndeadNights.serverState != null) {
            TroopRules.onHordeSpawned(level, player, before);
        }
    }
}
