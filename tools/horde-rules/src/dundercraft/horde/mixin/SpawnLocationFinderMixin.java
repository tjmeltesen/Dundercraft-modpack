package dundercraft.horde.mixin;

import dundercraft.horde.HordeRules;

import java.util.Objects;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.Level;
import net.minecraft.world.phys.AABB;
import net.petemc.undeadnights.util.RandomExtention;
import net.petemc.undeadnights.util.SpawnLocationFinder;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.Redirect;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

@Mixin(value = SpawnLocationFinder.class, remap = false)
abstract class SpawnLocationFinderMixin {
    @Shadow
    private static boolean isAABBFreeForSpawn(Level level, AABB box) {
        throw new AssertionError();
    }

    @Shadow
    private static boolean isValidSpawnPos(Level level, BlockPos pos, float mobWidth, float mobHeight, boolean allowWater) {
        throw new AssertionError();
    }

    @Inject(method = "checkSpawnLocation", at = @At("RETURN"), cancellable = true)
    private static void requireSafeSurfaceSpawn(ServerLevel level, double x, double y, double z, CallbackInfoReturnable<Boolean> result) {
        if (result.getReturnValue()
                && !HordeRules.isSafeHordeSpawnArea(level, BlockPos.m_274561_(x, y + 1.0, z), HordeRules.ANCHOR_LIGHT_RADIUS)) {
            result.setReturnValue(false);
        }
    }

    @Redirect(method = "findBestCaveY", at = @At(value = "INVOKE",
        target = "Lnet/petemc/undeadnights/util/SpawnLocationFinder;isAABBFreeForSpawn(Lnet/minecraft/world/level/Level;Lnet/minecraft/world/phys/AABB;)Z"))
    private static boolean requireSafeCaveSpawn(Level level, AABB box) {
        if (!isAABBFreeForSpawn(level, box)) {
            return false;
        }
        BlockPos candidate = BlockPos.m_274561_(
            (box.f_82288_ + box.f_82291_) * 0.5, box.f_82289_, (box.f_82290_ + box.f_82293_) * 0.5);
        return HordeRules.isSafeHordeSpawnArea(level, candidate, HordeRules.ANCHOR_LIGHT_RADIUS);
    }

    @Inject(method = "findNearbySurfaceSpawnPosition", at = @At("RETURN"), cancellable = true)
    private static void clampSurfaceScatter(ServerLevel level, BlockPos pos, RandomExtention randomSource, boolean playerInCave, CallbackInfoReturnable<BlockPos> result) {
        BlockPos scattered = result.getReturnValue();
        if (scattered != null && !Objects.equals(scattered, pos)
                && !HordeRules.isSafeHordeSpawnArea(level, scattered, HordeRules.SCATTER_LIGHT_RADIUS)) {
            result.setReturnValue(pos);
        }
    }

    @Redirect(method = "findSpawnablePosition", at = @At(value = "INVOKE",
        target = "Lnet/petemc/undeadnights/util/SpawnLocationFinder;isValidSpawnPos(Lnet/minecraft/world/level/Level;Lnet/minecraft/core/BlockPos;FFZ)Z"))
    private static boolean requireSafeCaveScatter(Level level, BlockPos pos, float mobWidth, float mobHeight, boolean allowWater) {
        return isValidSpawnPos(level, pos, mobWidth, mobHeight, allowWater)
            && HordeRules.isSafeHordeSpawnArea(level, pos, HordeRules.SCATTER_LIGHT_RADIUS);
    }
}
