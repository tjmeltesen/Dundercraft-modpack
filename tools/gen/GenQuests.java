import com.google.gson.*;
import funwayguy.xbt.std.*;
import funwayguy.xbt.util.XBTFileIO;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;

/**
 * Generates BetterQuesting 4.x pack data.
 * BQ 4.x SimpleDatabase packs IDs as (ref << 8) | salt; getRefID is id >>> 8.
 * Sequential IDs 0 and 1 collide on the same ref bit. Use packId(ref).
 */
public class GenQuests {
    /** Stable packed DB id: ref in high bits, nonzero low byte. */
    static int packId(int ref) {
        if (ref < 0 || ref > (Integer.MAX_VALUE >>> 8)) {
            throw new IllegalArgumentException("Reference ID out of range: " + ref);
        }
        return (ref << 8) | 1;
    }

    static XBTTagCompound makeStack(JsonObject o) {
        XBTTagCompound c = new XBTTagCompound();
        c.setString("reg", o.get("reg").getAsString());
        c.setString("id", o.get("id").getAsString());
        c.setInt("count", o.get("count").getAsInt());
        if (o.has("data")) c.setTag("data", jsonToXbt(o.getAsJsonObject("data")));
        return c;
    }

    static XBTTagCompound jsonToXbt(JsonObject obj) {
        XBTTagCompound c = new XBTTagCompound();
        for (Map.Entry<String, JsonElement> e : obj.entrySet()) {
            String k = e.getKey();
            JsonElement v = e.getValue();
            if (v.isJsonObject()) {
                JsonObject vo = v.getAsJsonObject();
                if (vo.has("reg") && vo.has("id") && vo.has("count")) {
                    c.setTag(k, makeStack(vo));
                } else {
                    c.setTag(k, jsonToXbt(vo));
                }
            } else if (v.isJsonArray()) {
                XBTTagList list = new XBTTagList();
                for (JsonElement el : v.getAsJsonArray()) {
                    if (el.isJsonObject()) {
                        JsonObject eo = el.getAsJsonObject();
                        if (eo.has("reg") && eo.has("id") && eo.has("count")) {
                            list.appendTag(makeStack(eo));
                        } else {
                            list.appendTag(jsonToXbt(eo));
                        }
                    }
                }
                c.setTag(k, list);
            } else if (v.isJsonPrimitive()) {
                JsonPrimitive p = v.getAsJsonPrimitive();
                if (p.isBoolean()) c.setBoolean(k, p.getAsBoolean());
                else if (p.isNumber()) c.setInt(k, p.getAsInt());
                else if (p.isString()) c.setString(k, p.getAsString());
            }
        }
        return c;
    }

    static void validate(JsonArray chapters) {
        Map<Integer, JsonArray> prerequisites = new HashMap<>();
        int chapterId = 0;
        for (JsonElement chapter : chapters) {
            JsonObject ch = chapter.getAsJsonObject();
            // The Forge config loader reads chapters by database ID.
            if (ch.get("id").getAsInt() != chapterId++) {
                throw new IllegalArgumentException("Chapter IDs must follow book order");
            }
            for (JsonElement quest : ch.getAsJsonArray("quests")) {
                JsonObject q = quest.getAsJsonObject();
                int id = q.get("id").getAsInt();
                packId(id);
                if (prerequisites.putIfAbsent(id, q.getAsJsonArray("reqs")) != null) {
                    throw new IllegalArgumentException("Duplicate quest ID: " + id);
                }
                for (String key : List.of("tasks", "rewards")) {
                    Set<Integer> ids = new HashSet<>();
                    int index = 0;
                    for (JsonElement element : q.getAsJsonArray(key)) {
                        JsonObject entry = element.getAsJsonObject();
                        int ref = entry.has("id") ? entry.get("id").getAsInt() : index;
                        index++;
                        if (!ids.add(packId(ref))) {
                            throw new IllegalArgumentException("Duplicate " + key + " ID in quest " + id);
                        }
                    }
                }
            }
        }
        Set<Integer> checked = new HashSet<>();
        Set<Integer> visiting = new HashSet<>();
        for (int id : prerequisites.keySet()) {
            checkPrerequisites(id, prerequisites, checked, visiting);
        }
    }

    static void checkPrerequisites(int id, Map<Integer, JsonArray> prerequisites,
                                   Set<Integer> checked, Set<Integer> visiting) {
        if (checked.contains(id)) return;
        if (!prerequisites.containsKey(id)) {
            throw new IllegalArgumentException("Missing prerequisite quest: " + id);
        }
        if (!visiting.add(id)) {
            throw new IllegalArgumentException("Circular prerequisites at quest " + id);
        }
        for (JsonElement prerequisite : prerequisites.get(id)) {
            checkPrerequisites(prerequisite.getAsInt(), prerequisites, checked, visiting);
        }
        visiting.remove(id);
        checked.add(id);
    }

    public static void main(String[] args) throws Exception {
        Path specPath = Paths.get(args[0]);
        Path outDir = Paths.get(args[1]);
        JsonObject spec = JsonParser.parseString(Files.readString(specPath, StandardCharsets.UTF_8)).getAsJsonObject();
        validate(spec.getAsJsonArray("chapters"));

        Files.createDirectories(outDir.resolve("chapters"));
        Files.createDirectories(outDir.resolve("quests"));

        XBTTagCompound settings = new XBTTagCompound();
        XBTTagCompound sBq = new XBTTagCompound();
        sBq.setString("pack_name", spec.get("pack_name").getAsString());
        sBq.setBoolean("party_enable", true);
        // EDIT_MODE default in BQ is true; unlock ticks are skipped while it is on,
        // which leaves every quest LOCKED (gray). Always force it off in generated data.
        // BQ ResourcePath lowercases identifiers, so the on-disk key must be "editmode"
        // (writing "editMode" never loads and the default true sticks).
        sBq.setBoolean("editmode", false);
        settings.setTag("betterquesting", sBq);
        File settingsFile = outDir.resolve("settings.xbt").toFile();
        XBTFileIO.writeFile(settings, settingsFile, true);

        int qCount = 0;
        int cCount = 0;
        for (JsonElement ce : spec.getAsJsonArray("chapters")) {
            JsonObject ch = ce.getAsJsonObject();
            int cid = ch.get("id").getAsInt();
            XBTTagCompound chTag = new XBTTagCompound();
            chTag.setInt("chapterID", packId(cid));
            chTag.setInt("order", cid);

            XBTTagCompound chProps = new XBTTagCompound();
            XBTTagCompound chBq = new XBTTagCompound();
            chBq.setString("name", ch.get("name").getAsString());
            chBq.setString("desc", ch.get("desc").getAsString());
            chBq.setTag("icon", makeStack(ch.getAsJsonObject("icon")));
            // NORMAL: show unlocked/completed plus the next frontier. ALWAYS paints the
            // entire prereq tree gray and makes the book look fully locked.
            chBq.setString("visibility", "NORMAL");
            chProps.setTag("betterquesting", chBq);
            chTag.setTag("properties", chProps);

            XBTTagList chQuests = new XBTTagList();
            for (JsonElement qe : ch.getAsJsonArray("quests")) {
                JsonObject q = qe.getAsJsonObject();
                int qid = q.get("id").getAsInt();
                int packedQid = packId(qid);

                XBTTagCompound entry = new XBTTagCompound();
                entry.setInt("id", packedQid);
                entry.setInt("questID", packedQid);
                entry.setInt("x", q.get("x").getAsInt());
                entry.setInt("y", q.get("y").getAsInt());
                entry.setInt("w", 24);
                entry.setInt("h", 24);
                chQuests.appendTag(entry);

                XBTTagCompound qTag = new XBTTagCompound();
                qTag.setInt("questID", packedQid);

                JsonArray reqArr = q.getAsJsonArray("reqs");
                int[] reqs = new int[reqArr.size()];
                for (int i = 0; i < reqArr.size(); i++) reqs[i] = packId(reqArr.get(i).getAsInt());
                qTag.setIntArray("preRequisites", reqs);

                XBTTagCompound qProps = new XBTTagCompound();
                XBTTagCompound qBq = new XBTTagCompound();
                qBq.setString("name", q.get("name").getAsString());
                qBq.setString("desc", q.get("desc").getAsString());
                qBq.setTag("icon", makeStack(q.getAsJsonObject("icon")));
                qBq.setBoolean("is_main", q.get("main").getAsBoolean());
                qBq.setBoolean("auto_claim", q.get("auto_claim").getAsBoolean());
                qBq.setBoolean("is_global", false);
                qBq.setBoolean("global_share", false);
                qBq.setString("visibility", "NORMAL");
                qBq.setString("task_logic", "AND");
                qBq.setString("quest_logic", "AND");
                qProps.setTag("betterquesting", qBq);
                qTag.setTag("properties", qProps);

                XBTTagList tList = new XBTTagList();
                int ti = 0;
                for (JsonElement te : q.getAsJsonArray("tasks")) {
                    JsonObject to = te.getAsJsonObject();
                    XBTTagCompound tTag = new XBTTagCompound();
                    tTag.setString("type", to.get("type").getAsString());
                    int tRef = to.has("id") ? to.get("id").getAsInt() : ti;
                    tTag.setInt("id", packId(tRef));
                    ti++;
                    tTag.setTag("data", jsonToXbt(to.getAsJsonObject("data")));
                    tList.appendTag(tTag);
                }
                qTag.setTag("tasks", tList);

                XBTTagList rList = new XBTTagList();
                int ri = 0;
                for (JsonElement re : q.getAsJsonArray("rewards")) {
                    JsonObject ro = re.getAsJsonObject();
                    XBTTagCompound rTag = new XBTTagCompound();
                    rTag.setString("type", ro.get("type").getAsString());
                    int rRef = ro.has("id") ? ro.get("id").getAsInt() : ri;
                    rTag.setInt("id", packId(rRef));
                    ri++;
                    rTag.setTag("data", jsonToXbt(ro.getAsJsonObject("data")));
                    rList.appendTag(rTag);
                }
                qTag.setTag("rewards", rList);

                // Filename uses ref index (BQ saves as quest_{id>>>8}.xbt)
                File qf = outDir.resolve("quests/quest_" + qid + ".xbt").toFile();
                XBTFileIO.writeFile(qTag, qf, true);
                XBTTagCompound checkQ = XBTFileIO.readFile(qf, XBTTagCompound.class, true);
                if (checkQ.getInt("questID") != packedQid) throw new AssertionError("Mismatch quest " + qid);
                qCount++;
            }
            chTag.setTag("quests", chQuests);
            File cf = outDir.resolve("chapters/chapter_" + cid + ".xbt").toFile();
            XBTFileIO.writeFile(chTag, cf, true);
            XBTTagCompound checkC = XBTFileIO.readFile(cf, XBTTagCompound.class, true);
            if (checkC.getInt("chapterID") != packId(cid)) throw new AssertionError("Mismatch chapter " + cid);
            cCount++;
        }

        XBTTagCompound checkS = XBTFileIO.readFile(settingsFile, XBTTagCompound.class, true);
        String pn = checkS.getCompound("betterquesting").getString("pack_name");
        System.out.println("VERIFIED_XBT pack=" + pn + " chapters=" + cCount + " quests=" + qCount + " idScheme=pack(ref<<8|1)");
    }
}
