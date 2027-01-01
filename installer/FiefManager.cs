using System;
using System.IO;
using System.Reflection;

static partial class Package {
    public const int FiefManager = 262144; // Bit 18
    const string StockPresentationsHash = "df8650ee660983c483a8155c362f86a192b469f0ef2b5247d87fa5228b707998";
    const string FiefPrsntHeader = "prsnt_qol_fief_manager ";

    static string LoadFiefPresentation() {
        using (var s = Assembly.GetExecutingAssembly().GetManifestResourceStream("fief_manager.prsnt"))
        using (var r = new StreamReader(s, Bytes))
            return r.ReadToEnd();
    }

    static string PresentationsFile(string folder) {
        return Path.Combine(folder, "Modules", Enhanced, "presentations.txt");
    }

    static void CheckFiefDependencies(string folder) {
        string dir = PendorDir(folder);
        string original;
        bool repairable;
        if (Hash(File.ReadAllBytes(Path.Combine(dir, "scripts.txt"))) !=
            "c5cc44062f513811bf81bbb5bc68f1ab90044b8d0488c91e01bb9d757e2a88ca")
            throw new IOException("Fief Manager requires compatible Pendor Enhanced scripts.txt.");
        if (Hash(File.ReadAllBytes(Path.Combine(dir, "simple_triggers.txt"))) !=
            "2d2b121d6a7124fee940293f60532566843ca7a8b52163f5b8cce69aedd540bb")
            throw new IOException("Unsupported Fief Manager construction triggers in simple_triggers.txt.");
        if (Construction(folder) < 0 ||
            Dialogue(File.ReadAllBytes(DialogFile(folder)), out original, out repairable) < 0)
            throw new IOException("Unsupported Pendor Enhanced construction menu or steward dialogue.");
    }

    static void SetFiefManager(string folder, bool enabled, bool validateOnly = false) {
        string file = PresentationsFile(folder);
        if (!File.Exists(file)) {
            if (!enabled) return;
            throw new IOException("Pendor Enhanced presentations.txt not found.");
        }
        if (enabled && validateOnly) CheckFiefDependencies(folder);
        byte[] before = File.ReadAllBytes(file);
        string text = Bytes.GetString(before);
        const string head61 = "presentationsfile version 1\r\n 61\r\n";
        const string head62 = "presentationsfile version 1\r\n 62\r\n";

        string clean = text;
        int marker = text.IndexOf(FiefPrsntHeader, StringComparison.Ordinal);
        if (marker >= 0) {
            if (!text.StartsWith(head62, StringComparison.Ordinal))
                throw new IOException("Unexpected presentations.txt header with Fief Manager entry.");
            string suffix = text.Substring(marker);
            // 8af682c and 9725c84 used earlier presentation blocks. Preserve any unknown edits.
            string sufHash = Hash(Bytes.GetBytes(suffix));
            if (suffix != LoadFiefPresentation() &&
                sufHash != "419c2f189eae1b32fa4b20ffacc10d2b964370cd4ba7ce2e0f6165c2835ab3d6" &&
                sufHash != "e2a9a03a252fcff87361ad5c65418122077dbe344b703c018956a3303e8ea7df")
                throw new IOException("Modified Fief Manager block in presentations.txt. Back up your edits and restore the original block first.");
            clean = head61 + text.Substring(head62.Length, marker - head62.Length);
        }

        byte[] cleanBytes = Bytes.GetBytes(clean);
        if (Hash(cleanBytes) != StockPresentationsHash) {
            if (!enabled && marker < 0) return;
            throw new IOException("Unsupported Pendor Enhanced presentations.txt. Fief Manager cannot be applied safely.");
        }

        if (validateOnly) return;
        byte[] after;
        if (enabled) {
            string block = LoadFiefPresentation();
            string updated = head62 + clean.Substring(head61.Length) + block;
            after = Bytes.GetBytes(updated);
        } else {
            after = cleanBytes;
        }

        if (after.Length == before.Length && Hash(after) == Hash(before)) return;
        ReplaceModule(file, before, after);
    }
}
