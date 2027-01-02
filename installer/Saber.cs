using System;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Collections.Generic;

static partial class Package {
    public const int Saber = 1048576;
    const string SaberId = "itm_qol_lightsaber";
    const string SaberLoad = "\r\nload_mod_resource = qol_arc_blade\r\n";
    // Polearm matching Templar Banner (foot + mounted swings/thrusts), with carry/holster bits cleared
    // so the blade attaches only to the right hand and retracts cleanly when sheathed.
    const string SaberBlock = " " + SaberId + " Lightsaber Lightsaber 1  qol_arc_blade 0  137579728900 8725724303200000 1 0 1.2 0 0 0 0 30 0 125 0 240 0 506 250\r\n 0\r\n0\r\n\r\n";

    const string BonkId = "itm_qol_giant_bonk";
    const string BonkLoad = "\r\nload_mod_resource = qol_giant_bonk\r\n";
    // Both thrust and swing use 250 + (dt_blunt << 8).
    const string BonkBlock = " " + BonkId + " Giant_Bonk Giant_Bonk 1  qol_giant_bonk 0  137579728900 8725724303200000 1 0 1.2 0 0 0 0 30 0 125 0 240 0 762 762\r\n 0\r\n0\r\n\r\n";

    static readonly string[] LegacySaberBlocks = {
        " " + SaberId + " Lightsaber Lightsaber 1  qol_arc_blade 0  137443151875 9223635919670608127 1 0 1.2 0 0 0 0 30 0 125 0 240 0 506 250\r\n 0\r\n0\r\n\r\n",
        " " + SaberId + " Lightsaber Lightsaber 1  qol_arc_blade 0  137443151875 9223635954298781951 1 0 1.2 0 0 0 0 30 0 125 0 240 0 506 250\r\n 0\r\n0\r\n\r\n",
    };
    const string LegacySaberBrfHash = "9be566ffbd7f27369b10081457ddf6d32ece2fe359e04998a47112624adfb086";

    public static bool NeedsSaberUpgrade(string folder) {
        string dir = PendorDir(folder);
        string file = Path.Combine(dir,"item_kinds1.txt");
        if (File.Exists(file)) {
            string text = File.ReadAllText(file,Bytes);
            if (!text.Contains(BonkBlock) || LegacySaberBlocks.Any(b => text.Contains(b))) return true;
        }
        string brf = Path.Combine(dir,"Resource","qol_arc_blade.brf");
        return File.Exists(brf) && Hash(File.ReadAllBytes(brf)) == LegacySaberBrfHash;
    }

    // Keep every existing numeric item ID regardless of equipment installation order.
    static List<string> EquipmentIds(string text) {
        var ids = text.Split('\n').Where(l => l.StartsWith(" itm_", StringComparison.Ordinal))
                      .Select(l => l.Split(' ')[1]).ToList();
        if (ids.Count < 1651 || !text.StartsWith("itemsfile version 3\r\n"+ids.Count+"\r\n", StringComparison.Ordinal))
            throw new IOException("Unexpected Pendor item header or count.");
        int end = ids.Count == 1651 ? text.Length : text.IndexOf(" "+ids[1651]+" ",StringComparison.Ordinal);
        string clean = text.Substring(0,end).Replace("version 3\r\n"+ids.Count+"\r\n","version 3\r\n1651\r\n");
        var extra = ids.Skip(1651).ToList();
        if (Hash(Bytes.GetBytes(clean)) != ItemHash || extra.Distinct().Count()!=extra.Count ||
            extra.Any(id => !id.StartsWith("itm_qolt_",StringComparison.Ordinal) && id!=SaberId && id!=BonkId && id!=RifleItemId && id!=AmmoItemId))
            throw new IOException("Unsupported Pendor item table. Existing equipment was left intact.");
        if (ids.Contains(SaberId) && !text.Contains(SaberBlock) && !LegacySaberBlocks.Any(b => text.Contains(b)))
            throw new IOException("Modified Lightsaber item. Restore its original entry first.");
        if (ids.Contains(BonkId) && !text.Contains(BonkBlock))
            throw new IOException("Modified Giant Bonk item. Restore its original entry first.");
        return ids;
    }

    static void SetSaber(string folder) {
        string dir = PendorDir(folder);
        string file = Path.Combine(dir,"item_kinds1.txt"), ini = Path.Combine(dir,"module.ini");
        string items = File.ReadAllText(file,Bytes), config = File.ReadAllText(ini,Bytes);
        var ids = EquipmentIds(items);
        var assets = new Dictionary<string,byte[]>();
        var replace = new HashSet<string>();
        foreach (string asset in new[]{"saber","bonk"})
        foreach (string ext in new[]{"brf","dds"}) {
            string path = Path.Combine(dir,ext=="brf" ? "Resource" : "Textures",(asset=="saber" ? "qol_arc_blade." : "qol_giant_bonk.")+ext);
            using (var stream = Assembly.GetExecutingAssembly().GetManifestResourceStream(asset+"."+ext))
            using (var ms = new MemoryStream()) {
                stream.CopyTo(ms);
                assets[path] = ms.ToArray();
            }
            if (File.Exists(path)) {
                byte[] existing = File.ReadAllBytes(path);
                if (!existing.SequenceEqual(assets[path])) {
                    if (asset=="saber" && ext=="brf" && Hash(existing)==LegacySaberBrfHash) replace.Add(path);
                    else throw new IOException("Modified polearm asset. Refusing to overwrite "+path);
                }
            }
        }
        foreach (var pair in assets) {
            bool upgradeAsset = replace.Contains(pair.Key);
            if (File.Exists(pair.Key) && !upgradeAsset) continue;
            Directory.CreateDirectory(Path.GetDirectoryName(pair.Key));
            string temp = pair.Key+"."+Guid.NewGuid().ToString("N")+".tmp";
            try {
                File.WriteAllBytes(temp,pair.Value);
                if (upgradeAsset) File.Replace(temp,pair.Key,null);
                else File.Move(temp,pair.Key);
            } finally { if (File.Exists(temp)) File.Delete(temp); }
        }
        string nextIni = config;
        if (!config.Contains(SaberLoad)) nextIni += SaberLoad;
        if (!config.Contains(BonkLoad)) nextIni += BonkLoad;
        string next = items;
        foreach (string legacy in LegacySaberBlocks) next = next.Replace(legacy,SaberBlock);
        int count = ids.Count;
        if (!ids.Contains(SaberId)) { next += SaberBlock; count++; }
        if (!ids.Contains(BonkId)) { next += BonkBlock; count++; }
        next = next.Replace("version 3\r\n"+ids.Count+"\r\n","version 3\r\n"+count+"\r\n");
        EquipmentIds(next);
        if (nextIni != config) WriteModFile(ini,nextIni);
        if (next != items) WriteModFile(file,next);
    }

    static string SaberChoices(string dir,long back) {
        var ids = EquipmentIds(File.ReadAllText(Path.Combine(dir,"item_kinds1.txt"),Bytes));
        return PolearmChoices(ids.IndexOf(SaberId),"saber","Lightsaber",back)
             + PolearmChoices(ids.IndexOf(BonkId),"bonk","Giant_Bonk",back);
    }

    static string PolearmChoices(int idx,string key,string title,long back) {
        if (idx<0) throw new IOException(title+" missing from item table.");
        long item = 288230376151711744L + idx;
        const string player = "360287970189639680", local = "1224979098644774912";
        return " mno_qol_"+key+"_claim  2 2167 2 "+local+" "+player+" 30 2 "+local+" 1  Give_"+title+"  2 1530 3 "+player+" "+item+
               " 0 2060 1 "+back+"  .  mno_qol_"+key+"_remove  2 1073741974 1 "+item+" 151 2 "+player+" "+item+
               "  Remove_"+title+"  2 1531 2 "+player+" "+item+" 2060 1 "+back+"  . ";
    }
}
