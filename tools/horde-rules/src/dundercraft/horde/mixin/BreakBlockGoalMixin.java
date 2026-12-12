package dundercraft.horde.mixin;

import dundercraft.horde.HordeRules;

import net.minecraft.core.BlockPos;
import net.minecraft.world.entity.monster.Zombie;
import net.minecraft.world.level.Level;
import net.minecraftforge.event.ForgeEventFactory;
import net.petemc.undeadnights.entity.ai.goal.BreakBlockGoal;
import org.spongepowered.asm.mixin.Final;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.Redirect;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

@Mixin(value = BreakBlockGoal.class, remap = false)
abstract class BreakBlockGoalMixin {
    @Shadow @Final private Zombie mob;
    @Shadow private BlockPos targetBlock;

    @Inject(method = "m_8036_", at = @At("RETURN"), cancellable = true)
    private void checkBarrier(CallbackInfoReturnable<Boolean> result) {
        if (result.getReturnValue() && !HordeRules.canBreakBarrier(mob, mob.m_9236_(), targetBlock)) {
            result.setReturnValue(false);
        }
    }

    @Redirect(method = "m_8037_", at = @At(value = "INVOKE",
        target = "Lnet/minecraft/world/level/Level;m_46961_(Lnet/minecraft/core/BlockPos;Z)Z"))
    private boolean breakBarrier(Level level, BlockPos pos, boolean drops) {
        return HordeRules.canBreakBarrier(mob, level, pos) 
            && ForgeEventFactory.onEntityDestroyBlock(mob, pos, level.m_8055_(pos))
            && level.m_46953_(pos, drops, mob);
    }
}
