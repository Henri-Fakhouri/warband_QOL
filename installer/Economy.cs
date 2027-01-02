using System;
using System.IO;
using System.Collections.Generic;

static partial class Package {
    // Independent Pendor module settings. No new Tracker bits or save slots.
    public const int GarrisonPay = 16, MarketCash = 32;
    const string StockScripts = "c5cc44062f513811bf81bbb5bc68f1ab90044b8d0488c91e01bb9d757e2a88ca";
    const string ReducedScripts = "b0ff8f2fce7289484dff7f65305c3c7b7cf310d58c91bf956ec47cb28a2e8d2e";
    const string ReducedReport = "60a10c12770ab77be6aab1b3be7d7428dabaa96472889f6639728c0df62b42c3";
    const string StockMarkets = "f44996a7d6d0f5cd6cc9fa5e7fa57fb729f57f073db5a6cd7147c98dcb719d33";
    const string RichMarkets = "6abdfd58034bb51cb7402c6a7857fe55800bccd6f3be2a47659b26268e7b7365";

    static bool CampaignScripts(string file) {
        if (!File.Exists(file)) return false;
        string hash = Hash(File.ReadAllBytes(file));
        return hash == StockScripts || hash == ReducedScripts;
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
        if (File.Exists(scripts) && File.Exists(report)) {
            string s = Hash(File.ReadAllBytes(scripts)), r = ReportHash(File.ReadAllBytes(report));
            if (s == StockScripts && r == StockPresentationsHash) supported |= GarrisonPay;
            else if (s == ReducedScripts && r == ReducedReport) {
                supported |= GarrisonPay;
                state |= GarrisonPay;
            } else if (s == ReducedScripts || r == ReducedReport)
                throw new IOException("Garrison wages and budget report disagree. Restore the matching Pendor backups.");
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

    static void SetEconomy(string folder, int from, int to) {
        var rollback = new Stack<Action>();
        try {
            foreach (string name in new[]{"scripts.txt","presentations.txt","triggers.txt"}) {
                bool report = name == "presentations.txt", market = name == "triggers.txt";
                int bit = market ? MarketCash : GarrisonPay;
                if (((from ^ to) & bit) == 0) continue;
                bool enable = (to & bit) != 0;
                string file = Path.Combine(PendorDir(folder), name);
                byte[] before = File.ReadAllBytes(file);
                string stock = market ? StockMarkets : report ? StockPresentationsHash : StockScripts;
                string patched = market ? RichMarkets : report ? ReducedReport : ReducedScripts;
                if ((report ? ReportHash(before) : Hash(before)) != (enable ? stock : patched))
                    throw new IOException("Unexpected Pendor file: " + name);
                string text = Bytes.GetString(before);
                byte[] after = Bytes.GetBytes(market ? MarketText(text, enable) : WageText(text, report, enable));
                if ((report ? ReportHash(after) : Hash(after)) != (enable ? patched : stock))
                    throw new IOException("Economy verification failed for " + name);
                ReplaceModule(file, before, after);
                rollback.Push(delegate { ReplaceModule(file, after, before); });
            }
        } catch {
            while (rollback.Count > 0) rollback.Pop()();
            throw;
        }
    }
}
