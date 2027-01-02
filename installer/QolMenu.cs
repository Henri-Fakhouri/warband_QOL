using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.Text.RegularExpressions;

static partial class Package {
    const long TagMenu = 864691128455135232L; // 12 << 56

    public const int MaxStats = 512, Sell = 16384, Volunteers = 32768;
    const string VillageHash = "e8a80cf828e6c23f13aa3b729135b7a568b57e9ad8e0eb1700d61ad6190ec93f";

    const string VillageRead = "521 3 1224979098644774913 144115188075856143 93 ";
    const string VillageLegacy = VillageRead + "2107 2 1224979098644774913 2 ";
    const string VillageBoost = VillageRead + "2107 2 1224979098644774913 4 ";

    // Max attributes (63), all 24 active skills (10), and all 7 proficiencies (699)
    // for the elder/steward of every player-owned village, castle, and town.
    static string MaxFiefOps(bool apply, long menu) {
        const long local = 1224979098644774912L, player = 360287970189639680L;
        const long pFirst = 648518346341351446L, pEnd = 648518346341351594L; // p_town_1 (22) .. p_village_90+1 (170)
        const long reg61 = 72057594037927997L, reg62 = 72057594037927998L;
        long center = local, trp = local + 1, idx = local + 2, cur = local + 3;
        long delta = local + 4, total = local + 5, pending = local + 6, needs = local + 7;
        int[][] skillRanges = { new[]{0,3}, new[]{7,18}, new[]{22,28}, new[]{33,37} };
        var ops = new List<string>();
        if (!apply) {
            ops.Add("2133 2 " + total + " 0");
            ops.Add("2133 2 " + pending + " 0");
        }
        ops.Add("6 3 " + center + " " + pFirst + " " + pEnd);
        ops.Add("541 3 " + center + " 7 " + player); // party_slot_eq(center, slot_town_lord, trp_player)
        ops.Add("521 3 " + trp + " " + center + " 293"); // slot_center_steward (town/castle steward & village elder)
        ops.Add("4 0");
        ops.Add("2147483680 2 " + trp + " 0"); // neg|gt(trp, 0) -> fallback to slot_town_elder (25)
        ops.Add("521 3 " + trp + " " + center + " 25");
        ops.Add("3 0");
        ops.Add("32 2 " + trp + " 0"); // gt(trp, 0)
        if (!apply) {
            ops.Add("2105 2 " + total + " 1");
            ops.Add("2133 2 " + needs + " 0");
            // Check attributes < 63
            ops.Add("6 3 " + idx + " 0 4");
            ops.Add("2172 3 " + cur + " " + trp + " " + idx);
            ops.Add("2147483678 2 " + cur + " 63"); // lt(cur, 63)
            ops.Add("2133 2 " + needs + " 1");
            ops.Add("3 0");
            // Check active skills < 10
            foreach (var r in skillRanges) {
                ops.Add("6 3 " + idx + " " + r[0] + " " + r[1]);
                ops.Add("2170 3 " + cur + " " + idx + " " + trp); // store_skill_level(dst, skill, troop)
                ops.Add("2147483678 2 " + cur + " 10");
                ops.Add("2133 2 " + needs + " 1");
                ops.Add("3 0");
            }
            // Check proficiencies < 699
            ops.Add("6 3 " + idx + " 0 7");
            ops.Add("2176 3 " + cur + " " + trp + " " + idx);
            ops.Add("2147483678 2 " + cur + " 699");
            ops.Add("2133 2 " + needs + " 1");
            ops.Add("3 0");
            ops.Add("4 0");
            ops.Add("32 2 " + needs + " 0");
            ops.Add("2105 2 " + pending + " 1");
            ops.Add("3 0");
        } else {
            // Raise attributes to 63 first
            ops.Add("6 3 " + idx + " 0 4");
            ops.Add("2172 3 " + cur + " " + trp + " " + idx);
            ops.Add("2121 3 " + delta + " 63 " + cur);
            ops.Add("32 2 " + delta + " 0");
            ops.Add("1520 3 " + trp + " " + idx + " " + delta);
            ops.Add("3 0");
            // Raise all 24 active skills to 10
            foreach (var r in skillRanges) {
                ops.Add("6 3 " + idx + " " + r[0] + " " + r[1]);
                ops.Add("2170 3 " + cur + " " + idx + " " + trp);
                ops.Add("2121 3 " + delta + " 10 " + cur);
                ops.Add("32 2 " + delta + " 0");
                ops.Add("1521 3 " + trp + " " + idx + " " + delta);
                ops.Add("3 0");
            }
            // Raise all 7 weapon proficiencies linearly to 699
            ops.Add("6 3 " + idx + " 0 7");
            ops.Add("2176 3 " + cur + " " + trp + " " + idx);
            ops.Add("2121 3 " + delta + " 699 " + cur);
            ops.Add("32 2 " + delta + " 0");
            ops.Add("1523 3 " + trp + " " + idx + " " + delta);
            ops.Add("3 0");
        }
        ops.Add("3 0"); // end center loop
        if (!apply) {
            ops.Add("32 2 " + pending + " 0");
            ops.Add("2133 2 " + reg61 + " " + total);
            ops.Add("2133 2 " + reg62 + " " + pending);
        } else {
            ops.Add("2060 1 " + menu);
        }
        return ops.Count + " " + String.Join(" ", ops);
    }

    // Set player relation (party slot 26) to 99 for every village, castle, and town
    // belonging to the player's faction ($players_kingdom = g[422]) or directly owned by the player.
    static string LoveFactionOps(bool apply, long menu) {
        const long local = 1224979098644774912L, player = 360287970189639680L;
        const long playersKingdom = 144115188075856294L; // g[422]
        const long pFirst = 648518346341351446L, pEnd = 648518346341351594L; // p_town_1 (22) .. p_village_90+1 (170)
        const long reg61 = 72057594037927997L, reg62 = 72057594037927998L;
        long center = local, match = local + 1, cfac = local + 2, rel = local + 3;
        long total = local + 4, pending = local + 5;
        var ops = new List<string>();
        if (!apply) {
            ops.Add("2133 2 " + total + " 0");
            ops.Add("2133 2 " + pending + " 0");
        }
        ops.Add("6 3 " + center + " " + pFirst + " " + pEnd);
        ops.Add("2133 2 " + match + " 0");
        ops.Add("4 0");
        ops.Add("541 3 " + center + " 7 " + player); // owned by player
        ops.Add("2133 2 " + match + " 1");
        ops.Add("3 0");
        ops.Add("4 0");
        ops.Add("32 2 " + playersKingdom + " 0"); // player belongs to a kingdom
        ops.Add("2204 2 " + cfac + " " + center); // store_faction_of_party
        ops.Add("31 2 " + cfac + " " + playersKingdom);
        ops.Add("2133 2 " + match + " 1");
        ops.Add("3 0");
        ops.Add("32 2 " + match + " 0");
        ops.Add("521 3 " + rel + " " + center + " 26"); // slot_center_player_relation
        if (!apply) {
            ops.Add("2105 2 " + total + " 1");
            ops.Add("4 0");
            ops.Add("2147483678 2 " + rel + " 99"); // lt(rel, 99)
            ops.Add("2105 2 " + pending + " 1");
            ops.Add("3 0");
        } else {
            ops.Add("2147483678 2 " + rel + " 99"); // never lower 100 -> 99
            ops.Add("501 3 " + center + " 26 99");
        }
        ops.Add("3 0");
        if (!apply) {
            ops.Add("32 2 " + pending + " 0");
            ops.Add("2133 2 " + reg61 + " " + total);
            ops.Add("2133 2 " + reg62 + " " + pending);
        } else {
            ops.Add("2060 1 " + menu);
        }
        return ops.Count + " " + String.Join(" ", ops);
    }

    public static bool NeedsQolMenuUpgrade(string folder, int mask, int menuState = 0) {
        string file = Menu(folder);
        if (!File.Exists(file)) return false;
        string text = File.ReadAllText(file, Bytes);
        if ((mask & Volunteers) != 0 && !text.Split('\n').Any(line =>
            line.StartsWith("menu_recruit_volunteers ", StringComparison.Ordinal) && line.Contains(VillageBoost))) return true;
        if ((mask & MaxStats) != 0 && !text.Contains(" mno_qol_max_fiefs ")) return true;
        if ((menuState & 2) != 0 && !text.Contains(" mno_qol_love_faction ")) return true;
        if (text.Contains(" mno_qol_rifle_remove ") || text.Contains(" mno_qol_saber_remove ") || text.Contains(" mno_qol_bonk_remove ")) return true;
        return false;
    }

    // Match the broker branch of Pendor's game_get_prisoner_price, without
    // changing the current conversation partner or touching a center's prisoners.
    static string PrisonerOps(bool sell, long menu) {
        const long local = 1224979098644774912L, party = 648518346341351424L;
        long total = local, stacks = local+1, index = local+2, troop = local+3;
        long quantity = local+4, price = local+5;
        var ops = new List<string>();
        ops.Add("2133 2 " + total + " 0");
        ops.Add("1651 2 " + stacks + " " + party);
        ops.Add("7 3 " + index + " 0 " + stacks);
        ops.Add("1656 3 " + troop + " " + party + " " + index);
        ops.Add("2147485155 1 " + troop); // neg|troop_is_hero
        ops.Add("1657 3 " + quantity + " " + party + " " + index);
        ops.Add("2171 2 " + price + " " + troop);
        ops.Add("2105 2 " + price + " 10");
        ops.Add("2107 2 " + price + " " + price);
        ops.Add("2108 2 " + price + " 6");
        ops.Add("2107 2 " + price + " 85");
        ops.Add("2108 2 " + price + " 100");
        ops.Add("2107 2 " + price + " " + quantity);
        ops.Add("2105 2 " + total + " " + price);
        if (sell) ops.Add("1616 3 " + party + " " + troop + " " + quantity);
        ops.Add("3 0");
        if (sell) {
            ops.Add("4 0");
            ops.Add("32 2 " + total + " 0");
            ops.Add("1 3 936748722493063628 360287970189639680 " + total);
            ops.Add("3 0");
            ops.Add("2060 1 " + menu);
        } else {
            ops.Add("32 2 " + total + " 0");
            ops.Add("2133 2 72057594037927996 " + total); // reg60
        }
        return ops.Count + " " + String.Join(" ", ops);
    }

    // Only double the player offer. Never write the village pool on preview or cancel.
    static bool VillageOffer(List<string> lines, bool enabled) {
        int i = lines.FindIndex(l => l.StartsWith("menu_recruit_volunteers ", StringComparison.Ordinal));
        const string buy = "  2 1 1 936748722493063621 ";
        const string expanded = "  3 501 3 144115188075856143 93 72057594037927941 1 1 936748722493063621 ";
        if (i < 0 || i+1 >= lines.Count) {
            if (enabled) throw new IOException("Missing village recruitment menu.");
            return false;
        }
        bool active = lines[i].Contains(VillageLegacy) || lines[i].Contains(VillageBoost) || lines[i+1].Contains(expanded);
        if (!enabled && !active) return false;
        string header = lines[i].Replace(VillageLegacy, VillageRead).Replace(VillageBoost, VillageRead).Replace(" none 32 ", " none 31 ");
        string choices = lines[i+1].Replace(expanded, buy);
        Check(Hash(Bytes.GetBytes(header + "\n" + choices)) == VillageHash && choices.Contains(buy), "village offer");
        lines[i] = enabled ? header.Replace(VillageRead, VillageBoost).Replace(" none 31 ", " none 32 ") : header;
        lines[i+1] = enabled ? choices.Replace(buy, expanded) : choices;
        return true;
    }

    // Synchronize the single "Warband QoL..." entry in menu_camp and the dedicated
    // menu_warband_qol submenu at the tail of Pendor Enhanced's menus.txt.
    // Automatically migrates and cleans up any legacy direct Templar or Rifle entries in menu_camp.
    static void SyncQolMenu(string folder, bool templarOn, bool rifleOn, int mask = 0) {
        int sup;
        bool loveOn = (MenuState(folder, out sup) & 2) != 0;
        bool sell = (mask & Sell) != 0, boost = (mask & Volunteers) != 0;
        bool saberOn = (mask & Saber) != 0, maxFiefs = (mask & MaxStats) != 0;
        bool submenu = templarOn || rifleOn || sell || saberOn || maxFiefs || loveOn;
        if (sell || boost) {
            string scripts = Path.Combine(PendorDir(folder), "scripts.txt");
            Check(CampaignScripts(scripts), "campaign scripts");
        }
        string file = Menu(folder);
        if (!File.Exists(file)) {
            if (submenu || boost) throw new IOException("Pendor Enhanced menus.txt not found.");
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
            if (submenu || boost) throw new IOException("Unrecognized Pendor menus.txt header.");
            return;
        }

        string countPrefix = lines[1].StartsWith(" ", StringComparison.Ordinal) ? " " : "";
        int nMenus;
        if (!int.TryParse(lines[1].Trim(), out nMenus) || nMenus < 1) {
            if (submenu || boost) throw new IOException("Unrecognized Pendor menus.txt count.");
            return;
        }

        bool villageEdited = VillageOffer(lines, boost);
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
            if (submenu || boost) throw new IOException("menu_camp not found in Pendor menus.txt.");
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
        if (submenu || villageEdited || qolIdx >= 0 || campChoices != lines[k + 1]) {
            Check(Hash(Bytes.GetBytes(cleanHeader + "\n" + campChoices)) == CampHash, "camp");
        } else {
            return;
        }

        if (submenu) {
            int campMenuId = (k - 2) / 2;
            int qolMenuId = nMenus;
            long campTag = TagMenu + campMenuId;
            long qolTag = TagMenu + qolMenuId;

            var subChoices = new System.Text.StringBuilder();
            int subCount = 0;
            if (sell) {
                subChoices.Append(" mno_qol_sell  " + PrisonerOps(false, qolTag) +
                    "  Sell_all_prisoners_({reg60}_denars,_heroes_excluded)  " + PrisonerOps(true, qolTag) + "  . ");
                subCount++;
            }
            if (maxFiefs) {
                subChoices.Append(" mno_qol_max_fiefs  " + MaxFiefOps(false, qolTag) +
                    "  Max_stats_for_all_my_villages_and_fiefs_({reg62}_of_{reg61})  " + MaxFiefOps(true, qolTag) + "  . ");
                subCount++;
            }
            if (loveOn) {
                subChoices.Append(" mno_qol_love_faction  " + LoveFactionOps(false, qolTag) +
                    "  Make_all_my_faction's_fiefs_love_you_({reg62}_of_{reg61})  " + LoveFactionOps(true, qolTag) + "  . ");
                subCount++;
            }
            if (templarOn) {
                subChoices.Append(TemplarMenuChoices(Path.GetDirectoryName(file),qolTag));
                subCount += 5;
            }
            if (rifleOn) {
                string rChoices = RifleMenuChoices(Path.GetDirectoryName(file), qolTag);
                if (rChoices.Length == 0) throw new IOException("Personal Hunting Rifle items not registered.");
                subChoices.Append(rChoices);
                subCount += 1;
            }
            if (saberOn) {
                subChoices.Append(SaberChoices(Path.GetDirectoryName(file),qolTag));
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
