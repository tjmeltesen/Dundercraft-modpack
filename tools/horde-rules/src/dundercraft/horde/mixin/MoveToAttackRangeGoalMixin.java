package dundercraft.horde.mixin;

import net.nekoyuni.SimpleEnemyMod.config.common.AiShootingConfig;
import net.nekoyuni.SimpleEnemyMod.entity.ai.goals.MoveToAttackRangeGoal;
import org.spongepowered.asm.mixin.Final;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Mutable;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(value = MoveToAttackRangeGoal.class, remap = false)
abstract class MoveToAttackRangeGoalMixin {
    @Shadow @Final @Mutable private double attackRange;

    @Inject(method = "<init>", at = @At("RETURN"))
    private void clampToShootDistance(CallbackInfo ci) {
        double maxShoot = AiShootingConfig.MAX_SHOOT_DISTANCE.get();
        double desired = Math.max(16.0, maxShoot - 6.0);
        if (attackRange > desired) {
            attackRange = desired;
        }
    }
}
