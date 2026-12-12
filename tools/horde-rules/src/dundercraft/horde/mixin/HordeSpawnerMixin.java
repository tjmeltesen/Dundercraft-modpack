package dundercraft.horde.mixin;

import java.util.function.Predicate;
import net.minecraft.server.level.ServerPlayer;
import net.petemc.undeadnights.world.spawner.HordeSpawner;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.ModifyArg;
import org.spongepowered.asm.mixin.injection.Slice;

@Mixin(value = HordeSpawner.class, remap = false)
abstract class HordeSpawnerMixin {
    @ModifyArg(method = "tick",
        slice = @Slice(from = @At(value = "INVOKE",
            target = "Lnet/petemc/undeadnights/config/difficulty/DifficultySettingsHordeNights;getNumberOfPlayersToGetHordePerHordeEvent()Ljava/lang/Integer;")),
        at = @At(value = "INVOKE",
            target = "Lnet/minecraft/server/level/ServerLevel;m_8795_(Ljava/util/function/Predicate;)Ljava/util/List;",
            ordinal = 0))
    private Predicate<ServerPlayer> eligibleTargets(Predicate<ServerPlayer> original) {
        return original.and(player -> !player.m_5833_() && !player.m_7500_());
    }
}
