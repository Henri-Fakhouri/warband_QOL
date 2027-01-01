using System;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Collections.Generic;

static partial class Package {
    public const int Saber = 1048576;
    const string SaberId = "itm_qol_lightsaber";
    const string SaberLoad = "\r\nload_mod_resource = qol_arc_blade\r\n";
    // A single mesh cannot double as the persistent belt scabbard of a drawn sword.
    // Clear the carry location and show-holster bits, leaving all attacks untouched.
    const string SaberBlock = " " + SaberId + " Lightsaber Lightsaber 1  qol_arc_blade 0  137443151875 9223635919670608127 1 0 1.2 0 0 0 0 30 0 125 0 240 0 506 250\r\n 0\r\n0\r\n\r\n";

    static readonly string LegacySaberBlock = SaberBlock.Replace("9223635919670608127", "9223635954298781951");

    public static bool NeedsSaberUpgrade(string folder) {
        string file = Path.Combine(PendorDir(folder),"item_kinds1.txt");
        return File.Exists(file) && File.ReadAllText(file,Bytes).Contains(LegacySaberBlock);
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
            extra.Any(id => !id.StartsWith("itm_qolt_",StringComparison.Ordinal) && id!=SaberId && id!=RifleItemId && id!=AmmoItemId))
            throw new IOException("Unsupported Pendor item table. Existing equipment was left intact.");
        if (ids.Contains(SaberId) && !text.Contains(SaberBlock) && !text.Contains(LegacySaberBlock))
            throw new IOException("Modified Lightsaber item. Restore its original entry first.");
        return ids;
    }

    static void SetSaber(string folder) {
        string dir = PendorDir(folder);
        string file = Path.Combine(dir,"item_kinds1.txt"), ini = Path.Combine(dir,"module.ini");
        string items = File.ReadAllText(file,Bytes), config = File.ReadAllText(ini,Bytes);
        var ids = EquipmentIds(items);
        var assets = new Dictionary<string,byte[]>();
        foreach (string ext in new[]{"brf","dds"}) {
            string path = Path.Combine(dir,ext=="brf" ? "Resource" : "Textures","qol_arc_blade."+ext);
            using (var stream = Assembly.GetExecutingAssembly().GetManifestResourceStream("saber."+ext))
            using (var ms = new MemoryStream()) {
                stream.CopyTo(ms);
                assets[path] = ms.ToArray();
            }
            if (File.Exists(path) && !File.ReadAllBytes(path).SequenceEqual(assets[path]))
                throw new IOException("Modified Lightsaber asset. Refusing to overwrite "+path);
        }
        foreach (var pair in assets) {
            if (File.Exists(pair.Key)) continue;
            Directory.CreateDirectory(Path.GetDirectoryName(pair.Key));
            string temp = pair.Key+"."+Guid.NewGuid().ToString("N")+".tmp";
            try { File.WriteAllBytes(temp,pair.Value); File.Move(temp,pair.Key); }
            finally { if (File.Exists(temp)) File.Delete(temp); }
        }
        if (!config.Contains(SaberLoad)) WriteModFile(ini,config+SaberLoad);
        if (!ids.Contains(SaberId)) {
            string next = items.Replace("version 3\r\n"+ids.Count+"\r\n","version 3\r\n"+(ids.Count+1)+"\r\n")+SaberBlock;
            EquipmentIds(next);
            WriteModFile(file,next);
        } else if (items.Contains(LegacySaberBlock)) {
            WriteModFile(file,items.Replace(LegacySaberBlock,SaberBlock));
        }
    }

    static string SaberChoices(string dir,long back) {
        int idx = EquipmentIds(File.ReadAllText(Path.Combine(dir,"item_kinds1.txt"),Bytes)).IndexOf(SaberId);
        if (idx<0) throw new IOException("Lightsaber missing from item table.");
        long item = 288230376151711744L + idx;
        const string player = "360287970189639680", local = "1224979098644774912";
        return " mno_qol_saber_claim  2 2167 2 "+local+" "+player+" 30 2 "+local+" 1  Give_Lightsaber  2 1530 3 "+player+" "+item+
               " 0 2060 1 "+back+"  .  mno_qol_saber_remove  2 1073741974 1 "+item+" 151 2 "+player+" "+item+
               "  Remove_Lightsaber  2 1531 2 "+player+" "+item+" 2060 1 "+back+"  . ";
    }
}
