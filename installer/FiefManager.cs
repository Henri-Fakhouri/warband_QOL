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

    static void SetFiefManager(string folder, bool enabled) {
        string file = PresentationsFile(folder);
        if (!File.Exists(file)) {
            if (!enabled) return;
            throw new IOException("Pendor Enhanced presentations.txt not found.");
        }
        byte[] before = File.ReadAllBytes(file);
        string text = Bytes.GetString(before);
        const string head61 = "presentationsfile version 1\r\n 61\r\n";
        const string head62 = "presentationsfile version 1\r\n 62\r\n";

        string clean = text;
        int marker = text.IndexOf(FiefPrsntHeader, StringComparison.Ordinal);
        if (marker >= 0) {
            if (!text.StartsWith(head62, StringComparison.Ordinal))
                throw new IOException("Unexpected presentations.txt header with Fief Manager entry.");
            clean = head61 + text.Substring(head62.Length, marker - head62.Length);
        }

        byte[] cleanBytes = Bytes.GetBytes(clean);
        if (Hash(cleanBytes) != StockPresentationsHash) {
            if (!enabled && marker < 0) return;
            throw new IOException("Unsupported Pendor Enhanced presentations.txt. Fief Manager cannot be applied safely.");
        }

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
