function initializeCoreMod() {
    var Opcodes = Java.type('org.objectweb.asm.Opcodes');
    var FieldInsnNode = Java.type('org.objectweb.asm.tree.FieldInsnNode');
    var InsnList = Java.type('org.objectweb.asm.tree.InsnList');
    var InsnNode = Java.type('org.objectweb.asm.tree.InsnNode');
    var JumpInsnNode = Java.type('org.objectweb.asm.tree.JumpInsnNode');
    var LabelNode = Java.type('org.objectweb.asm.tree.LabelNode');
    var MethodInsnNode = Java.type('org.objectweb.asm.tree.MethodInsnNode');
    var TypeInsnNode = Java.type('org.objectweb.asm.tree.TypeInsnNode');

    var sem = 'net/nekoyuni/SimpleEnemyMod/';
    var pmc = sem + 'entity/unit/PmcUnitEntity';
    var dropsEvent = 'net/minecraftforge/event/entity/living/LivingDropsEvent';
    var random = 'java/util/concurrent/ThreadLocalRandom';
    var dropsConfig = sem + 'config/common/DropsConfig';

    function expect(actual, expected, path) {
        if (actual !== expected) {
            throw new Error('Dundercraft SEM: ' + path + ' expected ' + expected + ', found ' + actual);
        }
    }

    function patchGarrison(method) {
        var allocations = 0;
        var types = 0;
        var constructors = 0;
        for (var insn = method.instructions.getFirst(); insn !== null; insn = insn.getNext()) {
            var opcode = insn.getOpcode();
            if (opcode === Opcodes.NEW &&
                (insn.desc === sem + 'entity/unit/RUunitEntity' || insn.desc === sem + 'entity/unit/USunitEntity')) {
                insn.desc = pmc;
                allocations++;
            }
            if (opcode === Opcodes.GETSTATIC && insn.owner === sem + 'registry/ModEntities' &&
                (insn.name === 'RUUNIT' || insn.name === 'USUNIT')) {
                insn.name = 'PMCUNIT';
                types++;
            }
            if (opcode === Opcodes.INVOKESPECIAL && insn.name === '<init>' &&
                (insn.owner === sem + 'entity/unit/RUunitEntity' || insn.owner === sem + 'entity/unit/USunitEntity')) {
                insn.owner = pmc;
                constructors++;
            }
        }
        expect(allocations, 2, 'garrison unit allocations');
        expect(types, 2, 'garrison registry entries');
        expect(constructors, 2, 'garrison constructors');
        return method;
    }

    // Apply DropsConfig.GUN_DROP_CHANCE to recruited PMCs so all unit types share the same drop cap.
    function patchOwnedGunDrop(method) {
        var adds = [];
        for (var insn = method.instructions.getFirst(); insn !== null; insn = insn.getNext()) {
            if (insn.getOpcode() === Opcodes.INVOKEINTERFACE && insn.owner === 'java/util/Collection' &&
                insn.name === 'add' && insn.desc === '(Ljava/lang/Object;)Z') {
                adds.push(insn);
            }
        }
        expect(adds.length, 1, method.name + ' drop additions');
        var add = adds[0];
        var keep = new LabelNode();
        var done = new LabelNode();
        var gate = new InsnList();
        gate.add(new MethodInsnNode(Opcodes.INVOKESTATIC, random, 'current', '()L' + random + ';', false));
        gate.add(new MethodInsnNode(Opcodes.INVOKEVIRTUAL, random, 'nextDouble', '()D', false));
        gate.add(new FieldInsnNode(Opcodes.GETSTATIC, dropsConfig, 'GUN_DROP_CHANCE',
            'Lnet/minecraftforge/common/ForgeConfigSpec$DoubleValue;'));
        gate.add(new MethodInsnNode(Opcodes.INVOKEVIRTUAL, 'net/minecraftforge/common/ForgeConfigSpec$DoubleValue',
            'get', '()Ljava/lang/Object;', false));
        gate.add(new TypeInsnNode(Opcodes.CHECKCAST, 'java/lang/Double'));
        gate.add(new MethodInsnNode(Opcodes.INVOKEVIRTUAL, 'java/lang/Double', 'doubleValue', '()D', false));
        gate.add(new InsnNode(Opcodes.DCMPL));
        gate.add(new JumpInsnNode(Opcodes.IFLE, keep));
        // Skip Collection.add and leave its false result for the original POP.
        gate.add(new InsnNode(Opcodes.POP2));
        gate.add(new InsnNode(Opcodes.ICONST_0));
        gate.add(new JumpInsnNode(Opcodes.GOTO, done));
        gate.add(keep);
        method.instructions.insertBefore(add, gate);
        method.instructions.insert(add, done);
        return method;
    }

    var dropHandler = 'net.nekoyuni.SimpleEnemyMod.event.common.UnitDropsHandler';
    return {
        pmc_village_garrison: {
            target: {
                type: 'METHOD', class: 'net.nekoyuni.SimpleEnemyMod.event.common.VillageGarrisonHandler',
                methodName: 'spawnGuard', methodDesc: '(Lnet/minecraft/server/level/ServerLevel;Lnet/minecraft/core/BlockPos;Z)V'
            },
            transformer: patchGarrison
        },
        owned_pmc_gun_drop: {
            target: {
                type: 'METHOD', class: dropHandler,
                methodName: 'dropPmcWeapon', methodDesc: '(L' + pmc + ';L' + dropsEvent + ';)V'
            },
            transformer: patchOwnedGunDrop
        }
    };
}
