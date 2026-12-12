package dundercraft.boss;

import com.tacz.guns.api.event.common.EntityHurtByGunEvent;
import com.tacz.guns.entity.EntityKineticBullet;
import java.util.UUID;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.tags.DamageTypeTags;
import net.minecraft.tags.TagKey;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.ai.attributes.AttributeModifier;
import net.minecraft.world.entity.ai.attributes.Attributes;
import net.minecraftforge.entity.PartEntity;
import net.minecraftforge.event.entity.EntityJoinLevelEvent;
import net.minecraftforge.event.entity.living.LivingHurtEvent;
import net.minecraftforge.eventbus.api.EventPriority;
import net.minecraftforge.eventbus.api.SubscribeEvent;
import net.minecraftforge.fml.common.Mod;

@Mod(BossRules.ID)
@Mod.EventBusSubscriber(modid = BossRules.ID)
public final class BossRules {
    public static final String ID = "dundercraft_boss_rules";
    private static final TagKey<EntityType<?>> BOSSES = TagKey.m_203882_(
        Registries.f_256939_, ResourceLocation.parse("dundercraft:bosses"));
    private static final float GUN_DAMAGE = 0.70f;
    private static final AttributeModifier BOSS_HEALTH = new AttributeModifier(
        UUID.fromString("d3ef0a27-de3b-4faf-bbd6-c2516b43daab"), "Dundercraft boss health",
        0.20, AttributeModifier.Operation.MULTIPLY_TOTAL);

    @SubscribeEvent(priority = EventPriority.LOWEST)
    public static void reduceBulletDamage(EntityHurtByGunEvent.Pre event) {
        Entity target = event.getHurtEntity();
        if (target instanceof PartEntity<?> part) {
            target = part.getParent();
        }
        if (event.getLogicalSide().isServer() && target != null && target.m_6095_().m_204039_(BOSSES)) {
            event.setBaseAmount(event.getBaseAmount() * GUN_DAMAGE);
        }
    }

    @SubscribeEvent(priority = EventPriority.LOWEST)
    public static void reduceExplosiveAmmoDamage(LivingHurtEvent event) {
        var source = event.getSource();
        if (!event.getEntity().m_9236_().m_5776_() && source.m_7640_() instanceof EntityKineticBullet
            && source.m_269533_(DamageTypeTags.f_268415_) && event.getEntity().m_6095_().m_204039_(BOSSES)) {
            event.setAmount(event.getAmount() * GUN_DAMAGE);
        }
    }

    @SubscribeEvent(priority = EventPriority.LOWEST)
    public static void increaseBossHealth(EntityJoinLevelEvent event) {
        if (event.getLevel().m_5776_() || !(event.getEntity() instanceof LivingEntity boss)
            || !boss.m_6095_().m_204039_(BOSSES)) {
            return;
        }
        var health = boss.m_21051_(Attributes.f_22276_);
        if (health != null && !health.m_22109_(BOSS_HEALTH)) {
            float healthFraction = boss.m_21223_() / boss.m_21233_();
            health.m_22125_(BOSS_HEALTH);
            boss.m_21153_(healthFraction * boss.m_21233_());
        }
    }
}
