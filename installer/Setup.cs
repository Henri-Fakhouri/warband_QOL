using System;
using System.IO;
using System.Drawing;
using System.Windows.Forms;
using System.Security.Cryptography;
using System.Reflection;
using System.Linq;

static partial class Package {
    public const string Stock = "mb_warband_wse2_x64.exe";
    public const string Output = "mb_warband_wse2_x64_QoL_Tracker.exe";
    public const string InputHash = "4cb88059839688ceac4f2b36c50825062d9b0ea148569510e5b1cca626b36a49";
    public const string OutputHash = "ef5accfdcd9285e52ab56f8d88734437aeb547ef31b9436671b2d7d693964c97";
    static string Hash(byte[] bytes) {
        using (var h = SHA256.Create())
            return BitConverter.ToString(h.ComputeHash(bytes)).Replace("-", "").ToLowerInvariant();
    }
    const string LegacyF7Hash = "f8a57156c7d7a0e56185743918ab9fc5d0f3001a62880a3721f2f63f2b37b582";
    const string LegacyCampaignHash = "831005d9efdbbf98c169b07e3532859883c43caac84b1de3e4f5744af6dee59a";
    const string Legacy14Hash = "2665853bb94351fe66739cd52c672af61b15068d629288b17554415372f222a2";
    const string LegacyHash = "c9c0b23ea3c14cfd5d85233b61c0d7cf5145e414974eecda761c078bb7e2e7ee";
    const string Legacy11Hash = "78af6b28cb1357e4878bed097102b67ee35f6a72e66845b8dc98dc96c1c9253c";
    const string Legacy12Hash = "690c5fc1d5c0979ccbf7d3f4e3602fd5713e53743f02e27ef9b95dc77967db5f";
    const string Legacy13Hash = "a27a57fee1d1170c8c7613aafbaf2aa5e362f790a63666c6570e806e909482ac";
    const string LegacyRifleHash = "7701188d4be5936042c13f9db16d712bd671e36608848f961ed237574b9c3265";
    public const int Defaults = 495, All = 65535, Tools = All & ~192;
    const int MaskOffset = 7571968 + 0xf00, Checksum = 416;
    const long CurrentSize = 7604736, Legacy13Size = 7596544, LegacySize = 7588352;

    public static bool Valid(int mask) {
        return mask >= 0 && mask <= All && (mask & Package.Tools) != 0 &&
            ((mask & 512) == 0 || (mask & 64) != 0) &&
            ((mask & 16) == 0 || (mask & 64) != 0 || (mask & 130) == 130) &&
            ((mask & 15) == 0 || (mask & 192) != 0);
    }

    static void Configure(byte[] image, int mask, int previous = 0) {
        // Bytes 0 and 2 hold active settings, 1 and 3 hold the previous selection.
        image[MaskOffset + 2] = (byte)(mask >> 8);
        image[MaskOffset + 3] = (byte)(previous >> 8);
        image[MaskOffset + 1] = (byte)previous;
        image[MaskOffset] = (byte)mask;
        // PE checksum is a folded 16-bit sum excluding its own field.
        ulong sum = 0;
        for (int i = 0; i < image.Length; i += 2)
            if (i != Checksum && i != Checksum + 2) sum += (uint)(image[i] | image[i + 1] << 8);
        while (sum > 65535) sum = (sum & 65535) + (sum >> 16);
        BitConverter.GetBytes((uint)sum + (uint)image.Length).CopyTo(image, Checksum);
    }

    public static int Installed(string path) { return ReadSelection(path, false); }
    public static int Previous(string path) { return ReadSelection(path, true); }

    static int ReadSelection(string path, bool history) {
        if (!File.Exists(path)) return -1;
        long len = new FileInfo(path).Length;
        if ((len == CurrentSize || len == Legacy13Size || len == LegacySize) &&
            (File.GetAttributes(path) & FileAttributes.ReparsePoint) == 0) {
            byte[] image = File.ReadAllBytes(path);
            int mask = image[MaskOffset] + 256 * image[MaskOffset + 2];
            int previous = image[MaskOffset + 1] + 256 * image[MaskOffset + 3];
            uint saved = BitConverter.ToUInt32(image, Checksum);
            Configure(image, mask, previous);
            if ((previous == 0 || Valid(previous)) && Valid(mask) && saved == BitConverter.ToUInt32(image, Checksum)) {
                if (len == CurrentSize) {
                    Configure(image, All);
                    string hash = Hash(image);
                    if (hash == OutputHash || hash == LegacyF7Hash || hash == LegacyCampaignHash) return history ? previous : mask;
                    if (mask <= 16383 && previous <= 16383) {
                        Configure(image, 16383);
                        if (Hash(image) == Legacy14Hash) return history ? previous : mask;
                    }
                } else if (len == Legacy13Size) {
                    if (mask <= 8191 && previous <= 8191) {
                        Configure(image, 8191);
                        if (Hash(image) == Legacy13Hash) return history ? previous : mask;
                    }
                    if (mask <= 2047 && previous <= 2047) {
                        Configure(image, 1023);
                        if (Hash(image) == LegacyRifleHash) {
                            // Map legacy Rifle bit 10 -> unified bit 13
                            int mapped = (mask & 1023) | ((mask & 1024) != 0 ? Rifle : 0);
                            int mappedPrev = (previous & 1023) | ((previous & 1024) != 0 ? Rifle : 0);
                            return history ? mappedPrev : mapped;
                        }
                    }
                } else {
                    if (mask <= 4095 && previous <= 4095) {
                        Configure(image, 4095);
                        if (Hash(image) == Legacy12Hash) return history ? previous : mask;
                    }
                    if (mask <= 2047 && previous <= 2047) {
                        Configure(image, 2047);
                        if (Hash(image) == Legacy11Hash) return history ? previous : mask;
                    }
                    if (mask <= 1023 && previous <= 1023) {
                        Configure(image, 1023);
                        if (Hash(image) == LegacyHash) return history ? previous : mask;
                    }
                }
            }
        }
        throw new IOException("Unrecognized tracker executable. Nothing overwritten or removed.");
    }

    static bool Ours(string path) { return Installed(path) >= 0; }

    public static byte[] Verify(string folder) {
        string path = Path.Combine(folder, Stock);
        if (!File.Exists(path)) throw new IOException("Choose the Warband folder containing " + Stock + ".");
        if (new FileInfo(path).Length != 7571968) throw new IOException("Unsupported WSE2 executable size. Use the original x64 1.1.5.9 build.");
        byte[] image = File.ReadAllBytes(path);
        if (Hash(image) != InputHash) throw new IOException("This WSE2 build does not match the supported x64 1.1.5.9 file. No changes made.");
        using (var r = new BinaryReader(Assembly.GetExecutingAssembly().GetManifestResourceStream("qol.delta"))) {
            Array.Resize(ref image, (int)CurrentSize);
            while (r.BaseStream.Position < r.BaseStream.Length) {
                int offset = r.ReadInt32(), n = r.ReadInt32();
                if (offset < 0 || n < 1 || n > 4096 || offset > image.Length - n) throw new InvalidDataException();
                var part = r.ReadBytes(n);
                if (part.Length != n) throw new EndOfStreamException();
                Buffer.BlockCopy(part, 0, image, offset, n);
            }
        }
        if (Hash(image) != OutputHash) throw new IOException("Installer integrity check failed.");
        return image;
    }

    public static bool NeedsUpgrade(string path) {
        if (!File.Exists(path)) return false;
        byte[] image = File.ReadAllBytes(path);
        if (image.Length != CurrentSize) return true;
        Configure(image, All);
        return Hash(image) != OutputHash;
    }

    public static void Install(string folder) {
        int prior = Installed(Path.Combine(folder, Output));
        Apply(folder, prior < 0 ? Defaults : prior);
    }

    public static void Apply(string folder, int mask) {
        if (!Valid(mask)) throw new IOException("Choose at least one feature and an available control.");
        byte[] image = Verify(folder);
        string dest = Path.Combine(folder, Output);
        int prior = Installed(dest);
        bool templarWasOn = prior >= 0 && (prior & Templar) != 0, templarOn = (mask & Templar) != 0;
        bool spartanWasOn = prior >= 0 && (prior & Spartan) != 0, spartanOn = (mask & Spartan) != 0;
        bool rifleWasOn = prior >= 0 && (prior & Rifle) != 0, rifleOn = (mask & Rifle) != 0;

        if (prior == mask && !NeedsUpgrade(dest)) {
            if (templarOn) SetOrder(folder, true);
            if (rifleOn) SetRifle(folder, true, true);
            if (spartanOn) SetSpartanSound(folder, true);
            if (templarOn || rifleOn || (mask & (Sell | Volunteers)) != 0) SyncQolMenu(folder, templarOn, rifleOn, mask);
            return;
        }

        // A verified template and the previous selection reproduce the prior game settings.
        int history = prior == mask ? Previous(dest) : Math.Max(0, prior);
        Configure(image, mask, history);
        string tmp = dest + "." + Guid.NewGuid().ToString("N") + ".tmp";
        bool made = false;
        try {
            using (var f = new FileStream(tmp, FileMode.CreateNew, FileAccess.Write, FileShare.None)) {
                made = true; f.Write(image, 0, image.Length); f.Flush(true);
            }
            if (Installed(tmp) != mask || Previous(tmp) != history)
                throw new IOException("Written file verification failed.");

            // Apply module assets in canonical order: Templar (1651..1660) -> Rifle (1661..1662) -> Spartan sound -> QolMenu
            if (templarOn || templarWasOn) SetOrder(folder, templarOn);
            try {
                if (rifleOn || rifleWasOn) SetRifle(folder, rifleOn, true);
                try {
                    if (spartanOn || spartanWasOn) SetSpartanSound(folder, spartanOn);
                    try {
                        if (templarOn || templarWasOn || rifleOn || rifleWasOn || ((mask | Math.Max(prior,0)) & (Sell | Volunteers)) != 0)
                            SyncQolMenu(folder, templarOn, rifleOn, mask);
                        if (prior < 0) File.Move(tmp, dest);
                        else {
                            if (Installed(dest) != prior) throw new IOException("Installation changed. Reopen setup.");
                            File.Replace(tmp, dest, null);
                        }
                    } catch {
                        if (prior != mask) SyncQolMenu(folder, templarWasOn, rifleWasOn, Math.Max(0, prior));
                        if (spartanWasOn != spartanOn) SetSpartanSound(folder, spartanWasOn);
                        throw;
                    }
                } catch {
                    if (rifleWasOn != rifleOn) SetRifle(folder, rifleWasOn, true);
                    throw;
                }
            } catch {
                if (templarWasOn != templarOn) SetOrder(folder, templarWasOn);
                throw;
            }
            made = false;
        } finally { if (made) File.Delete(tmp); }
    }

    // Keep this module edit separate from the engine mask and its undo history.
    const string Normal = "ddf1df0c8c31b37bcfd9dd13cf27aeeb5b956177ba2b129dabbf8df1a20be79e";
    const string Fast = "eb6c89935ad952efa994bb226202e908f1cec14b2b0284c47957fb93569b2632";
    static readonly System.Text.Encoding Bytes = System.Text.Encoding.GetEncoding(28591);

    static string Menu(string folder) {
        return Path.Combine(folder, "Modules", "Pendor Enhanced", "menus.txt");
    }

    static int Construction(byte[] data, out string[] lines, out int index) {
        lines = Bytes.GetString(data).Split('\n');
        index = Array.FindIndex(lines, l => l.StartsWith("menu_center_improve ", StringComparison.Ordinal));
        if (index < 0 || index + 1 >= lines.Length || lines.Count(l => l.StartsWith("menu_center_improve ", StringComparison.Ordinal)) != 1) return -1;
        string digest = Hash(Bytes.GetBytes(lines[index].TrimEnd('\r') + "\n" + lines[index + 1].TrimEnd('\r')));
        return digest == Normal ? 0 : digest == Fast ? 1 : -1;
    }

    public static int Construction(string folder) {
        string file = Menu(folder);
        if (!File.Exists(file) || !File.Exists(Path.Combine(Path.GetDirectoryName(file), "module.ini"))) return -1;
        string[] lines; int index;
        return Construction(File.ReadAllBytes(file), out lines, out index);
    }

    // Pendor Enhanced uses global 271 for the current center, slot 0 for
    // its type and slot 26 for player relation. Town and castle share a menu.
    static int RelationMenu(string[] lines, bool town, int target) {
        string name = town ? "town" : "village";
        int i = town ? 316 : 246;
        if (lines.Length <= i + 1 || !lines[i].StartsWith("menu_" + name + " ", StringComparison.Ordinal)) return -1;
        string original = town ? "9d2bc4de9a84ebb5121f0d65dc55a03046363a21ebb2693380f1a141a8d3ce26" :
                                 "8af1246b2008f4b4c1646b0362dd1926db2d061cb85e215384d6c604ccc1d76c";
        string option = "mno_qol_love_" + name + "  1 541 3 144115188075856143 0 " + (town ? "3" : "4") +
            "  CHEAT_:_Make_them_love_you  2 501 3 144115188075856143 26 99 2060 1 " +
            (town ? "864691128455135389" : "864691128455135354") + "  .  ";
        string leave = "mno_" + name + "_leave ";
        string header = lines[i].TrimEnd('\r'), choices = lines[i + 1];
        int state = choices.Contains(option + leave) ? 1 : 0;
        int n = town ? 28 : 13;
        if (!header.EndsWith(" " + (n + state), StringComparison.Ordinal)) return -1;
        string prefix = header.Substring(0, header.LastIndexOf(' ') + 1);
        string clean = choices.Replace(option + leave, leave);
        if (Hash(Bytes.GetBytes(prefix + n + "\n" + clean.TrimEnd('\r'))) != original) return -1;
        if (target >= 0 && target != state) {
            lines[i] = prefix + (n + target) + lines[i].Substring(header.Length);
            lines[i + 1] = target == 1 ? clean.Replace(leave, option + leave) : clean;
        }
        return state;
    }

    // Bits 0 and 1 are independent module edits, separate from the engine mask.
    static int MenuState(byte[] data, out int supported) {
        string[] lines; int i;
        int days = Construction(data, out lines, out i);
        int love = RelationMenu(lines, false, -1);
        if (RelationMenu(lines, true, -1) != love) love = -1;
        supported = (days >= 0 ? 1 : 0) | (love >= 0 ? 2 : 0);
        return (days == 1 ? 1 : 0) | (love == 1 ? 2 : 0);
    }

    public static int MenuState(string folder, out int supported) {
        supported = 0;
        string file = Menu(folder);
        if (!File.Exists(file) || !File.Exists(Path.Combine(Path.GetDirectoryName(file), "module.ini"))) return 0;
        return MenuState(File.ReadAllBytes(file), out supported);
    }

    static void SetMenus(string folder, int from, int to) {
        string file = Menu(folder);
        byte[] before = File.ReadAllBytes(file);
        int supported, i;
        if (MenuState(before, out supported) != from || (to & ~supported) != 0)
            throw new IOException("Pendor menus changed. Reopen setup.");
        string[] lines;
        Construction(before, out lines, out i);
        if (((from ^ to) & 1) != 0) {
            const string assignment = "2133 2 72057594037927942 ";
            string normal = assignment + "1224979098644774917 3", fast = assignment + "1 3";
            lines[i] = (to & 1) != 0 ? lines[i].Replace(normal, fast).Replace("{reg6}_days.", "{reg6}_day.")
                                     : lines[i].Replace(fast, normal).Replace("{reg6}_day.", "{reg6}_days.");
        }
        if (((from ^ to) & 2) != 0) {
            RelationMenu(lines, false, to >> 1);
            RelationMenu(lines, true, to >> 1);
        }
        byte[] after = Bytes.GetBytes(String.Join("\n", lines));
        int verified;
        if (MenuState(after, out verified) != to || verified != supported) throw new IOException("Menu verification failed.");
        ReplaceModule(file, before, after);
    }

    static void ReplaceModule(string file, byte[] before, byte[] after) {
        string tmp = file + "." + Guid.NewGuid().ToString("N") + ".tmp";
        string backup = file + ".qol-" + DateTime.UtcNow.ToString("yyyyMMdd-HHmmss-fffffff") + ".bak";
        try {
            File.WriteAllBytes(tmp, after);
            if (!File.ReadAllBytes(tmp).SequenceEqual(after) || !File.ReadAllBytes(file).SequenceEqual(before))
                throw new IOException("Pendor menus changed. Reopen setup.");
            File.Replace(tmp, file, backup);
        } finally { if (File.Exists(tmp)) File.Delete(tmp); }
    }

    static string DialogFile(string folder) {
        return Path.Combine(folder, "Modules", "Pendor Enhanced", "conversation.txt");
    }

    // Insert before any uncounted tail, preserving both known Pendor editions.
    // Never make the cheat the sole (implicitly selected) reply in a conversation.
    static string WithDialogue(string original, int count) {
        var lines = original.Split('\n');
        var entries = lines.Skip(2).Take(count).Select(l => l.Split(new[] { ' ' }, 5, StringSplitOptions.RemoveEmptyEntries));
        var added = new System.Text.StringBuilder();
        int n = 0;
        foreach (var group in entries.GroupBy(t => int.Parse(t[2]))) {
            int id = group.Key;
            if (id == 0) continue;
            var answers = group.Where(t => (int.Parse(t[1]) & 65536) != 0).ToArray();
            if (answers.Length < 2) continue;
            var exit = answers.FirstOrDefault(t => t[3] == "0" && t[1] == "69631");
            if (exit == null) exit = answers.FirstOrDefault(t => t[3] == "0" && (int.Parse(t[1]) & ~4095) == 65536);
            if (exit == null && id != 475) continue;
            if (group.Count() != answers.Length && id != 991) continue;
            string flags = exit == null ? "69631" : exit[1];
            int reply = 2000 + id;
            const string speaker = "1224979098644774912";
            string guard = "2200 1 " + speaker + " 32 2 " + speaker + " 0 1507 1 " + speaker;
            added.Append("dlga_qol_like_" + id + ":qol_reply_" + id + " " + flags + " " + id + " 3 " + guard +
                " CHEAT_:_Make_them_love_you " + reply + " 4 " + guard + " 500 3 " + speaker + " 22 99 NO_VOICEOVER\r\n");
            added.Append("dlga_qol_reply_" + id + ":qol_like_" + id + " 4095 " + reply +
                " 0 [Personal_relation_set_to_99.] " + id + " 7 2200 1 " + speaker +
                " 4 0 31 2 " + speaker + " 144115188075855892 1 2 936748722493063441 " + speaker +
                " 2133 2 144115188075855895 72057594037927936 1 1 936748722493063305 3 0 NO_VOICEOVER\r\n");
            n += 2;
        }
        lines[1] = (count + n) + "\r";
        lines[count + 2] = added.ToString() + lines[count + 2];
        return String.Join("\n", lines);
    }

    const string BrokenLine = "dlga_villages_up2:close_window 4095 1876 ";
    const string FixedLine = "dlga_villages_up2:close_window 4095  1885 ";
    const string BrokenHash = "779794f347ca5ad51f45ce7b735d0599912e88e55322022b3600fe5b35f0afbf";
    const string ManualHash = "f2790fa028c1c90a9f3fa129bbe7a7d54bf55522d12502870e590ed6c9ed5be2";

    static string RenderDialogue(string original, int state) {
        if ((state & 8) != 0) original = original.Replace("\r\n4303\r\n", "\r\n4308\r\n").Replace(BrokenLine, FixedLine);
        return (state & 4) == 0 ? original : WithDialogue(original, original.StartsWith("dialogsfile version 2\r\n4308\r\n", StringComparison.Ordinal) ? 4308 : 4303);
    }

    static int Dialogue(byte[] bytes, out string original, out bool repairable) {
        original = null; repairable = false;
        string text = Bytes.GetString(bytes);
        string[] lines = text.Split('\n');
        if (lines.Length < 4311 || lines[0] != "dialogsfile version 2\r") return -1;
        int count;
        if (!int.TryParse(lines[1], out count)) return -1;
        int baseCount = count - (lines.Length - 4311);
        if (baseCount != 4308 && baseCount != 4303) return -1;
        string[] clean = lines.Take(baseCount + 2).Concat(lines.Skip(count + 2)).ToArray();
        clean[1] = baseCount + "\r";
        original = String.Join("\n", clean);
        int state = count == baseCount ? 0 : 4;
        if (original.Contains(FixedLine)) {
            original = original.Replace("\r\n4308\r\n", "\r\n4303\r\n").Replace(FixedLine, BrokenLine);
            state |= 8;
        }
        string digest = Hash(Bytes.GetBytes(original));
        repairable = digest == BrokenHash;
        if (!repairable && digest != ManualHash) return -1;
        return text == RenderDialogue(original, state) ? state : -1;
    }

    public static int ModuleState(string folder, out int supported) {
        int state = MenuState(folder, out supported);
        string file = DialogFile(folder);
        if (!File.Exists(file)) return state;
        string original; bool repairable;
        int enabled = Dialogue(File.ReadAllBytes(file), out original, out repairable);
        if (enabled < 0) return state;
        if (repairable) supported |= 8;
        string scripts = Path.Combine(Path.GetDirectoryName(file), "scripts.txt");
        if ((enabled & 4) != 0 || (File.Exists(scripts) &&
            Hash(File.ReadAllBytes(scripts)) == "c5cc44062f513811bf81bbb5bc68f1ab90044b8d0488c91e01bb9d757e2a88ca")) supported |= 4;
        return state | enabled;
    }

    static void SetDialogue(string folder, int from, int to) {
        string file = DialogFile(folder), original; bool repairable;
        byte[] before = File.ReadAllBytes(file);
        if (Dialogue(before, out original, out repairable) != (from & 12)) throw new IOException("Dialogue changed. Reopen setup.");
        byte[] after = Bytes.GetBytes(RenderDialogue(original, to));
        if (Dialogue(after, out original, out repairable) != (to & 12)) throw new IOException("Dialogue verification failed.");
        ReplaceModule(file, before, after);
    }

    static void SetModule(string folder, int from, int to) {
        int supported;
        if (ModuleState(folder, out supported) != from || (to & ~supported) != 0)
            throw new IOException("Pendor files changed. Reopen setup.");
        bool dialogue = ((from ^ to) & 12) != 0;
        if (dialogue) SetDialogue(folder, from, to);
        try { if (((from ^ to) & 3) != 0) SetMenus(folder, from & 3, to & 3); }
        catch { if (dialogue) SetDialogue(folder, to, from); throw; }
    }

    public static void Change(string folder, int mask, int from, int to) {
        if (from == to) { Apply(folder, mask); return; }
        Verify(folder);
        SetModule(folder, from, to);
        try { Apply(folder, mask); }
        catch { SetModule(folder, to, from); throw; }
    }

    public static void Remove(string folder) {
        string dest = Path.Combine(folder, Output);
        if (!Ours(dest)) throw new IOException("No matching portable installation here. Nothing removed.");
        int supported, state = ModuleState(folder, out supported);
        if (state != 0) SetModule(folder, state, 0);
        try {
            SyncQolMenu(folder, false, false);
            SetOrder(folder, false);
            SetSpartanSound(folder, false);
            SetRifle(folder, false, true);
            File.Delete(dest);
        } catch {
            if (state != 0) SetModule(folder, 0, state);
            throw;
        }
    }

    public static System.Diagnostics.ProcessStartInfo LaunchInfo(string folder, string module) {
        string game = Path.Combine(folder, Output);
        if (!Ours(game)) throw new IOException("Install the tracker copy first.");
        if (!Modules(folder).Contains(module)) throw new IOException("Choose an installed module.");
        return new System.Diagnostics.ProcessStartInfo(game, "--module \"" + module + "\" --no-intro") {
            WorkingDirectory = folder, UseShellExecute = false
        };
    }

    public static string Shortcut(string folder, string module, string desktop) {
        string name = "Warband QoL Tracker - " + module + ".lnk";
        string path = Path.Combine(desktop, name);
        var launch = LaunchInfo(folder, module);

        dynamic shell = Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
        dynamic link = shell.CreateShortcut(path);
        if (File.Exists(path)) {
            if (String.Equals((string)link.TargetPath, Path.Combine(folder, Output), StringComparison.OrdinalIgnoreCase)
                && link.Arguments == launch.Arguments && link.WorkingDirectory == folder) return name;
            throw new IOException("Installed. An unrelated shortcut has this name and was left untouched.");
        }
        link.TargetPath = Path.Combine(folder, Output);
        link.WorkingDirectory = folder;
        link.Arguments = launch.Arguments;
        link.Description = "Warband QoL Tracker";
        link.Save();
        return name;
    }

    public static string[] Modules(string folder) {
        string dir = Path.Combine(folder, "Modules");
        return Directory.Exists(dir) ? Directory.GetDirectories(dir).Where(p => File.Exists(Path.Combine(p, "module.ini")))
            .Select(p => Path.GetFileName(p)).OrderBy(n => n).ToArray() : new string[0];
    }
}

class Setup : Form {
    TextBox folder = new TextBox();
    ComboBox modules = new ComboBox();
    Label status = new Label();
    Button install = new Button(), shortcut = new Button(), remove = new Button();
    string path;

    T Place<T>(T c, string title, int x, int y, int w, int h) where T : Control {
        c.Text = title; c.SetBounds(x, y, w, h); Controls.Add(c); return c;
    }

    void Report(string message, bool ok) {
        status.Text = message;
        status.ForeColor = ok ? Color.FromArgb(32, 92, 70) : Color.FromArgb(148, 52, 32);
    }

    CheckBox[] options = new CheckBox[16];
    CheckBox build = new CheckBox();
    CheckBox love = new CheckBox();
    CheckBox personal = new CheckBox();
    CheckBox steward = new CheckBox();
    int menuState;
    int SelectedMenus() { return (build.Checked ? 1 : 0) | (love.Checked ? 2 : 0) | (personal.Checked ? 4 : 0) | (steward.Checked ? 8 : 0); }
    bool ready, loading, upgrade;
    int current = -1, previous;
    Button play = new Button(), undo = new Button();
    Label count = new Label();

    int Mask() {
        int mask = 0;
        for (int i = 0; i < options.Length; i++) if (options[i].Checked) mask |= 1 << i;
        return mask;
    }

    void UpdateChoices() {
        int mask = Mask();
        bool changed = upgrade || SelectedMenus() != menuState;
        count.Text = (options.Take(6).Count(c => c.Checked) + options.Skip(8).Count(c => c.Checked)) + " of 14 tools";
        install.Enabled = ready && Package.Valid(mask) && (mask != current || changed);
        play.Enabled = shortcut.Enabled = ready && mask == current && !changed;
        undo.Enabled = ready && previous > 0;
        if (!ready) return;
        if ((mask & Package.Tools) == 0) Report("Select at least one feature to install.", false);
        else if (!Package.Valid(mask)) Report("Enable buttons or hotkeys for the selected actions.", false);
        else if (((mask ^ Math.Max(current, 0)) & (Package.Templar | Package.Rifle)) != 0)
            Report("Equipment cheats appear under Camp -> Warband QoL. Save-compatible item IDs stay registered on disable.", true);
        else if (changed) Report("Setup will back up each affected Pendor file before applying changes.", true);
        else if (current == mask) Report("Installed. Choose Play or add an optional desktop shortcut.", true);
        else Report("Tracker options apply to all modules launched with this copy.", true);
    }

    void SelectMask(int mask) {
        loading = true;
        for (int i = 0; i < options.Length; i++) options[i].Checked = (mask & (1 << i)) != 0;
        loading = false;
        UpdateChoices();
    }

    void Choice(int i, string title, int x, int y) {
        var c = options[i] = Place(new CheckBox(), title, x, y, 305, 28);
        c.Name = "option" + i;
        c.CheckedChanged += delegate {
            if (loading) return;
            bool combo = options[1].Checked && options[7].Checked;
            if (c.Checked && (i == 9 || (i == 4 && !combo))) options[6].Checked = true;
            if (!options[6].Checked) {
                if (!combo) options[4].Checked = false;
                options[9].Checked = false;
            }
            UpdateChoices();
        };
    }

    void Heading(string text, int x, int y) {
        var l = Place(new Label(), text, x, y, 300, 22);
        l.ForeColor = Color.FromArgb(111, 75, 35);
        l.Font = new Font(Font, FontStyle.Bold);
    }

    void RefreshFolder() {
        ready = play.Enabled = undo.Enabled = install.Enabled = shortcut.Enabled = remove.Enabled = false;
        menuState = 0;
        steward.Enabled = steward.Checked = false;
        personal.Enabled = personal.Checked = false;
        love.Enabled = love.Checked = false;
        build.Enabled = build.Checked = false;
        modules.Items.Clear();
        install.Text = "Install";
        try {
            path = Path.GetFullPath(folder.Text.Trim().Trim('"'));
            int prior = Package.Installed(Path.Combine(path, Package.Output));
            current = prior;
            upgrade = prior >= 0 && (Package.NeedsUpgrade(Path.Combine(path, Package.Output)) ||
                ((prior & Package.Templar) != 0 && Package.NeedsBannerUpgrade(path)));
            previous = prior >= 0 ? Package.Previous(Path.Combine(path, Package.Output)) : 0;
            remove.Enabled = prior >= 0;
            if (remove.Enabled) install.Text = "Apply changes";
            modules.Items.AddRange(Package.Modules(path));
            if (modules.Items.Count > 0) modules.SelectedIndex = Math.Max(0, modules.FindStringExact("Pendor Enhanced"));
            Package.Verify(path);
            ready = modules.SelectedIndex >= 0;
            shortcut.Enabled = ready && remove.Enabled;
            int supported;
            menuState = Package.ModuleState(path, out supported);
            steward.Enabled = ready && (supported & 8) != 0;
            steward.Checked = (menuState & 8) != 0;
            personal.Enabled = ready && (supported & 4) != 0;
            personal.Checked = (menuState & 4) != 0;
            build.Enabled = ready && (supported & 1) != 0;
            love.Enabled = ready && (supported & 2) != 0;
            build.Checked = (menuState & 1) != 0;
            love.Checked = (menuState & 2) != 0;
            SelectMask(prior < 0 ? Package.Defaults : prior);
            if (!ready) Report("No modules found. Check the Modules folder.", false);
        } catch (Exception e) { Report(e.Message, false); }
    }

    void AddLink() {
        string name = Package.Shortcut(path, (string)modules.SelectedItem, Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory));
        Report("Installed and verified. Launch " + Path.GetFileNameWithoutExtension(name) + " from your desktop.", true);
    }

    public Setup() {
        Text = "Warband QoL Tracker";
        Font = new Font("Segoe UI", 10);
        AutoScaleDimensions = new SizeF(96, 96);
        AutoScaleMode = AutoScaleMode.Dpi;
        StartPosition = FormStartPosition.CenterScreen;
        FormBorderStyle = FormBorderStyle.FixedDialog; MaximizeBox = false;
        BackColor = Color.FromArgb(249, 247, 241);
        ClientSize = new Size(694, 822);
        AutoScroll = true;
        Place(new Label(), "Warband QoL", 24, 14, 340, 42).Font = new Font("Georgia", 21, FontStyle.Bold);
        Place(new Label(), "Warband 1.174   /   WSE2 x64 1.1.5.9", 392, 25, 280, 25).TextAlign = ContentAlignment.TopRight;
        Place(new Label(), "Game folder", 26, 72, 124, 26);
        Place(folder, "", 154, 69, 410, 28);
        var browse = Place(new Button(), "Browse...", 574, 66, 94, 32);
        Place(new Label(), "Launch module", 26, 111, 125, 26);
        Place(modules, "", 154, 108, 514, 30).DropDownStyle = ComboBoxStyle.DropDownList;
        Place(undo, "Previous settings", 173, 154, 163, 32);
        Place(count, "", 26, 161, 145, 26).Font = new Font(Font, FontStyle.Bold);
        Place(new Button(), "Select all", 344, 154, 100, 32).Click += delegate { SelectMask(Package.All); };
        Place(new Button(), "Clear all", 452, 154, 100, 32).Click += delegate { SelectMask(192); };
        Place(new Button(), "Defaults", 560, 154, 108, 32).Click += delegate { SelectMask(Package.Defaults); };
        Heading("Inventory and map", 26, 203);
        Choice(0, "Loot All   /   F8", 26, 229);
        Choice(5, "Ctrl + drag to transfer items", 26, 259);
        Choice(8, "Quest markers   /   F5 givers, F6 targets", 26, 289);
        var note = Place(new Label(), "Inventory left panel discards items on exit.", 27, 318, 315, 24);
        note.Font = new Font("Segoe UI", 9);
        Heading("Party management", 362, 203);
        Choice(1, "Upgrade All", 362, 229);
        Choice(2, "Recruit All rescued troops   /   F9", 362, 259);
        Choice(3, "Capture All prisoners   /   F10", 362, 289);
        Heading("Controls", 26, 347);
        Choice(6, "Show in-game buttons", 26, 372);
        Choice(7, "Enable F5 to F10 hotkeys", 26, 402);
        Heading("Cheats", 362, 347);
        Choice(4, "Cheat XP   /   F7 with Upgrade All", 362, 372);
        Choice(9, "Max Stats   /   NPC heroes", 362, 402);
        Place(new Label(), "Max Stats changes persist when saved.", 363, 432, 315, 23).Font = new Font("Segoe UI", 9);
        Choice(10, "Multi Hit \u2014 Hit multiple enemies per melee swing", 26, 454);
        options[10].Width = 425;
        Place(new Label(), "Player only, single-player", 462, 459, 206, 23).Font = new Font("Segoe UI", 9);
        Choice(12, "Spartan Kick \u2014 Powerful kicks with shield destruction and crowd control", 26, 482);
        options[12].Width = 644;
        options[12].Font = new Font("Segoe UI", 9);
        Heading("Pendor Enhanced", 26, 513);
        Place(build, "One-day construction and repairs", 26, 534, 303, 28);
        Place(love, "Fiefs   /   99 relation", 362, 534, 306, 28);
        Place(personal, "Characters   /   99 personal relation", 26, 562, 306, 27);
        Place(steward, "Fix stuck steward building dialogue", 362, 562, 306, 27);
        steward.Name = "steward";
        steward.CheckedChanged += delegate { if (!loading) UpdateChoices(); };
        personal.Name = "personal";
        personal.CheckedChanged += delegate { if (!loading) UpdateChoices(); };
        love.Name = "love";
        love.CheckedChanged += delegate { if (!loading) UpdateChoices(); };
        build.Name = "oneDay";
        build.CheckedChanged += delegate { if (!loading) UpdateChoices(); };
        Choice(11, "Knight Templar Equipment \u2014 Repeatable sets for you and your companions", 26, 589);
        options[11].Width = 644;
        options[11].Font = new Font("Segoe UI", 9);
        Choice(13, "Personal Hunting Rifle \u2014 Six shots per reload, unlimited reserve", 26, 617);
        options[13].Width = 644;
        options[13].Font = new Font("Segoe UI", 9);
        Choice(14, "Sell prisoners in Camp", 26, 646);
        Choice(15, "Double village volunteers", 362, 646);
        Place(status, "", 26, 678, 642, 39);
        Place(install, "Install", 26, 717, 168, 42);
        Place(play, "Play", 204, 717, 131, 42);
        install.BackColor = Color.FromArgb(33, 74, 63); install.ForeColor = Color.White; install.FlatStyle = FlatStyle.Flat;
        Place(shortcut, "Add shortcut", 345, 717, 168, 42);
        Place(remove, "Uninstall", 523, 717, 145, 42);
        Place(new Label(), "Close Warband before applying changes. Pendor changes affect all launchers. Saved relations and item IDs stay save-compatible after removal.", 26, 769, 642, 46).Font = new Font("Segoe UI", 9);
        SelectMask(Package.Defaults);
        browse.Click += delegate {
            using (var dialog = new FolderBrowserDialog()) {
                dialog.ShowNewFolderButton = false;
                if (dialog.ShowDialog() == DialogResult.OK) folder.Text = dialog.SelectedPath;
            }
        };
        folder.TextChanged += delegate { RefreshFolder(); };
        undo.Click += delegate { SelectMask(previous); };
        install.Click += delegate {
            try {
                int mask = Mask();
                int next = SelectedMenus();
                Package.Change(path, mask, menuState, next);
                menuState = next;
                previous = Package.Previous(Path.Combine(path, Package.Output));
                current = mask;
                upgrade = false;
                remove.Enabled = true;
                install.Text = "Apply changes";
                UpdateChoices();
            } catch (Exception e) { Report(e.Message, false); }
        };
        play.Click += delegate {
            try {
                var info = Package.LaunchInfo(path, (string)modules.SelectedItem);
                if (Package.Installed(info.FileName) != Mask()) throw new IOException("Settings changed. Reopen setup.");
                using (var game = System.Diagnostics.Process.Start(info)) { Close(); }
            } catch (Exception e) { Report(e.Message, false); }
        };
        shortcut.Click += delegate { try { AddLink(); } catch (Exception e) { Report(e.Message, false); } };
        remove.Click += delegate {
            if (MessageBox.Show("Remove " + Package.Output + " and revert recognized Pendor edits?\nSave-compatible item definitions stay registered for existing saves.\nDelete its desktop shortcuts manually.", "Uninstall tracker copy", MessageBoxButtons.YesNo) != DialogResult.Yes) return;
            try { Package.Remove(path); RefreshFolder(); Report("Tracker executable removed. You can delete its desktop shortcuts.", true); } catch (Exception e) { Report(e.Message, false); }
        };
        string[] candidates = { Application.StartupPath, Environment.CurrentDirectory, @"C:\Games\Mount and Blade - Warband",
            Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFilesX86), @"Steam\steamapps\common\MountBlade Warband") };
        folder.Text = candidates.FirstOrDefault(x => File.Exists(Path.Combine(x, Package.Stock))) ?? Application.StartupPath;
    }

    [STAThread]
    static int Main(string[] args) {
        if (args.Length == 0) { Application.EnableVisualStyles(); Application.Run(new Setup()); return 0; }
        if (args.Length != 2) return 2;
        try {
            string folder = Path.GetFullPath(args[1]);
            switch (args[0]) {
                case "--verify": Package.Verify(folder); break;
                case "--install": Package.Install(folder); break;
                case "--uninstall": Package.Remove(folder); break;
                default: return 2;
            }
            return 0;
        } catch (Exception) { return 1; }
    }
}
