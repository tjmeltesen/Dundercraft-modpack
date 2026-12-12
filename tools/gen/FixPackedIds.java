import funwayguy.xbt.std.*;
import funwayguy.xbt.util.XBTFileIO;
import java.io.File;
import java.util.*;

/** Pack BQ 4.x database IDs as (ref << 8) | 1 so getRefID(id)=ref is unique. */
public class FixPackedIds {
  static int pack(int ref) {
    if (ref < 0) throw new IllegalArgumentException("neg " + ref);
    // already packed if high bits set and matches filename convention
    return (ref << 8) | 1;
  }

  static int unpackOrSelf(int id) {
    // If already looks packed (low byte nonzero and >>>8 used), keep ref via >>>8
    // Our broken files use raw 0..n with low-byte==id for id<256
    return id; // we'll pass the intended ref index explicitly
  }

  static void packTasksOrRewards(XBTTagCompound root, String key) {
    XBTTagList list = root.getList(key);
    if (list == null) return;
    int i = 0;
    XBTTagList neu = new XBTTagList();
    for (Iterator<?> it = list.iterator(); it.hasNext();) {
      Object o = it.next();
      if (!(o instanceof XBTTagCompound)) continue;
      XBTTagCompound t = (XBTTagCompound) o;
      int old = t.isPrimitive("id") ? t.getInt("id") : i;
      // old ids were 0..n-1 within the list; use that index as ref
      int ref = old; // for our pack, old was already the index
      // If somehow already packed, take >>>8
      if (old > 255 || (old & 0xFF) != old) {
        // could be packed already
        if ((old & 0xFF) != 0 && (old >>> 8) < 64) ref = old >>> 8;
      }
      t.setInt("id", pack(ref));
      neu.appendTag(t);
      i++;
    }
    root.setTag(key, neu);
  }

  static void fixQuest(File f, int fileRef) throws Exception {
    XBTTagCompound root = XBTFileIO.readFile(f, XBTTagCompound.class, true);
    int qid = root.isPrimitive("questID") ? root.getInt("questID") : fileRef;
    int ref = qid;
    if (qid > 255 && (qid & 0xFF) != 0) ref = qid >>> 8;
    else ref = fileRef; // trust filename for broken packs
    root.setInt("questID", pack(ref));

    if (root.hasKey("preRequisites")) {
      int[] reqs = root.getIntArray("preRequisites");
      int[] packed = new int[reqs.length];
      for (int i = 0; i < reqs.length; i++) {
        int r = reqs[i];
        if (r > 255 && (r & 0xFF) != 0) packed[i] = r; // already
        else packed[i] = pack(r);
      }
      root.setIntArray("preRequisites", packed);
    }

    packTasksOrRewards(root, "tasks");
    packTasksOrRewards(root, "rewards");
    XBTFileIO.writeFile(root, f, true);
    System.out.println("quest fileRef="+fileRef+" -> questID="+pack(ref));
  }

  static void fixChapter(File f, int fileRef) throws Exception {
    XBTTagCompound root = XBTFileIO.readFile(f, XBTTagCompound.class, true);
    int cid = root.isPrimitive("chapterID") ? root.getInt("chapterID") : fileRef;
    int ref = (cid > 255 && (cid & 0xFF) != 0) ? cid >>> 8 : fileRef;
    root.setInt("chapterID", pack(ref));

    XBTTagList quests = root.getList("quests");
    if (quests != null) {
      XBTTagList neu = new XBTTagList();
      for (Iterator<?> it = quests.iterator(); it.hasNext();) {
        Object o = it.next();
        if (!(o instanceof XBTTagCompound)) continue;
        XBTTagCompound e = (XBTTagCompound) o;
        if (e.isPrimitive("questID")) {
          int q = e.getInt("questID");
          int qr = (q > 255 && (q & 0xFF) != 0) ? q >>> 8 : q;
          e.setInt("questID", pack(qr));
        }
        if (e.isPrimitive("id")) {
          int id = e.getInt("id");
          int ir = (id > 255 && (id & 0xFF) != 0) ? id >>> 8 : id;
          e.setInt("id", pack(ir));
        }
        neu.appendTag(e);
      }
      root.setTag("quests", neu);
    }
    XBTFileIO.writeFile(root, f, true);
    System.out.println("chapter fileRef="+fileRef+" -> chapterID="+pack(ref));
  }

  public static void main(String[] args) throws Exception {
    File quests = new File(args[0]);
    File chapters = new File(args[1]);
    File[] qf = quests.listFiles((d, n) -> n.matches("quest_[0-9]+\\.xbt"));
    Arrays.sort(qf, Comparator.comparingInt(f -> Integer.parseInt(f.getName().replaceAll("\\D", ""))));
    for (File f : qf) {
      int ref = Integer.parseInt(f.getName().replaceAll("\\D", ""));
      fixQuest(f, ref);
    }
    File[] cf = chapters.listFiles((d, n) -> n.matches("chapter_[0-9]+\\.xbt"));
    Arrays.sort(cf, Comparator.comparingInt(f -> Integer.parseInt(f.getName().replaceAll("\\D", ""))));
    for (File f : cf) {
      int ref = Integer.parseInt(f.getName().replaceAll("\\D", ""));
      fixChapter(f, ref);
    }
    System.out.println("FIXED quests=" + qf.length + " chapters=" + cf.length);
  }
}