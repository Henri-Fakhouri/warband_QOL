using System;
using System.IO;
using System.Collections.Generic;

static partial class Package {
    // Independent Pendor module settings. No new Tracker bits or save slots.
    public const int GarrisonPay = 16, MarketCash = 32, NoTaxIneff = 1024;
    const string StockScripts = "c5cc44062f513811bf81bbb5bc68f1ab90044b8d0488c91e01bb9d757e2a88ca";
    const string ReducedScripts = "b0ff8f2fce7289484dff7f65305c3c7b7cf310d58c91bf956ec47cb28a2e8d2e";
    const string ReducedReport = "60a10c12770ab77be6aab1b3be7d7428dabaa96472889f6639728c0df62b42c3";
    const string NoTaxIneffReport = "41deccbc36e53f6f638bd1a8897f2f9386b5fd679333be33dea46bdc95d15b8e";
    const string ReducedNoTaxIneffReport = "b9ec54c517e00dda59b1833e55fb8a3a06aadb91b1f1cac44b9314a36fb9fd06";
    const string StockMarkets = "f44996a7d6d0f5cd6cc9fa5e7fa57fb729f57f073db5a6cd7147c98dcb719d33";
    const string RichMarkets = "6abdfd58034bb51cb7402c6a7857fe55800bccd6f3be2a47659b26268e7b7365";

    static int ReportFlags(string digest) {
        if (digest == StockPresentationsHash) return 0;
        if (digest == ReducedReport) return GarrisonPay;
        if (digest == NoTaxIneffReport) return NoTaxIneff;
        if (digest == ReducedNoTaxIneffReport) return GarrisonPay | NoTaxIneff;
        return -1;
    }

    static bool CampaignScripts(string file) {
        if (!File.Exists(file)) return false;
        string hash = Hash(File.ReadAllBytes(file));
        return ScriptFlags(hash) >= 0;
    }

    // Hash only the original presentations when the optional Fief Manager is present.
    static string ReportHash(byte[] bytes) {
        string text = Bytes.GetString(bytes);
        int marker = text.IndexOf(FiefPrsntHeader, StringComparison.Ordinal);
        if (marker < 0) return Hash(bytes);
        string prefix = text.Substring(0, marker).Replace("presentationsfile version 1\r\n 62\r\n", "presentationsfile version 1\r\n 61\r\n");
        return Hash(Bytes.GetBytes(prefix));
    }

    static int EconomyState(string folder, ref int supported) {
        string dir = PendorDir(folder), scripts = Path.Combine(dir, "scripts.txt");
        string report = PresentationsFile(folder), triggers = Path.Combine(dir, "triggers.txt");
        int state = 0;
        int flags = File.Exists(scripts) ? ScriptFlags(Hash(File.ReadAllBytes(scripts))) : -1;
        if (flags >= 0) {
            supported |= TowerSpeed;
            state |= flags & TowerSpeed;
        }
        if (File.Exists(report)) {
            int rFlags = ReportFlags(ReportHash(File.ReadAllBytes(report)));
            if (rFlags >= 0) {
                supported |= NoTaxIneff;
                state |= rFlags & NoTaxIneff;
            }
            if (File.Exists(scripts)) {
                bool reduced = flags >= 0 && (flags & GarrisonPay) != 0;
                bool reducedReport = rFlags >= 0 && (rFlags & GarrisonPay) != 0;
                if (flags >= 0 && rFlags >= 0 && !reduced && !reducedReport) supported |= GarrisonPay;
                else if (reduced && reducedReport) {
                    supported |= GarrisonPay;
                    state |= GarrisonPay;
                } else if (reduced || reducedReport)
                    throw new IOException("Garrison wages and budget report disagree. Restore the matching Pendor backups.");
            }
        }
        if (File.Exists(triggers)) {
            string hash = Hash(File.ReadAllBytes(triggers));
            if (hash == StockMarkets || hash == RichMarkets) supported |= MarketCash;
            if (hash == RichMarkets) state |= MarketCash;
        }
        return state;
    }

    static string SwapEconomy(string text, string stock, string edited, bool enable) {
        return enable ? text.Replace(stock, edited) : text.Replace(edited, stock);
    }

    // Only the player's garrison subtotal. Leave field armies and the spouse branch intact.
    static string WageText(string text, bool report, bool enable) {
        string prefix = report ? "prsnt_budget_report 0 243 2\r\n-60.000000  " : "calculate_player_faction_wage -1\r\n ";
        string local = report ? "1224979098644774972" : "1224979098644774913";
        string next = report ? "5 0 31 2 1224979098644774924 2 " : "2108 2 1224979098644774914 4 ";
        text = SwapEconomy(text, prefix + (report ? "661 " : "77 "), prefix + (report ? "662 " : "78 "), enable);
        string divide = "2108 2 " + local + " ";
        return SwapEconomy(text, divide + "2 " + next, "2107 2 " + local + " 3 " + divide + "20 " + next, enable);
    }

    static string MarketText(string text, bool enable) {
        // Add five operations per restock. Reuse the balance local as the gap to the
        // new floor. The daily gift is max(3x normal refill, gap), never 3x the balance.
        text = SwapEconomy(text, "24.000000  0  71 ", "24.000000  0  76 ", enable);
        text = SwapEconomy(text, "24.000000  0  88 ", "24.000000  0  113 ", enable);
        foreach (int floor in new[]{3500,4500,6000,8000}) {
            bool goods = floor == 3500;
            string cash = goods ? "1224979098644774924" : "1224979098644774914";
            string gift = goods ? "1224979098644774925" : "1224979098644774915";
            int lo = goods ? 2000 : floor == 4500 ? 400 : floor == 6000 ? 500 : 600;
            int hi = lo + (goods ? 1000 : 400);
            string test = "2147483678 2 " + cash + " ";
            string roll = " 2136 3 " + gift + " ";
            string original = test + floor + roll + lo + " " + hi + " ";
            string boosted = test + (3*floor) + roll + (3*lo) + " " + (3*hi) + " " +
                "2121 3 " + cash + " " + (3*floor) + " " + cash + " 4 0 2147483678 2 " + gift + " " + cash +
                " 2133 2 " + gift + " " + cash + " 3 0 ";
            text = SwapEconomy(text, original, boosted, enable);
        }
        foreach (int cap in new[]{15000,40000}) {
            string high = "32 2 1224979098644774914 ";
            text = SwapEconomy(text, high + cap + " ", high + (3*cap) + " ", enable);
        }
        return text;
    }

    static string TaxIneffText(string text, bool enable) {
        // Skip the tax inefficiency deduction and display block in prsnt_budget_report.
        const string v1 = "1224979098644774913", v4 = "1224979098644774916", v5 = "1224979098644774917", v56 = "1224979098644774968";
        const string stock = "4 0 32 2 " + v4 + " " + v1 + " 32 2 " + v5 + " 0 2121 3 " + v56 + " " + v4 + " " + v1 + " ";
        const string disabled = "4 0 32 2 " + v4 + " " + v1 + " 32 2 " + v5 + " " + v5 + " 2121 3 " + v56 + " " + v4 + " " + v1 + " ";
        return SwapEconomy(text, stock, disabled, enable);
    }

    static bool MatchesEdit(string name, byte[] bytes, int mask) {
        switch (name) {
            case "scripts.txt": return ScriptFlags(Hash(bytes)) == (mask & (TowerSpeed | GarrisonPay));
            case "presentations.txt": return ReportFlags(ReportHash(bytes)) == (mask & (GarrisonPay | NoTaxIneff));
            case "triggers.txt": return Hash(bytes) == ((mask & MarketCash) != 0 ? RichMarkets : StockMarkets);
            case "menus.txt": return SiegeHash(bytes) == ((mask & SiegePrep) != 0 ? FastSiege : StockSiege);
            case "simple_triggers.txt": return SimpleTriggerFlags(Hash(bytes)) == (mask & (BookSpeed | PrisonTower));
            default: throw new ArgumentException(name);
        }
    }

    static void SetCampaignFiles(string folder, int from, int to) {
        var rollback = new Stack<Action>();
        int changed = from ^ to;
        try {
            foreach (string name in new[]{"scripts.txt","presentations.txt","triggers.txt","menus.txt","simple_triggers.txt"}) {
                Func<string,string> render;
                if (name == "scripts.txt" && (changed & (TowerSpeed | GarrisonPay)) != 0) {
                    render = delegate(string s) {
                        if ((changed & GarrisonPay) != 0) s = WageText(s, false, (to & GarrisonPay) != 0);
                        if ((changed & TowerSpeed) != 0) s = TowerText(s, (to & TowerSpeed) != 0);
                        return s;
                    };
                } else if (name == "presentations.txt" && (changed & (GarrisonPay | NoTaxIneff)) != 0) {
                    render = delegate(string s) {
                        if ((changed & GarrisonPay) != 0) s = WageText(s, true, (to & GarrisonPay) != 0);
                        if ((changed & NoTaxIneff) != 0) s = TaxIneffText(s, (to & NoTaxIneff) != 0);
                        return s;
                    };
                } else if (name == "triggers.txt" && (changed & MarketCash) != 0)
                    render = s => MarketText(s, (to & MarketCash) != 0);
                else if (name == "menus.txt" && (changed & SiegePrep) != 0)
                    render = s => SiegeText(s, (to & SiegePrep) != 0);
                else if (name == "simple_triggers.txt" && (changed & (BookSpeed | PrisonTower)) != 0) {
                    render = delegate(string s) {
                        if ((changed & BookSpeed) != 0) s = ReadingText(s, (to & BookSpeed) != 0);
                        if ((changed & PrisonTower) != 0) s = PrisonTowerText(s, (to & PrisonTower) != 0);
                        return s;
                    };
                } else continue;
                string file = Path.Combine(PendorDir(folder), name);
                byte[] before = File.ReadAllBytes(file);
                if (!MatchesEdit(name, before, from)) throw new IOException("Unexpected Pendor file: " + name);
                byte[] after = Bytes.GetBytes(render(Bytes.GetString(before)));
                if (!MatchesEdit(name, after, to)) throw new IOException("Campaign verification failed for " + name);
                ReplaceModule(file, before, after);
                rollback.Push(delegate { ReplaceModule(file, after, before); });
            }
        } catch {
            while (rollback.Count > 0) rollback.Pop()();
            throw;
        }
    }
}
