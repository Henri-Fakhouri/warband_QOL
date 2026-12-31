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

    static string Recipe() {
        using (var reader = new StreamReader(Assembly.GetExecutingAssembly().GetManifestResourceStream("order")))
            return reader.ReadToEnd();
    }

    static string TemplarMenuChoices(long qolMenuTag) {
        const long first = 288230376151711744L + 1651;
        const string player = "360287970189639680", local = "1224979098644774912";
        // One campaign-local marker on an appended item. Also check inventory
        // and equipped slots in case items came from another source.
        string guards = "2147484195 3 " + first + " 799 314159 ";
        string grant = "";
        for (long id = first; id < first + 10; id++) {
            guards += "2147483798 1 " + id + " 2147483799 2 " + player + " " + id + " ";
            grant += "1530 3 " + player + " " + id + " 0 ";
        }
        guards += "2167 2 " + local + " " + player + " ";
        return " mno_qolt_claim  23 " + guards + "30 2 " + local + " 10  Claim_Knight_Templar_Equipment  12 " +
            grant + "507 3 " + first + " 799 314159 2060 1 " + qolMenuTag + "  . " +
            " mno_qolt_space  23 " + guards + "2147483678 2 " + local + " 10  Templar_equipment_needs_10_empty_inventory_slots.  1 2040 0  . ";
    }

    static void Check(bool ok, string part) {
        if (!ok) throw new IOException("Unrecognized or changed Pendor " + part + ". No Templar overwrite allowed.");
    }

    static Dictionary<string, byte[]> Assets(string dir, string commands) {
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
                case "paint":
                    output.Add("Textures/qolt_" + a[1] + ".dds", Heraldry.Paint(a[1], input[a[2]]));
                    break;
                default: throw new IOException("Invalid Templar recipe");
                }
            }
            output.Add("Resource/qolt_order.brf", brf.ToArray());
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
        string withoutRifleIni = oldIni.Replace("\r\n" + RifleResLine + "\r\n", "\r\n").Replace(RifleResLine + "\r\n", "");
        while (withoutRifleIni.EndsWith("\r\n\r\n", StringComparison.Ordinal)) {
            string trimmed = withoutRifleIni.Substring(0, withoutRifleIni.Length - 2);
            if (trimmed.EndsWith(Load, StringComparison.Ordinal) || Hash(Bytes.GetBytes(trimmed)) == IniHash)
                withoutRifleIni = trimmed;
            else break;
        }
        bool hadOrderIni = withoutRifleIni.EndsWith(Load, StringComparison.Ordinal);
        string config = hadOrderIni ? withoutRifleIni.Substring(0, withoutRifleIni.Length - Load.Length) : withoutRifleIni;
        Check(Hash(Bytes.GetBytes(config)) == IniHash, "module.ini");

        // Validate item_kinds1.txt while tolerating trailing Personal Hunting Rifle items (1661..1662).
        string oldItems = Bytes.GetString(File.ReadAllBytes(items));
        string rifleTail = "";
        int rifleItems = 0;
        string baseItems = oldItems;
        int rPos = oldItems.IndexOf(" " + RifleItemId + " ", StringComparison.Ordinal);
        if (rPos >= 0) {
            rifleTail = oldItems.Substring(rPos);
            baseItems = oldItems.Substring(0, rPos);
            rifleItems = rifleTail.Contains(" " + AmmoItemId + " ") ? 2 : 1;
            int totalBefore = int.Parse(oldItems.Split('\n')[1].Trim());
            baseItems = baseItems.Replace("version 3\r\n" + totalBefore + "\r\n", "version 3\r\n" + (totalBefore - rifleItems) + "\r\n");
            if (!baseItems.EndsWith(tail, StringComparison.Ordinal) && (baseItems + "\r\n").EndsWith(tail, StringComparison.Ordinal))
                baseItems += "\r\n";
        }
        bool hadOrderItems = baseItems.EndsWith(tail, StringComparison.Ordinal);
        string clean = hadOrderItems
            ? baseItems.Substring(0, baseItems.Length - tail.Length).Replace("version 3\r\n1661\r\n", "version 3\r\n1651\r\n")
            : baseItems;
        Check(Hash(Bytes.GetBytes(clean)) == ItemHash, "items");

        var assets = Assets(dir, recipe[0]);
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
        if (!hadOrderIni) {
            string nextIni = config + Load + (hadRifleIni ? "\r\n" + RifleResLine + "\r\n" : "");
            ReplaceModule(ini, Bytes.GetBytes(oldIni), Bytes.GetBytes(nextIni));
        }
        if (!hadOrderItems) {
            int newTotal = 1661 + rifleItems;
            string nextItems = clean.Replace("version 3\r\n1651\r\n", "version 3\r\n" + newTotal + "\r\n") + tail + rifleTail;
            ReplaceModule(items, Bytes.GetBytes(oldItems), Bytes.GetBytes(nextItems));
        }
    }
}
