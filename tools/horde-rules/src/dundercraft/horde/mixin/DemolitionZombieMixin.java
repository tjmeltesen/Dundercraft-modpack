package dundercraft.horde.mixin;

import net.minecraft.world.entity.Entity;
import net.minecraft.world.level.Explosion;
import net.minecraft.world.level.Level;
import net.petemc.undeadnights.entity.DemolitionZombieEntity;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;

@Mixin(value = DemolitionZombieEntity.class, remap = false)
abstract class DemolitionZombieMixin {
    @Redirect(method = "m_6469_", at = @At(value = "INVOKE",
        target = "Lnet/minecraft/world/level/Level;m_255391_(Lnet/minecraft/world/entity/Entity;DDDFZLnet/minecraft/world/level/Level$ExplosionInteraction;)Lnet/minecraft/world/level/Explosion;"))
    private Explosion makeBurningDeathEntityOnly(
            Level level, Entity source, double x, double y, double z, float radius, boolean fire, Level.ExplosionInteraction interaction) {
        return level.m_255391_(source, x, y, z, 2.0f, false, Level.ExplosionInteraction.NONE);
    }
}
