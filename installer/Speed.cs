using System;
using System.IO;

static partial class Package {
    public const int SiegePrep = 64, TowerSpeed = 128, BookSpeed = 256, PrisonTower = 512;
    const string StockSiege = "4c30a3e48fae822733159d79c5e32093a1fdecb97d4de16babec780db1d42da8";
    const string FastSiege = "303aa8bf708b39d5baf36017b98abd7114c0aa963967d714a3c43da3539dec17";
    const string FastTower = "48b556b0064372eed254efdeecfce8874d856fbb6b49eba2970133ca74ee29a5";
    const string FastTowerReduced = "7fa6f18450d864d221c6945a714100dd10845626cbd36a4937415dab5d846332";
    const string StockReading = "2d2b121d6a7124fee940293f60532566843ca7a8b52163f5b8cce69aedd540bb";
    const string FastReading = "94ac2ae145faf598d9b0a3c09176196bc83cbc4745f6f817c1f159b3b94ac1c7";
    const string NoTowerEscape = "ca068c6f10991710b1ea2b94e9378ca6c7a84fc38b2b87c7b1a571ffb9a9009a";
    const string FastReadingNoTowerEscape = "41562a0f7891dd533d21fa150a975c3c2bbd6886d166b4a26fc523f915a9e18a";

    static int ScriptFlags(string digest) {
        if (digest == StockScripts) return 0;
        if (digest == ReducedScripts) return GarrisonPay;
        if (digest == FastTower) return TowerSpeed;
        if (digest == FastTowerReduced) return TowerSpeed | GarrisonPay;
        return -1;
    }

    static int SimpleTriggerFlags(string digest) {
        if (digest == StockReading) return 0;
        if (digest == FastReading) return BookSpeed;
        if (digest == NoTowerEscape) return PrisonTower;
        if (digest == FastReadingNoTowerEscape) return BookSpeed | PrisonTower;
        return -1;
    }

    static int SiegeStart(string[] lines) {
        int i = Array.FindIndex(lines, l => l.StartsWith("menu_construct_ladders ", StringComparison.Ordinal));
        return i >= 0 && i+3 < lines.Length ? i : -1;
    }

    // Only fingerprint the four relevant lines. Camp and settlement edits share menus.txt.
    static string SiegeHash(byte[] bytes) {
        string[] lines = Bytes.GetString(bytes).Replace("\r\n","\n").Split('\n');
        int i = SiegeStart(lines);
        return i < 0 ? "" : Hash(Bytes.GetBytes(String.Join("\n", lines, i, 4)));
    }

    static int SpeedState(string folder, ref int supported) {
        int state = 0;
        string menu = Menu(folder), path = Path.Combine(PendorDir(folder),"simple_triggers.txt");
        if (File.Exists(menu)) {
            string hash = SiegeHash(File.ReadAllBytes(menu));
            if (hash == StockSiege || hash == FastSiege) supported |= SiegePrep;
            if (hash == FastSiege) state |= SiegePrep;
        }
        if (File.Exists(path)) {
            int flags = SimpleTriggerFlags(Hash(File.ReadAllBytes(path)));
            if (flags >= 0) {
                supported |= BookSpeed | PrisonTower;
                state |= flags;
            }
        }
        return state;
    }

    static string SiegeText(string text, bool enable) {
        string[] lines = text.Split('\n');
        int start = SiegeStart(lines);
        for (int j=0; j<4; j++) {
            bool quote = j%2 == 0, ladders = j<2;
            int count = (quote ? 14 : 10) - (ladders ? 0 : 1);
            string prefix = quote ? " none " : "  ";
            string v = quote ? "72057594037927940" : "1224979098644774913";
            string last = ladders ? "2108 2 "+v+" 3 " : "2107 2 "+v+" 6 ";
            // Compute ceil(stock hours / 4) after Engineering, in the quote and confirmation.
            string fast = last+"2105 2 "+v+" 3 2108 2 "+v+" 4 ";
            string line = SwapEconomy(lines[start+j], prefix+count+" ", prefix+(count+2)+" ", enable);
            lines[start+j] = SwapEconomy(line, last, fast, enable);
        }
        return String.Join("\n",lines);
    }

    static string TowerText(string text, bool enable) {
        const string prefix = "cf_siege_move_belfry -1\r\n ";
        const string time = "1224979098644774920";
        const string crew = "2108 2 "+time+" 144115188075857036 ";
        // Scale the shared animation duration only in the staffed branch. Never issue
        // a zero-duration move, and preserve the original no-crew pause and waypoints.
        const string fast = crew+"2108 2 "+time+" 4 4 0 2147483678 2 "+time+" 1 2133 2 "+time+" 1 3 0 ";
        text = SwapEconomy(text, prefix+"69 ", prefix+"74 ", enable);
        return SwapEconomy(text, crew, fast, enable);
    }

    static string ReadingText(string text, bool enable) {
        const string start = "1.000000  ";
        const string guard = " 2147483685 0 32 2 144115188075856161 0 ";
        const string progress = "2105 2 1224979098644774914 ";
        const string save = "507 3 144115188075856161 2 1224979098644774914 ";
        text = SwapEconomy(text, start+"70"+guard, start+"71"+guard, enable);
        return SwapEconomy(text, progress+"7 "+save, progress+"28 2110 2 1224979098644774914 1000 "+save, enable);
    }

    static string PrisonTowerText(string text, bool enable) {
        // Set escape chance (:v1) to 0 whenever a town or castle has a Prisoner Tower (slot 275 == 1).
        const string playerBase = "2121 3 1224979098644774913 200 1224979098644774912 4 0 541 3 1224979098644774914 275 1 ";
        const string aiBase = "5 0 2133 2 1224979098644774913 30 4 0 541 3 1224979098644774914 275 1 ";
        const string zero = "2133 2 1224979098644774913 0 3 0";
        text = SwapEconomy(text, playerBase + "2108 2 1224979098644774913 2 3 0", playerBase + zero, enable);
        return SwapEconomy(text, aiBase + "2133 2 1224979098644774913 5 3 0", aiBase + zero, enable);
    }
}
