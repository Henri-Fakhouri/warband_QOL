using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.Text.RegularExpressions;

static partial class Package {
    const long TagMenu = 864691128455135232L; // 12 << 56

    // Synchronize the single "Warband QoL..." entry in menu_camp and the dedicated
    // menu_warband_qol submenu at the tail of Pendor Enhanced's menus.txt.
    // Automatically migrates and cleans up any legacy direct Templar or Rifle entries in menu_camp.
    static void SyncQolMenu(string folder, bool templarOn, bool rifleOn) {
        string file = Menu(folder);
        if (!File.Exists(file)) {
            if (templarOn || rifleOn) throw new IOException("Pendor Enhanced menus.txt not found.");
            return;
        }
        byte[] before = File.ReadAllBytes(file);
        string text = Bytes.GetString(before);
        bool crlf = text.Contains("\r\n");
        string nl = crlf ? "\r\n" : "\n";
        var lines = text.Split('\n').Select(l => l.TrimEnd('\r')).ToList();
        bool trailingNl = lines.Count > 0 && lines[lines.Count - 1] == "";
        if (trailingNl) lines.RemoveAt(lines.Count - 1);

        if (lines.Count < 4 || !lines[0].StartsWith("menusfile version 1", StringComparison.Ordinal)) {
            if (templarOn || rifleOn) throw new IOException("Unrecognized Pendor menus.txt header.");
            return;
        }

        string countPrefix = lines[1].StartsWith(" ", StringComparison.Ordinal) ? " " : "";
        int nMenus;
        if (!int.TryParse(lines[1].Trim(), out nMenus) || nMenus < 1) {
            if (templarOn || rifleOn) throw new IOException("Unrecognized Pendor menus.txt count.");
            return;
        }

        // Remove any existing menu_warband_qol at the tail
        int qolIdx = lines.FindIndex(l => l.StartsWith("menu_warband_qol ", StringComparison.Ordinal));
        if (qolIdx >= 0) {
            if (qolIdx + 1 >= lines.Count) throw new IOException("Corrupt menu_warband_qol block in menus.txt.");
            lines.RemoveRange(qolIdx, 2);
            nMenus--;
        }

        // Locate menu_camp and strip any legacy direct Templar/Rifle options or existing mno_qol_menu
        int k = lines.FindIndex(l => l.StartsWith("menu_camp ", StringComparison.Ordinal));
        if (k < 0 || k + 1 >= lines.Count || lines.Count(l => l.StartsWith("menu_camp ", StringComparison.Ordinal)) != 1) {
            if (templarOn || rifleOn) throw new IOException("menu_camp not found in Pendor menus.txt.");
            return;
        }

        int sp = lines[k].LastIndexOf(' ');
        int campCount = int.Parse(lines[k].Substring(sp + 1));
        string campChoices = lines[k + 1];
        foreach (var opt in new[] { "mno_qol_menu", "mno_qolt_claim", "mno_qolt_space", "mno_qol_rifle_claim", "mno_qol_rifle_remove" }) {
            var rx = new Regex(" " + opt + "  .*?  \\. ");
            int hits = rx.Matches(campChoices).Count;
            if (hits > 0) {
                campChoices = rx.Replace(campChoices, "");
                campCount -= hits;
            }
        }
        string cleanHeader = lines[k].Substring(0, sp + 1) + campCount;
        // Verify cleaned camp block matches stock Pendor Enhanced
        if (templarOn || rifleOn || qolIdx >= 0 || campChoices != lines[k + 1]) {
            Check(Hash(Bytes.GetBytes(cleanHeader + "\n" + campChoices)) == CampHash, "camp");
        } else {
            return;
        }

        if (templarOn || rifleOn) {
            int campMenuId = (k - 2) / 2;
            int qolMenuId = nMenus;
            long campTag = TagMenu + campMenuId;
            long qolTag = TagMenu + qolMenuId;

            var subChoices = new System.Text.StringBuilder();
            int subCount = 0;
            if (templarOn) {
                subChoices.Append(TemplarMenuChoices(qolTag));
                subCount += 2;
            }
            if (rifleOn) {
                string rChoices = RifleMenuChoices(Path.GetDirectoryName(file), qolTag);
                if (rChoices.Length == 0) throw new IOException("Personal Hunting Rifle items not registered.");
                subChoices.Append(rChoices);
                subCount += 2;
            }
            subChoices.Append(" mno_qol_back  0  Back_to_camp_menu.  1 2060 1 " + campTag + "  . ");
            subCount += 1;

            // Single clean entry in menu_camp -> jumps into menu_warband_qol
            string entry = " mno_qol_menu  0  Warband_QoL...  1 2060 1 " + qolTag + "  . ";
            lines[k] = lines[k].Substring(0, sp + 1) + (campCount + 1);
            lines[k + 1] = entry + campChoices;

            // Append menu_warband_qol at the tail with native camp background mesh
            lines.Add("menu_warband_qol 4096 Warband_QoL_-_Personal_Equipment_and_Cheats. none 1 2031 1 1441151880758558777 " + subCount);
            lines.Add(subChoices.ToString());
            nMenus++;
        } else {
            lines[k] = cleanHeader;
            lines[k + 1] = campChoices;
        }

        lines[1] = countPrefix + nMenus;
        string updated = String.Join(nl, lines) + (trailingNl ? nl : "");
        byte[] after = Bytes.GetBytes(updated);
        if (!before.SequenceEqual(after)) ReplaceModule(file, before, after);
    }
}
