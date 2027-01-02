using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.Reflection;

static partial class Package {
    public const int Templar = 2048;
    const string IniHash = "4ff7ce4f8fec9cb35f18692a52aac0ce77b2b5859c5743cd9b9866f45081ce0b";
    const string ItemHash = "c447d0bbdbac93608466651319df8849c1cde9fef8b45bea2248121f28ca8573";
    const string CampHash = "5382f65f08eee534d7e19b60d3e67e001004dd0a155d0c511e4b1d154ebddc26";
    const string Load = "\r\nload_mod_resource = qolt_order\r\n";

    // The old Banner was a second Great Lance. Only migrate the exact shipped row.
    const string LegacyBanner = " itm_qolt_banner Templar_Banner Templar_Banner 1  qolt_banner 0  2251939538817028 27021597965549824 1 0 3.5 0 0 0 0 30 0 100 0 240 0 406 0\r\n";

    public static bool NeedsBannerUpgrade(string folder) {
        string file = Path.Combine(PendorDir(folder), "item_kinds1.txt");
        return File.Exists(file) && Bytes.GetString(File.ReadAllBytes(file)).Contains(LegacyBanner);
    }

    static string Recipe() {
        using (var reader = new StreamReader(Assembly.GetExecutingAssembly().GetManifestResourceStream("order")))
            return reader.ReadToEnd();
    }

    static string TemplarMenuChoices(string dir,long qolMenuTag) {
        var ids = EquipmentIds(File.ReadAllText(Path.Combine(dir,"item_kinds1.txt"),Bytes));
        var starts = new[] {"", "_k", "_b"}.Select(x => ids.IndexOf("itm_qolt_great_helm"+x)).ToArray();
        Check(starts.All(i => i>=1651), "order colors");
        const string player = "360287970189639680", local = "1224979098644774912";
        string space = "2167 2 " + local + " " + player + " ";
        string choices = "";
        for(int i=0;i<3;i++) {
            string label = new[]{"Crusader","Templar","TemplarBoss"}[i];
            choices += " mno_qolt_claim"+i+"  2 "+space+"30 2 "+local+" 10  Give_"+label+"_equipment  11 ";
            for(int j=0;j<10;j++)
                choices += "1530 3 "+player+" "+((4L<<56)+starts[i]+j)+" 0 ";
            choices += "2060 1 "+qolMenuTag+"  . ";
        }
        choices += " mno_qolt_space  2 "+space+"2147483678 2 "+local+" 10  Order_equipment_needs_10_empty_inventory_slots.  1 2040 0  . ";

        // Match only the three registered ranges. Include Pendor's saved CKO copies.
        const long size=17L<<56, slot=size+1, item=size+2, modifier=size+3;
        var ops=new List<string>();
        foreach(int troop in new[]{347,1166,404,1167}) {
            long t=(5L<<56)+troop;
            int dest=starts[troop==347 || troop==1166 ? 1 : 0];
            ops.Add("1540 2 "+size+" "+t);
            ops.Add("6 3 "+slot+" 0 "+size);
            ops.Add("1541 3 "+item+" "+t+" "+slot);
            foreach(int src in starts.Where(x=>x!=dest)) {
                ops.Add("4 0");
                ops.Add("30 2 "+item+" "+src);
                ops.Add("2147483678 2 "+item+" "+(src+10));
                ops.Add("1542 3 "+modifier+" "+t+" "+slot);
                ops.Add("2105 2 "+item+" "+(dest-src));
                ops.Add("1543 3 "+t+" "+slot+" "+item);
                ops.Add("1544 3 "+t+" "+slot+" "+modifier);
                ops.Add("3 0");
            }
            ops.Add("3 0");
        }
        ops.Add("2060 1 "+qolMenuTag);
        return choices+" mno_qolt_ranks  0  Apply_order_colors_(Knights:_Templar,_Sergeants:_Crusader)  "+
            ops.Count+" "+string.Join(" ",ops)+"  . ";
    }

    static void Check(bool ok, string part) {
        if (!ok) throw new IOException("Unrecognized or changed Pendor " + part + ". No Templar overwrite allowed.");
    }

    static Dictionary<string, byte[]> Assets(string dir, string commands, int scheme) {
        string prefix = new[]{"qolt","qolk","qolb"}[scheme];
        var input = new Dictionary<string, byte[]>();
        var output = new Dictionary<string, byte[]>();
        using (var brf = new MemoryStream()) using (var w = new BinaryWriter(brf)) {
            foreach (string line in commands.Split(new[] { '\n' }, StringSplitOptions.RemoveEmptyEntries)) {
                string[] a = line.Split(' ');
                switch (a[0]) {
                case "source":
                    byte[] data = File.ReadAllBytes(Path.Combine(dir, a[1]));
                    Check(Hash(data) == a[2], a[1]);
                    input.Add(a[1], data);
                    break;
                case "hex":
                    // Only generated BRF names use this reserved four-byte prefix.
                    a[1] = a[1].Replace("716f6c745f", BitConverter.ToString(Bytes.GetBytes(prefix+"_")).Replace("-",""));
                    for (int i = 0; i < a[1].Length; i += 2) w.Write(Convert.ToByte(a[1].Substring(i, 2), 16));
                    break;
                case "copy":
                    int start = int.Parse(a[2]), length = int.Parse(a[3]);
                    if (a[4] == "1") w.Write(input[a[1]], start, length);
                    else {
                        float scale = float.Parse(a[4], System.Globalization.CultureInfo.InvariantCulture);
                        for (int i = start; i < start + length; i += 4) w.Write(BitConverter.ToSingle(input[a[1]], i) * scale);
                    }
                    break;
                case "metal":
                    int offset=int.Parse(a[2]), count=int.Parse(a[3]), stride=int.Parse(a[4]);
                    byte[] vertices=new byte[count*stride];
                    Array.Copy(input[a[1]],offset,vertices,0,vertices.Length);
                    if(scheme!=0) for(int j=0;j<vertices.Length;j+=stride)
                        for(int channel=4;channel<=6;channel++)
                            vertices[j+channel]=(byte)(vertices[j+channel]*3/10);
                    w.Write(vertices);
                    break;
                case "paint":
                    output.Add("Textures/"+prefix+"_" + a[1] + ".dds", Heraldry.Paint(scheme,a[1], input[a[2]]));
                    break;
                default: throw new IOException("Invalid Templar recipe");
                }
            }
            output.Add("Resource/"+prefix+"_order.brf", brf.ToArray());
        }
        return output;
    }

    // Register the save-compatible Templar item tail and BRF/DDS assets once.
    // Camp submenu visibility is managed centrally by SyncQolMenu.
    // Tolerates trailing Personal Hunting Rifle lines in module.ini and item_kinds1.txt.
    static void SetOrder(string folder, bool enabled) {
        if (!enabled) return; // Save-compatible: keep registered items/assets; SyncQolMenu hides the menu entries.
        string menu = Menu(folder), dir = Path.GetDirectoryName(menu);
        string ini = Path.Combine(dir, "module.ini"), items = Path.Combine(dir, "item_kinds1.txt");
        if (!File.Exists(ini) || !File.Exists(items)) throw new IOException("Pendor Enhanced files not found.");

        string[] recipe = Recipe().Split(new[] { "\nitems\n" }, StringSplitOptions.None);
        string tail = recipe[1].Replace("\n", "\r\n");

        // Validate module.ini while tolerating an optional trailing rifle resource line or extra blank lines.
        string oldIni = Bytes.GetString(File.ReadAllBytes(ini));
        bool hadRifleIni = oldIni.Contains(RifleResLine);
        string loads = Load + Load.Replace("qolt","qolk") + Load.Replace("qolt","qolb");
        string config = oldIni.Replace(SaberLoad,"").Replace(BonkLoad,"").Replace(Load,"").Replace(Load.Replace("qolt","qolk"),"").Replace(Load.Replace("qolt","qolb"),"")
                              .Replace("\r\n"+RifleResLine+"\r\n","").TrimEnd('\r','\n');
        Check(Hash(Bytes.GetBytes(config)) == IniHash, "module.ini");

        string oldItems = Bytes.GetString(File.ReadAllBytes(items));
        string banner = tail.Split('\n').Single(l => l.StartsWith(" itm_qolt_banner ", StringComparison.Ordinal)) + "\n";
        string migrated = oldItems.Replace(LegacyBanner, banner);
        var ids = EquipmentIds(migrated);
        string white = tail.Replace(" Templar_", " Crusader_");
        string variants = "";
        foreach(string code in new[]{"k","b"}) {
            string block = tail.Replace("  qolt_", "  qol"+code+"_");
            if(code=="b") block=block.Replace(" Templar_", " TemplarBoss_");
            variants += System.Text.RegularExpressions.Regex.Replace(block, @" itm_qolt_(\w+) ", " itm_qolt_$1_"+code+" ");
        }
        // Earlier rifle builds trimmed the blank separator after the last order row.
        string oldBlock=tail.TrimEnd('\r','\n')+"\r\n", current=white.TrimEnd('\r','\n')+"\r\n";
        if(ids.Contains("itm_qolt_great_helm")) {
            migrated=migrated.Replace(oldBlock,current).Replace(banner,banner.Replace(" Templar_", " Crusader_"));
            Check(migrated.Contains(current),"Crusader items");
        } else migrated+=white;
        if(ids.Contains("itm_qolt_great_helm_k")) {
            Check(migrated.Contains(variants.TrimEnd('\r','\n')+"\r\n"),"order colors");
        } else migrated+=variants;
        int total=migrated.Split('\n').Count(l=>l.StartsWith(" itm_",StringComparison.Ordinal));
        migrated=migrated.Replace("version 3\r\n"+ids.Count+"\r\n","version 3\r\n"+total+"\r\n");
        Check(EquipmentIds(migrated).Count(id=>id.StartsWith("itm_qolt_",StringComparison.Ordinal))==30,"order count");

        var assets = Enumerable.Range(0,3).SelectMany(i=>Assets(dir,recipe[0],i)).ToDictionary(x=>x.Key,x=>x.Value);
        foreach (var pair in assets) {
            string file = Path.Combine(dir, pair.Key);
            if (File.Exists(file)) Check(File.ReadAllBytes(file).SequenceEqual(pair.Value), pair.Key);
        }
        foreach (var pair in assets) {
            string file = Path.Combine(dir, pair.Key);
            if (!File.Exists(file)) {
                string tmp = file + "." + Guid.NewGuid().ToString("N") + ".tmp";
                try {
                    File.WriteAllBytes(tmp, pair.Value);
                    Check(File.ReadAllBytes(tmp).SequenceEqual(pair.Value), pair.Key);
                    File.Move(tmp, file);
                } finally { if (File.Exists(tmp)) File.Delete(tmp); }
            }
        }
        if (!oldIni.Contains(loads)) {
            string nextIni = config + loads + (oldIni.Contains(SaberLoad) ? SaberLoad : "") + (oldIni.Contains(BonkLoad) ? BonkLoad : "") + (hadRifleIni ? "\r\n" + RifleResLine + "\r\n" : "");
            ReplaceModule(ini, Bytes.GetBytes(oldIni), Bytes.GetBytes(nextIni));
        }
        if (migrated != oldItems) ReplaceModule(items, Bytes.GetBytes(oldItems), Bytes.GetBytes(migrated));
    }
}
