package dundercraft.horde.mixin;

import dundercraft.horde.HordeRules;

import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.monster.Zombie;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.DoorBlock;
import net.minecraft.world.level.block.SlabBlock;
import net.minecraft.world.level.block.StairBlock;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraftforge.event.ForgeEventFactory;
import net.petemc.undeadnights.command.HordeMobsCommand;
import net.petemc.undeadnights.entity.ai.goal.BreakBlockGoal;
import org.spongepowered.asm.mixin.Final;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.Redirect;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

@Mixin(value = BreakBlockGoal.class, remap = false)
abstract class BreakBlockGoalMixin {
    @Shadow @Final private Zombie mob;
    @Shadow private BlockPos targetBlock;
    @Shadow private float scaledTargetDestroyTime;
    @Shadow private float ratio;

    @Inject(method = "m_8036_", at = @At("RETURN"), cancellable = true)
    private void checkBarrier(CallbackInfoReturnable<Boolean> result) {
        Level level = mob.m_9236_();
        if (result.getReturnValue()) {
            if (HordeRules.canBreakBarrier(mob, level, targetBlock)) {
                return;
            }
            result.setReturnValue(false);
        }
        if (!HordeMobsCommand.hordeZombiesCanBreakBlocks || !HordeRules.isHordeMob(mob)) {
            return;
        }
        LivingEntity target = mob.m_5448_();
        if (target == null || mob.m_217043_().m_188501_() < 0.4f) {
            return;
        }
        Direction toward = dundercraft$toward(target);
        if (!mob.m_21573_().m_26571_() && !(mob.f_19862_ && mob.m_6350_() == toward)) {
            return;
        }
        BlockPos fallback = dundercraft$findBarrier(level, target, toward);
        if (fallback != null) {
            float destroyTime = level.m_8055_(fallback).m_60734_().m_155943_();
            float scaled = destroyTime >= 50.0f ? 25.0f : Math.max(0.05f, destroyTime * 1.5f);
            targetBlock = fallback;
            scaledTargetDestroyTime = scaled;
            ratio = 10.0f / scaled;
            result.setReturnValue(true);
        }
    }

    @Inject(method = "m_8045_", at = @At("RETURN"), cancellable = true)
    private void keepValidBarrier(CallbackInfoReturnable<Boolean> result) {
        if (result.getReturnValue() && (targetBlock == null || !HordeRules.canBreakBarrier(mob, mob.m_9236_(), targetBlock))) {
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

    @Unique
    private Direction dundercraft$toward(LivingEntity target) {
        double dx = target.m_20185_() - mob.m_20185_();
        double dz = target.m_20189_() - mob.m_20189_();
        return (dx * dx + dz * dz) > 1.0e-4 ? Direction.m_122366_(dx, 0.0, dz) : mob.m_6350_();
    }

    @Unique
    private BlockPos dundercraft$findBarrier(Level level, LivingEntity target, Direction toward) {
        BlockPos base = mob.m_20183_();
        Direction facing = mob.m_6350_();
        double dx = target.m_20185_() - mob.m_20185_();
        double dz = target.m_20189_() - mob.m_20189_();
        Direction lateral = null;
        if (toward.m_122434_() == Direction.Axis.Z && Math.abs(dx) > 0.05) {
            lateral = dx > 0 ? Direction.EAST : Direction.WEST;
        } else if (toward.m_122434_() == Direction.Axis.X && Math.abs(dz) > 0.05) {
            lateral = dz > 0 ? Direction.SOUTH : Direction.NORTH;
        }
        int dy = target.m_146904_() - mob.m_146904_();

        // Check head-height self (thin far-side doors/panes), front blocks, target-facing blocks, doorway-jamb offsets, then foot-level self.
        BlockPos[] candidates = new BlockPos[] {
            base.m_7494_(),
            base.m_121945_(facing).m_7494_(),
            base.m_121945_(facing),
            toward != facing ? base.m_121945_(toward).m_7494_() : null,
            toward != facing ? base.m_121945_(toward) : null,
            lateral != null ? base.m_121945_(toward).m_121945_(lateral).m_7494_() : null,
            lateral != null ? base.m_121945_(toward).m_121945_(lateral) : null,
            lateral != null ? base.m_121945_(lateral).m_7494_() : null,
            lateral != null ? base.m_121945_(lateral) : null,
            base,
            dy > 2 ? base.m_121945_(toward).m_6630_(2) : (dy < -2 ? base.m_121945_(toward).m_7495_() : null),
            dy > 2 ? base.m_6630_(2) : (dy < -2 ? base.m_7495_() : null)
        };
        for (BlockPos candidate : candidates) {
            if (candidate == null) {
                continue;
            }
            if (candidate.equals(base)) {
                Block block = level.m_8055_(candidate).m_60734_();
                if (block instanceof SlabBlock || block instanceof StairBlock) {
                    continue;
                }
            }
            if (dundercraft$isEligibleBarrier(level, candidate)) {
                return candidate.m_7949_();
            }
        }
        return null;
    }

    @Unique
    private boolean dundercraft$isEligibleBarrier(Level level, BlockPos pos) {
        if (!HordeRules.canBreakBarrier(mob, level, pos)) {
            return false;
        }
        BlockState state = level.m_8055_(pos);
        Block block = state.m_60734_();
        float destroyTime = block.m_155943_();
        if (destroyTime < 0.0f) {
            return false;
        }
        if (block instanceof DoorBlock && destroyTime == 3.0f) {
            return true;
        }
        int tier = HordeMobsCommand.hordeZombiesBlockBreakingTier;
        if (destroyTime > 0.6f && tier <= 1) {
            return false;
        }
        if (destroyTime > 3.0f && tier == 2) {
            return false;
        }
        if (destroyTime > 20.0f && tier == 3) {
            return false;
        }
        return destroyTime <= 75.0f;
    }
}
