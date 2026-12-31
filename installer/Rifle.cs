using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.IO.Compression;
using System.Reflection;
using System.Text;

static partial class Package {
    public const int Rifle = 8192;
    const string RifleItemId = "itm_personal_hunting_rifle";
    const string AmmoItemId = "itm_personal_rifle_cartridges";
    const string RifleResLine = "load_mod_resource = warband_qol_rifle";

    static readonly string[] RifleSoundFiles = {
        "qol_rifle_shot.wav", "qol_rifle_empty.wav", "qol_rifle_mag_out.wav",
        "qol_rifle_mag_in.wav", "qol_rifle_reload_done.wav", "qol_rifle_casing.wav"
    };
    static readonly string[] RifleSoundIds = {
        "snd_qol_rifle_shot", "snd_qol_rifle_empty", "snd_qol_rifle_mag_out",
        "snd_qol_rifle_mag_in", "snd_qol_rifle_reload_done", "snd_qol_rifle_casing"
    };
    static readonly int[] RifleSoundFlags = { 3232, 2720, 2720, 2976, 2976, 2208 };
    static readonly string[] RiflePsysIds = { "psys_qol_rifle_flash", "psys_qol_rifle_smoke", "psys_qol_rifle_casing" };

    static string PendorDir(string folder) {
        return Path.Combine(folder, "Modules", "Pendor Enhanced");
    }

    static bool RifleSupported(string folder) {
        string d = PendorDir(folder);
        string[] req = { "module.ini", "item_kinds1.txt", "menus.txt", "sounds.txt", "particle_systems.txt" };
        return req.All(f => File.Exists(Path.Combine(d, f)));
    }

    static void WriteModFile(string path, string content) {
        byte[] before = File.ReadAllBytes(path);
        byte[] after = Bytes.GetBytes(content);
        if (!before.SequenceEqual(after)) ReplaceModule(path, before, after);
    }

    static string[] SplitLines(string path) {
        return Bytes.GetString(File.ReadAllBytes(path)).Replace("\r\n", "\n").TrimEnd('\n').Split('\n');
    }

    static void ExtractRifleAssets(string modDir) {
        using (var raw = Assembly.GetExecutingAssembly().GetManifestResourceStream("rifle.assets"))
        using (var def = new DeflateStream(raw, CompressionMode.Decompress))
        using (var ms = new MemoryStream()) {
            def.CopyTo(ms);
            ms.Position = 0;
            using (var br = new BinaryReader(ms)) {
                int count = br.ReadInt32();
                for (int i = 0; i < count; i++) {
                    int plen = br.ReadInt32();
                    string rel = Encoding.UTF8.GetString(br.ReadBytes(plen)).Replace('/', Path.DirectorySeparatorChar);
                    int dlen = br.ReadInt32();
                    byte[] data = br.ReadBytes(dlen);
                    string dst = Path.Combine(modDir, rel);
                    Directory.CreateDirectory(Path.GetDirectoryName(dst));
                    if (!File.Exists(dst) || !File.ReadAllBytes(dst).SequenceEqual(data)) {
                        string tmp = dst + "." + Guid.NewGuid().ToString("N") + ".tmp";
                        try {
                            File.WriteAllBytes(tmp, data);
                            if (File.Exists(dst)) File.Replace(tmp, dst, null);
                            else File.Move(tmp, dst);
                        } finally { if (File.Exists(tmp)) File.Delete(tmp); }
                    }
                }
            }
        }
    }

    static void RemoveRifleAssets(string modDir) {
        var rels = new List<string> {
            Path.Combine("Resource", "warband_qol_rifle.brf"),
            Path.Combine("Textures", "qol_hunting_rifle_diff.dds"),
            Path.Combine("Textures", "qol_hunting_rifle_n.dds"),
            Path.Combine("Textures", "qol_hunting_rifle_s.dds")
        };
        foreach (var s in RifleSoundFiles) rels.Add(Path.Combine("Sounds", s));
        foreach (var r in rels) {
            string p = Path.Combine(modDir, r);
            if (File.Exists(p)) File.Delete(p);
        }
    }

    static void PatchRifleIni(string modDir, bool enable) {
        string p = Path.Combine(modDir, "module.ini");
        var lines = SplitLines(p).ToList();
        bool has = lines.Any(l => l.Trim() == RifleResLine);
        if (enable && !has) {
            if (lines.Count > 0 && lines[lines.Count - 1].Trim() != "") lines.Add("");
            lines.Add(RifleResLine);
        } else if (!enable && has) {
            lines = lines.Where(l => l.Trim() != RifleResLine).ToList();
            while (lines.Count > 0 && lines[lines.Count - 1] == "")
                lines.RemoveAt(lines.Count - 1);
        } else return;
        WriteModFile(p, String.Join("\r\n", lines) + "\r\n");
    }

    static Dictionary<string, int> PatchRifleSounds(string modDir, bool enable) {
        string p = Path.Combine(modDir, "sounds.txt");
        var lines = SplitLines(p);
        int nSamp = int.Parse(lines[1].Trim());
        var samples = lines.Skip(2).Take(nSamp).ToList();
        int nSnd = int.Parse(lines[2 + nSamp].Trim());
        var sounds = lines.Skip(3 + nSamp).Take(nSnd).ToList();
        var tail = lines.Skip(3 + nSamp + nSnd).ToList();
        var map = new Dictionary<string, int>();
        for (int i = 0; i < sounds.Count; i++) {
            string tok = sounds[i].Trim().Split(' ')[0];
            if (RifleSoundIds.Contains(tok)) map[tok] = i;
        }
        if (enable) {
            var sNames = samples.Select(s => s.Trim().Split(' ')[0]).ToList();
            for (int k = 0; k < RifleSoundIds.Length; k++) {
                int sidx = sNames.IndexOf(RifleSoundFiles[k]);
                if (sidx < 0) {
                    sidx = samples.Count;
                    samples.Add(" " + RifleSoundFiles[k] + " " + RifleSoundFlags[k]);
                    sNames.Add(RifleSoundFiles[k]);
                } else {
                    samples[sidx] = " " + RifleSoundFiles[k] + " " + RifleSoundFlags[k];
                }
                if (!map.ContainsKey(RifleSoundIds[k])) {
                    map[RifleSoundIds[k]] = sounds.Count;
                    sounds.Add(RifleSoundIds[k] + " " + RifleSoundFlags[k] + " 1 " + sidx + " 0 ");
                } else {
                    sounds[map[RifleSoundIds[k]]] = RifleSoundIds[k] + " " + RifleSoundFlags[k] + " 1 " + sidx + " 0 ";
                }
            }
        } else {
            if (map.Count == 0) return map;
            // Only trim from the tail so other sounds (e.g. Spartan Kick) never shift indices.
            while (sounds.Count > 0 && RifleSoundIds.Contains(sounds[sounds.Count - 1].Trim().Split(' ')[0]))
                sounds.RemoveAt(sounds.Count - 1);
            while (samples.Count > 0 && RifleSoundFiles.Contains(samples[samples.Count - 1].Trim().Split(' ')[0]))
                samples.RemoveAt(samples.Count - 1);
            map.Clear();
        }
        var outL = new List<string> { lines[0], samples.Count.ToString() };
        outL.AddRange(samples);
        outL.Add(sounds.Count.ToString());
        outL.AddRange(sounds);
        outL.AddRange(tail);
        WriteModFile(p, String.Join("\r\n", outL) + "\r\n");
        return map;
    }

    static Dictionary<string, int> PatchRifleParticles(string modDir, bool enable) {
        string p = Path.Combine(modDir, "particle_systems.txt");
        var lines = SplitLines(p);
        var blocks = new List<List<string>>();
        List<string> cur = null;
        foreach (var l in lines.Skip(2)) {
            if (l.StartsWith("psys_")) { if (cur != null) blocks.Add(cur); cur = new List<string> { l }; }
            else if (cur != null) cur.Add(l);
        }
        if (cur != null) blocks.Add(cur);
        var map = new Dictionary<string, int>();
        for (int i = 0; i < blocks.Count; i++) {
            string id = blocks[i][0].Split(' ')[0];
            if (RiflePsysIds.Contains(id)) map[id] = i;
        }
        if (enable) {
            if (map.Count == RiflePsysIds.Length) return map;
            string[][] defs = {
                new[] { "psys_qol_rifle_flash 530 prt_mesh_fire_2  12 0.060000 0.200000 0.000000 10.000000 0.000000 ", "0.000000 0.950000   1.000000 0.000000", "0.000000 1.000000   1.000000 0.900000", "0.000000 0.850000   1.000000 0.550000", "0.000000 0.450000   1.000000 0.150000", "0.000000 0.220000   1.000000 0.420000", "0.020000 0.020000 0.020000   0.000000 1.800000 0.000000   0.400000 ", "40.000000 0.000000 " },
                new[] { "psys_qol_rifle_smoke 512 prtcl_dust_a  22 0.750000 0.550000 -0.150000 30.000000 1.200000 ", "0.000000 0.280000   1.000000 0.000000", "0.000000 0.850000   1.000000 0.780000", "0.000000 0.850000   1.000000 0.780000", "0.000000 0.820000   1.000000 0.760000", "0.000000 0.100000   1.000000 0.360000", "0.030000 0.030000 0.030000   0.000000 1.100000 0.250000   0.600000 ", "15.000000 0.000000 " },
                new[] { "psys_qol_rifle_casing 256 qol_rifle_casing  1 1.800000 0.080000 1.600000 0.000000 0.000000 ", "0.000000 1.000000   0.920000 1.000000", "0.000000 1.000000   1.000000 1.000000", "0.000000 1.000000   1.000000 1.000000", "0.000000 1.000000   1.000000 1.000000", "0.000000 1.000000   1.000000 1.000000", "0.010000 0.010000 0.010000   -0.900000 -0.250000 2.300000   0.350000 ", "320.000000 0.000000 " }
            };
            foreach (var d in defs) {
                string id = d[0].Split(' ')[0];
                if (!map.ContainsKey(id)) { map[id] = blocks.Count; blocks.Add(d.ToList()); }
            }
        } else {
            if (map.Count == 0) return map;
            while (blocks.Count > 0 && RiflePsysIds.Contains(blocks[blocks.Count - 1][0].Split(' ')[0]))
                blocks.RemoveAt(blocks.Count - 1);
            map.Clear();
        }
        var outL = new List<string> { lines[0], blocks.Count.ToString() };
        foreach (var b in blocks) outL.AddRange(b);
        WriteModFile(p, String.Join("\r\n", outL) + "\r\n");
        return map;
    }

    static void FindRifleItemIndices(string modDir, out int rifleIdx, out int ammoIdx) {
        string p = Path.Combine(modDir, "item_kinds1.txt");
        rifleIdx = -1;
        ammoIdx = -1;
        if (!File.Exists(p)) return;
        int idx = 0;
        foreach (var l in SplitLines(p).Skip(2)) {
            if (l.StartsWith(" itm_")) {
                string id = l.Trim().Split(' ')[0];
                if (id == RifleItemId) rifleIdx = idx;
                else if (id == AmmoItemId) ammoIdx = idx;
                idx++;
            }
        }
    }

    static void PatchRifleItems(string modDir, bool enable, bool saveCompatible, Dictionary<string, int> snd, Dictionary<string, int> psys, out int rifleIdx, out int ammoIdx) {
        string p = Path.Combine(modDir, "item_kinds1.txt");
        string rawText = Bytes.GetString(File.ReadAllBytes(p)).Replace("\r\n", "\n");
        if (rawText.EndsWith("\n", StringComparison.Ordinal)) rawText = rawText.Substring(0, rawText.Length - 1);
        var lines = rawText.Split('\n');
        var blocks = new List<List<string>>();
        List<string> cur = null;
        foreach (var l in lines.Skip(2)) {
            if (l.StartsWith(" itm_")) { if (cur != null) blocks.Add(cur); cur = new List<string> { l }; }
            else if (cur != null) cur.Add(l);
        }
        if (cur != null) blocks.Add(cur);
        rifleIdx = blocks.FindIndex(b => b[0].Trim().Split(' ')[0] == RifleItemId);
        ammoIdx = blocks.FindIndex(b => b[0].Trim().Split(' ')[0] == AmmoItemId);
        if (enable) {
            long tagSnd = 1152921504606846976L, tagPsys = 1008806316530991104L;
            string trig = string.Format(
                "-51.000000  8 600 1 {0} 700 2 2 1 721 2 1 90 1969 3 {1} 1 12 1969 3 {2} 1 10 721 2 2 12 722 2 2 5 1969 3 {3} 2 1 ",
                tagSnd | (uint)snd["snd_qol_rifle_shot"],
                tagPsys | (uint)psys["psys_qol_rifle_flash"],
                tagPsys | (uint)psys["psys_qol_rifle_smoke"],
                tagPsys | (uint)psys["psys_qol_rifle_casing"]);
            var rBlk = new List<string> { " " + RifleItemId + " Personal_Hunting_Rifle Personal_Hunting_Rifle 2  qol_hunting_rifle 0  qol_hunting_rifle_inv 1152921504606846976  23068689 555393482752 1 0 3.600000 0 0 0 99 30 0 115 260 0 6 380 0", " 0", "1", trig, "" };
            var aBlk = new List<string> { " " + AmmoItemId + " Rifle_Cartridges Rifle_Cartridges 3  qol_rifle_cartridge 0  qol_rifle_bullet_fly 2305843009213693952  qol_rifle_cartridge 1152921504606846976  16810002 0 1 0 1.200000 0 0 0 0 0 0 0 0 5 120 286 0", " 0", "0", "" };
            if (rifleIdx >= 0) blocks[rifleIdx] = rBlk; else { rifleIdx = blocks.Count; blocks.Add(rBlk); }
            if (ammoIdx >= 0) blocks[ammoIdx] = aBlk; else { ammoIdx = blocks.Count; blocks.Add(aBlk); }
        } else if (saveCompatible) {
            if (rifleIdx < 0 && ammoIdx < 0) return;
            var rStub = new List<string> { " " + RifleItemId + " Personal_Hunting_Rifle_(Disabled) Personal_Hunting_Rifle_(Disabled) 1  invalid_item 0  0 0 1 0 0.000000 0 0 0 0 0 0 0 0 0 0 0 0", " 0", "0", "" };
            var aStub = new List<string> { " " + AmmoItemId + " Rifle_Cartridges_(Disabled) Rifle_Cartridges_(Disabled) 1  invalid_item 0  0 0 1 0 0.000000 0 0 0 0 0 0 0 0 0 0 0 0", " 0", "0", "" };
            if (rifleIdx >= 0) blocks[rifleIdx] = rStub;
            if (ammoIdx >= 0) blocks[ammoIdx] = aStub;
        } else {
            while (blocks.Count > 0 && (blocks[blocks.Count - 1][0].Trim().Split(' ')[0] == RifleItemId || blocks[blocks.Count - 1][0].Trim().Split(' ')[0] == AmmoItemId))
                blocks.RemoveAt(blocks.Count - 1);
            rifleIdx = ammoIdx = -1;
        }
        var outL = new List<string> { lines[0], blocks.Count.ToString() };
        foreach (var b in blocks) outL.AddRange(b);
        WriteModFile(p, String.Join("\r\n", outL) + "\r\n");
    }

    static string RifleMenuChoices(string modDir, long qolMenuTag) {
        int rifleIdx, ammoIdx;
        FindRifleItemIndices(modDir, out rifleIdx, out ammoIdx);
        if (rifleIdx < 0 || ammoIdx < 0) return "";
        long itmR = 288230376151711744L | (uint)rifleIdx;
        long itmA = 288230376151711744L | (uint)ammoIdx;
        const string trp = "360287970189639680", loc = "1224979098644774912";
        string claim = " mno_qol_rifle_claim  4 2147483798 1 " + itmR + " 2147483799 2 " + trp + " " + itmR +
            " 2167 2 " + loc + " " + trp + " 30 2 " + loc + " 2  Acquire_Personal_Hunting_Rifle  3 " +
            "1530 3 " + trp + " " + itmR + " 0 1530 3 " + trp + " " + itmA + " 0 2060 1 " + qolMenuTag + "  . ";
        string rem = " mno_qol_rifle_remove  4 1073741974 1 " + itmR + " 1073741975 2 " + trp + " " + itmR +
            " 1073741974 1 " + itmA + " 151 2 " + trp + " " + itmA + "  Safely_Remove_Personal_Hunting_Rifle  5 " +
            "1531 2 " + trp + " " + itmR + " 1531 2 " + trp + " " + itmR +
            " 1531 2 " + trp + " " + itmA + " 1531 2 " + trp + " " + itmA + " 2060 1 " + qolMenuTag + "  . ";
        return claim + rem;
    }

    static void SetRifle(string folder, bool enable, bool saveCompatible = true) {
        if (!RifleSupported(folder)) {
            if (enable) throw new IOException("Pendor Enhanced module files not found for Personal Hunting Rifle.");
            return;
        }
        string d = PendorDir(folder);
        if (enable) {
            ExtractRifleAssets(d);
            PatchRifleIni(d, true);
            var snd = PatchRifleSounds(d, true);
            var psys = PatchRifleParticles(d, true);
            int rIdx, aIdx;
            PatchRifleItems(d, true, saveCompatible, snd, psys, out rIdx, out aIdx);
        } else {
            int rIdx, aIdx;
            PatchRifleItems(d, false, saveCompatible, null, null, out rIdx, out aIdx);
            PatchRifleParticles(d, false);
            PatchRifleSounds(d, false);
            PatchRifleIni(d, false);
            RemoveRifleAssets(d);
        }
    }
}
