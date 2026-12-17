package dundercraft.horde.mixin;

import dundercraft.horde.TroopRules;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.UUID;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.petemc.undeadnights.UndeadNights;
import net.petemc.undeadnights.config.difficulty.DifficultySettingsHordes;
import net.petemc.undeadnights.util.RandomExtention;
import net.petemc.undeadnights.util.SpawnProcess;
import net.petemc.undeadnights.util.StateSaverAndLoader;
import net.petemc.undeadnights.world.spawner.HordeSpawner;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.Redirect;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

@Mixin(value = SpawnProcess.class, remap = false)
abstract class SpawnProcessMixin {
    @Unique
    private static final ThreadLocal<Set<UUID>> DUNDERCRAFT$BEFORE_SPAWN = new ThreadLocal<>();

    @Redirect(method = "spawnHordeImplementation", at = @At(value = "INVOKE",
        target = "Lnet/petemc/undeadnights/util/StateSaverAndLoader;isSpawnBossHorde()Z"))
    private static boolean bypassBossOverrideDuringRaidTest(StateSaverAndLoader state) {
        return TroopRules.getForcedHordeId() == null && state.isSpawnBossHorde();
    }

    @Redirect(method = "spawnHordeImplementation", at = @At(value = "INVOKE",
        target = "Lnet/petemc/undeadnights/config/difficulty/DifficultySettingsHordes;getListOfPossibleHordes()Ljava/util/List;"))
    private static List<Integer> bypassRotationDuringRaidTest(DifficultySettingsHordes settings) {
        return TroopRules.getForcedHordeId() != null
            ? Collections.emptyList()
            : settings.getListOfPossibleHordes();
    }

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
