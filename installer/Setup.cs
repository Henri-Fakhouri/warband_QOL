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
    const string Legacy24Hash = "9075f621f352396730042d3ba9fccc5f377745a6eeee978dec050bf818fbc1df";
    const string Legacy24bHash = "c5a8cf93d20dc5819140fcb2a3bbcbb665db9008e7d28e97369726b319e50f3e";
    const string Legacy24cHash = "fb66e7c7f794c71016fd061d9fdfb27c426794027a726b02bb99e36dfc8334d0";
    const string Legacy24dHash = "a6f82b98598fb0c8bcbea7959bb31a5719202516cb20fb97442fb76bbc51722d";
    const string Legacy24eHash = "2d5ded3e5f14e221636dc6e0b73da201cb6ead10bd3eac15f64b1ca8224f96ad";
    public const string OutputHash = "7180522b8de1618a9aac774342f7a8a9435727d669355b8d7a6f3fe3652df62c";
    static string Hash(byte[] bytes) {
        using (var h = SHA256.Create())
            return BitConverter.ToString(h.ComputeHash(bytes)).Replace("-", "").ToLowerInvariant();
    }
    const string Legacy23dHash = "46957e9cc1be85af9d509056da5713415363fc35b6d2030e170bc12265056f27";
    const string Legacy23cHash = "dd83c99006917cbf4153be02480307f1033f21d0801b661272791f5e7e8a3494";
    const string Legacy23bHash = "54efa14d19e0ed6e3b293259edf8da45e2e0ae1de2aa95c65edce445445045fd";
    const string Legacy23aHash = "d41fc8e18224d56a31bcbe1ac0a6482d68bff932cf3f23ddd6d10b27e39c15ea";
    const string Legacy22bHash = "47818388b061462aff463ad5c1d1affee05b8b9d2428b04b7dc3b6157b65dbb9";
    const string Legacy22aHash = "446ef9b9c55d123c6987fe25ecb6a886a4467a6f33e261433764d3bb45c4b481";
    const string Legacy21Hash = "02a09b503aed2b04762cb92b674e7b96da79a56cb563a46e17fc13ea354aefc7";
    const string Legacy19dHash = "3d6586c2e1eb070e6c1c982fe84473fd247711c3bcedb40d28aeb0100c970fea";
    const string Legacy19cHash = "54ae0c6219ff30e1c346c17e00094f40ab259d83cee0c28a10d8f6b7a8f83865";
    const string Legacy19bHash = "41fbd8f26f0719d8f5cab25e18da97d8f70bb01ed67a936ca04a1bd3be9a5720";
    const string Legacy19Hash = "adfcfc3a29613a289b76a115ecaf276bf3b0dac4bff5c246c952a66def5cbc5b";
    const string Legacy18Hash = "70acd5741916a30af06d662a5cfe306b9ca8073770cd8e01bc26ff955a1fd032";
    const string Legacy17Hash = "ac3fe117863a666b6c8b58374163bc69eb3b84e195172085fa416e9313a21e40";
    const string LegacyExchangeHash = "b89a2c4b94eb6ef84f0cb9d5d70ad655ffd73607ac776655b2c8860dcf66ade8";
    const string LegacyHeroHash = "ef5accfdcd9285e52ab56f8d88734437aeb547ef31b9436671b2d7d693964c97";
    const string LegacyF7Hash = "f8a57156c7d7a0e56185743918ab9fc5d0f3001a62880a3721f2f63f2b37b582";
    const string LegacyCampaignHash = "831005d9efdbbf98c169b07e3532859883c43caac84b1de3e4f5744af6dee59a";
    const string Legacy14Hash = "2665853bb94351fe66739cd52c672af61b15068d629288b17554415372f222a2";
    const string LegacyHash = "c9c0b23ea3c14cfd5d85233b61c0d7cf5145e414974eecda761c078bb7e2e7ee";
    const string Legacy11Hash = "78af6b28cb1357e4878bed097102b67ee35f6a72e66845b8dc98dc96c1c9253c";
    const string Legacy12Hash = "690c5fc1d5c0979ccbf7d3f4e3602fd5713e53743f02e27ef9b95dc77967db5f";
    const string Legacy13Hash = "a27a57fee1d1170c8c7613aafbaf2aa5e362f790a63666c6570e806e909482ac";
    const string LegacyRifleHash = "7701188d4be5936042c13f9db16d712bd671e36608848f961ed237574b9c3265";
    public const int Exchange = 65536, LordCapture = 131072, AutoBattle = 2097152, Sprint = 4194304, SortInv = 8388608, Defaults = 495 | Exchange | SortInv, All = 16777215, Tools = All & ~192;
    const int MaskOffset = 7571968 + 0xf00, Checksum = 416;
    const long CurrentSize = 7637504, Legacy23Size = 7633408, Legacy22Size = 7629312, Legacy21Size = 7625216, Legacy20Size = 7621120, Legacy18Size = 7604736, Legacy13Size = 7596544, LegacySize = 7588352;

    public static bool Valid(int mask) {
        return mask >= 0 && mask <= All && (mask & Package.Tools) != 0 &&
            ((mask & (512 | Exchange | SortInv)) == 0 || (mask & 64) != 0) &&
            ((mask & 16) == 0 || (mask & 64) != 0 || (mask & 130) == 130) &&
            ((mask & 15) == 0 || (mask & 192) != 0);
    }

    static void Configure(byte[] image, int mask, int previous = 0) {
        // Keep byte 4 (reload key) and all original mask bytes in place.
        image[MaskOffset + 5] = (byte)(mask >> 16);
        image[MaskOffset + 6] = (byte)(previous >> 16);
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
        if ((len == CurrentSize || len == Legacy23Size || len == Legacy22Size || len == Legacy21Size || len == Legacy20Size || len == Legacy18Size || len == Legacy13Size || len == LegacySize) &&
            (File.GetAttributes(path) & FileAttributes.ReparsePoint) == 0) {
            byte[] image = File.ReadAllBytes(path);
            int mask = image[MaskOffset] + 256 * image[MaskOffset + 2] + 65536 * image[MaskOffset + 5];
            int previous = image[MaskOffset + 1] + 256 * image[MaskOffset + 3] + 65536 * image[MaskOffset + 6];
            uint saved = BitConverter.ToUInt32(image, Checksum);
            Configure(image, mask, previous);
            if ((previous == 0 || Valid(previous)) && Valid(mask) && saved == BitConverter.ToUInt32(image, Checksum)) {
                if (len == CurrentSize) {
                    Configure(image, All);
                    string normalized = Hash(image);
                    if (normalized == OutputHash || normalized == Legacy24eHash || normalized == Legacy24dHash || normalized == Legacy24cHash || normalized == Legacy24bHash || normalized == Legacy24Hash) return history ? previous : mask;
                    if (mask <= 8388607 && previous <= 8388607) {
                        Configure(image, 8388607);
                        if (Hash(image) == Legacy23dHash) return history ? previous : mask;
                    }
                } else if (len == Legacy23Size && mask <= 8388607 && previous <= 8388607) {
                    Configure(image, 8388607);
                    string normalized = Hash(image);
                    if (normalized == Legacy23cHash || normalized == Legacy23bHash || normalized == Legacy23aHash) return history ? previous : mask;
                } else if (len == Legacy22Size && mask <= 4194303 && previous <= 4194303) {
                    Configure(image, 4194303);
                    string normalized = Hash(image);
                    if (normalized == Legacy22bHash || normalized == Legacy22aHash) return history ? previous : mask;
                } else if (len == Legacy21Size && mask <= 2097151 && previous <= 2097151) {
                    Configure(image, 2097151);
                    if (Hash(image) == Legacy21Hash) return history ? previous : mask;
                } else if (len == Legacy20Size && mask <= 1048575 && previous <= 1048575) {
                    Configure(image,1048575);
                    if (Hash(image) == "783762742f48ec072d173ac324524f3036b83c256c3a4b77f399511f8b49508c") return history ? previous : mask;
                    if (mask <= 524287 && previous <= 524287) {
                        Configure(image, 524287);
                        string normalized = Hash(image);
                        if (normalized == Legacy19dHash || normalized == Legacy19cHash ||
                            normalized == Legacy19bHash || normalized == Legacy19Hash) return history ? previous : mask;
                    }
                } else if (len == Legacy18Size) {
                    if (mask <= 262143 && previous <= 262143) {
                        Configure(image, 262143);
                        if (Hash(image) == Legacy18Hash) return history ? previous : mask;
                    }
                    if (mask <= 131071 && previous <= 131071) {
                        Configure(image, 131071);
                        string hash = Hash(image);
                        if (hash == Legacy17Hash || hash == LegacyExchangeHash)
                            return history ? previous : mask;
                    }
                    if (mask <= 65535 && previous <= 65535) {
                        Configure(image, 65535);
                        string hash = Hash(image);
                        if (hash == LegacyHeroHash || hash == LegacyF7Hash || hash == LegacyCampaignHash)
                            return history ? previous : mask;
                    }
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

    public const string Enhanced = "Pendor Enhanced";
    public const int EnhancedOnly = 256 | Templar | Rifle | Sell | Volunteers | FiefManager | Saber | AutoBattle;

    public static string Tracker(string folder, string module) {
        if (!Modules(folder).Contains(module)) throw new IOException("Choose an installed module.");
        return Path.Combine(folder, module == Enhanced ? Output : "mb_warband_wse2_x64_QoL_" + module + "_SP.exe");
    }

    // The native kick handler refers to animation indices, which some mods reorder.
    static bool KickActions(string file) {
        try {
            using (var r = File.OpenText(file)) {
                int count;
                if (!int.TryParse(r.ReadLine(), out count) || count < 442) return false;
                string[] kicks = {"prepare_kick_0","prepare_kick_1","prepare_kick_2","prepare_kick_3","kick_right_leg","kick_left_leg"};
                for (int i = 0; i <= 441; i++) {
                    string line = r.ReadLine();
                    if (line == null) return false;
                    string[] parts = line.Split((char[])null, StringSplitOptions.RemoveEmptyEntries);
                    int n;
                    if (parts.Length < 4 || !int.TryParse(parts[parts.Length-1], out n) || n < 0 || n > 10000) return false;
                    string expected = i >= 20 && i <= 25 ? kicks[i-20] :
                        i == 394 ? "strike_abdomen_front" : i == 425 ? "strike3_abdomen_front" :
                        i == 440 ? "strike_fall_back_rise" : i == 441 ? "strike_fall_back_rise_upper" : null;
                    if (expected != null && (parts[0] != expected || n == 0)) return false;
                    for (int j = 0; j < n; j++) if (r.ReadLine() == null) return false;
                }
                return true;
            }
        } catch (IOException) { return false; }
          catch (UnauthorizedAccessException) { return false; }
    }

    public static int Allowed(string folder, string module) {
        int mask = module == Enhanced ? All : All & ~EnhancedOnly;
        return KickActions(Path.Combine(folder,"Modules",module,"actions.txt")) ? mask : mask & ~Spartan;
    }

    public static void Apply(string folder, int mask) {
        WriteTracker(folder, mask, Path.Combine(folder, Output), true);
    }

    public static void ConfigureModule(string folder, string module, int mask, int from, int to) {
        string dest = Tracker(folder, module);
        if ((mask & ~Allowed(folder,module)) != 0) throw new IOException("Settings incompatible with this module. Reselect it.");
        if (module == Enhanced) Change(folder, mask, from, to);
        else WriteTracker(folder, mask, dest, false);
    }

    static void CommitTracker(string tmp, string dest, int prior) {
        if (prior < 0) File.Move(tmp, dest);
        else {
            if (Installed(dest) != prior) throw new IOException("Installation changed. Reopen setup.");
            File.Replace(tmp, dest, null);
        }
    }

    static void WriteTracker(string folder, int mask, string dest, bool enhanced) {
        if (!Valid(mask)) throw new IOException("Choose at least one feature and an available control.");
        byte[] image = Verify(folder);
        int prior = Installed(dest);
        bool templarWasOn = prior >= 0 && (prior & Templar) != 0, templarOn = (mask & Templar) != 0;
        bool spartanWasOn = prior >= 0 && (prior & Spartan) != 0, spartanOn = (mask & Spartan) != 0;
        bool rifleWasOn = prior >= 0 && (prior & Rifle) != 0, rifleOn = (mask & Rifle) != 0;
        bool fiefWasOn = prior >= 0 && (prior & FiefManager) != 0, fiefOn = (mask & FiefManager) != 0;

        if (fiefOn || fiefWasOn) SetFiefManager(folder, fiefOn, true);
        if (prior == mask && !NeedsUpgrade(dest)) {
            if (!enhanced) return;
            if (templarOn) SetOrder(folder, true);
            if (rifleOn) SetRifle(folder, true, true);
            if (spartanOn) SetSpartanSound(folder, true);
            if (fiefOn) SetFiefManager(folder, true);
            if ((mask & Saber)!=0) SetSaber(folder);
            int menuSup;
            bool loveNow = (MenuState(folder, out menuSup) & 2) != 0;
            if (templarOn || rifleOn || loveNow || (mask & (Sell | Volunteers | Saber | MaxStats)) != 0 ||
                (File.Exists(Menu(folder)) && File.ReadAllText(Menu(folder), Bytes).Contains(" mno_qol_love_faction ")))
                SyncQolMenu(folder, templarOn, rifleOn, mask);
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

            if (!enhanced) {
                CommitTracker(tmp, dest, prior);
                made = false;
                return;
            }

            // Apply module assets in canonical order: Templar -> Rifle -> Spartan sound -> QolMenu
            if (templarOn || templarWasOn) SetOrder(folder, templarOn);
            try {
                if (rifleOn || rifleWasOn) SetRifle(folder, rifleOn, true);
                try {
                    if (spartanOn || spartanWasOn) SetSpartanSound(folder, spartanOn);
                    try {
                        if (fiefOn || fiefWasOn) SetFiefManager(folder, fiefOn);
                        if ((mask & Saber)!=0) SetSaber(folder);
                        try {
                            int menuSup;
                            bool loveNow = (MenuState(folder, out menuSup) & 2) != 0;
                            if (templarOn || templarWasOn || rifleOn || rifleWasOn || loveNow ||
                                ((mask | Math.Max(prior,0)) & (Sell | Volunteers | Saber | MaxStats)) != 0 ||
                                (File.Exists(Menu(folder)) && File.ReadAllText(Menu(folder), Bytes).Contains(" mno_qol_love_faction ")))
                                SyncQolMenu(folder, templarOn, rifleOn, mask);
                            CommitTracker(tmp, dest, prior);
                        } catch {
                            if (prior != mask) SyncQolMenu(folder, templarWasOn, rifleWasOn, Math.Max(0, prior));
                            if (fiefWasOn != fiefOn) SetFiefManager(folder, fiefWasOn);
                            throw;
                        }
                    } catch {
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

    public const int RecruitTemplars = 2048;
    const int DialogueMask = 4 | 8 | RecruitTemplars;
    const string RecruitTemplarsLine = "dlga_steward_menu:qol_recruit_templars 69631 993 1 541 3 144115188075856143 7 360287970189639680 Recruit_Templars 998 2 1610 3 648518346341351424 360287970189640027 25 1610 3 648518346341351424 360287970189640084 25 NO_VOICEOVER\r\n";

    static string WithRecruitTemplars(string text) {
        var lines = text.Split('\n');
        int count = int.Parse(lines[1].TrimEnd('\r'));
        lines[1] = (count + 1) + "\r";
        lines[count + 2] = RecruitTemplarsLine + lines[count + 2];
        return String.Join("\n", lines);
    }

    const string BrokenLine = "dlga_villages_up2:close_window 4095 1876 ";
    const string FixedLine = "dlga_villages_up2:close_window 4095  1885 ";
    const string BrokenHash = "779794f347ca5ad51f45ce7b735d0599912e88e55322022b3600fe5b35f0afbf";
    const string ManualHash = "f2790fa028c1c90a9f3fa129bbe7a7d54bf55522d12502870e590ed6c9ed5be2";

    static string RenderDialogue(string original, int state) {
        if ((state & 8) != 0) original = original.Replace("\r\n4303\r\n", "\r\n4308\r\n").Replace(BrokenLine, FixedLine);
        if ((state & 4) != 0) original = WithDialogue(original, original.StartsWith("dialogsfile version 2\r\n4308\r\n", StringComparison.Ordinal) ? 4308 : 4303);
        if ((state & RecruitTemplars) != 0) original = WithRecruitTemplars(original);
        return original;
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
        string[] added = lines.Skip(baseCount + 2).Take(count - baseCount).ToArray();
        string[] clean = lines.Take(baseCount + 2).Concat(lines.Skip(count + 2)).ToArray();
        clean[1] = baseCount + "\r";
        original = String.Join("\n", clean);
        int state = (added.Any(l => l.StartsWith("dlga_qol_like_", StringComparison.Ordinal)) ? 4 : 0) |
                    (added.Any(l => l.StartsWith("dlga_steward_menu:qol_recruit_templars ", StringComparison.Ordinal)) ? RecruitTemplars : 0);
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
        state |= EconomyState(folder, ref supported);
        state |= SpeedState(folder, ref supported);
        string file = DialogFile(folder);
        if (!File.Exists(file)) return state;
        string original; bool repairable;
        int enabled = Dialogue(File.ReadAllBytes(file), out original, out repairable);
        if (enabled < 0) return state;
        supported |= RecruitTemplars;
        if (repairable) supported |= 8;
        string scripts = Path.Combine(Path.GetDirectoryName(file), "scripts.txt");
        if ((enabled & 4) != 0 || CampaignScripts(scripts)) supported |= 4;
        return state | enabled;
    }

    static void SetDialogue(string folder, int from, int to) {
        string file = DialogFile(folder), original; bool repairable;
        byte[] before = File.ReadAllBytes(file);
        if (Dialogue(before, out original, out repairable) != (from & DialogueMask)) throw new IOException("Dialogue changed. Reopen setup.");
        byte[] after = Bytes.GetBytes(RenderDialogue(original, to));
        if (Dialogue(after, out original, out repairable) != (to & DialogueMask)) throw new IOException("Dialogue verification failed.");
        ReplaceModule(file, before, after);
    }

    static void SetModule(string folder, int from, int to) {
        int supported;
        if (ModuleState(folder, out supported) != from || (to & ~supported) != 0)
            throw new IOException("Pendor files changed. Reopen setup.");
        bool dialogue = ((from ^ to) & DialogueMask) != 0;
        if (dialogue) SetDialogue(folder, from, to);
        bool menus = ((from ^ to) & 3) != 0;
        try {
            if (menus) SetMenus(folder, from & 3, to & 3);
            try { SetCampaignFiles(folder, from, to); }
            catch { if (menus) SetMenus(folder, to & 3, from & 3); throw; }
        }
        catch { if (dialogue) SetDialogue(folder, to, from); throw; }
    }

    public static void Change(string folder, int mask, int from, int to) {
        if (from == to) { Apply(folder, mask); return; }
        Verify(folder);
        SetModule(folder, from, to);
        try { Apply(folder, mask); }
        catch { SetModule(folder, to, from); throw; }
    }

    public static void RemoveModule(string folder, string module) {
        string dest = Tracker(folder,module);
        if (module == Enhanced) { Remove(folder); return; }
        if (!Ours(dest)) throw new IOException("No matching installation for this module.");
        File.Delete(dest);
    }

    public static void Remove(string folder) {
        string dest = Path.Combine(folder, Output);
        if (!Ours(dest)) throw new IOException("No matching portable installation here. Nothing removed.");
        int supported, state = ModuleState(folder, out supported);
        SetFiefManager(folder, false, true);
        if (state != 0) SetModule(folder, state, 0);
        try {
            SyncQolMenu(folder, false, false);
            SetOrder(folder, false);
            SetSpartanSound(folder, false);
            SetFiefManager(folder, false);
            SetRifle(folder, false, true);
            File.Delete(dest);
        } catch {
            if (state != 0) SetModule(folder, 0, state);
            throw;
        }
    }

    public static System.Diagnostics.ProcessStartInfo LaunchInfo(string folder, string module) {
        string game = Tracker(folder,module);
        int selected = Installed(game);
        if (selected < 0) throw new IOException("Install the tracker copy first.");
        if ((selected & ~Allowed(folder,module)) != 0) throw new IOException("Module changed. Reapply compatible settings.");
        // WSE2 reads the final module argument literally, including spaces.
        // Quoting it causes fallback to the registry's last played module.
        return new System.Diagnostics.ProcessStartInfo(game, "--no-intro --module " + module) {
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
            bool sameTarget = String.Equals((string)link.TargetPath, launch.FileName, StringComparison.OrdinalIgnoreCase);
            bool originalTarget = String.Equals((string)link.TargetPath, Path.Combine(folder, Output), StringComparison.OrdinalIgnoreCase);
            if (sameTarget && link.Arguments == launch.Arguments && link.WorkingDirectory == folder) return name;
            if (!originalTarget || link.WorkingDirectory != folder || link.Arguments != "--module \"" + module + "\" --no-intro")
                throw new IOException("Installed. An unrelated shortcut has this name and was left untouched.");
        }
        link.TargetPath = launch.FileName;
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

partial class Setup : Form {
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

    CheckBox[] options = new CheckBox[24];
    CheckBox build = new Setting();
    CheckBox love = new Setting();
    CheckBox personal = new Setting();
    CheckBox steward = new Setting();
    CheckBox wages = new Setting(), markets = new Setting();
    CheckBox siege = new Setting(), tower = new Setting(), books = new Setting(), prisonTower = new Setting(), noTaxIneff = new Setting(), recruitTemplars = new Setting();
    int menuState;
    // Keep in module-bit order for detection, selection and the feature counter.
    CheckBox[] ModuleChoices() {
        return new[]{build, love, personal, steward, wages, markets, siege, tower, books, prisonTower, noTaxIneff, recruitTemplars};
    }
    int SelectedMenus() {
        int mask = 0;
        var edits = ModuleChoices();
        for (int i=0; i<edits.Length; i++) if (edits[i].Checked) mask |= 1<<i;
        return mask;
    }
    bool ready, loading, upgrade;
    int current = -1, previous;
    Button play = new Button(), undo = new Button();
    Label count = new Label();

    int allowed;
    string Module { get { return (string)modules.SelectedItem; } }
    bool Enhanced { get { return Module == Package.Enhanced; } }
    readonly Label warning = new Label();

    int Mask() {
        int mask = 0;
        for (int i = 0; i < options.Length; i++) if (options[i].Checked) mask |= 1 << i;
        return mask & allowed;
    }

    void UpdateChoices() {
        int mask = Mask();
        bool changed = upgrade || SelectedMenus() != menuState;
        int n = options.Take(6).Count(c => c.Checked) + options.Skip(8).Count(c => c.Checked)
            + ModuleChoices().Count(c=>c.Checked);
        int total = options.Where((c,i) => i != 6 && i != 7 && c.Enabled).Count()
            + ModuleChoices().Count(c=>c.Enabled);
        count.Text = n + " of " + total + " features selected";
        install.Enabled = ready && Package.Valid(mask) && (mask != current || changed);
        play.Enabled = shortcut.Enabled = ready && mask == current && !changed;
        undo.Enabled = ready && Package.Valid(previous & allowed);
        if (!ready) return;
        if ((mask & Package.Tools) == 0) Report("Select at least one feature to install.", false);
        else if (!Package.Valid(mask)) Report("Enable buttons or hotkeys for the selected actions.", false);
        else if (((mask ^ Math.Max(current, 0)) & (Package.Templar | Package.Rifle | Package.Saber)) != 0)
            Report("Equipment cheats appear under Camp -> Warband QoL. Save-compatible item IDs stay registered on disable.", true);
        else if (SelectedMenus() != menuState) Report("Setup will back up each affected Pendor file before applying changes.", true);
        else if (current == mask) Report("Installed and verified. Choose Play to start Warband.", true);
        else if (!Enhanced) Report("Separate settings for " + Module + ". Greyed-out options are unavailable here.", true);
        else Report("Close Warband before applying changes. Your original executable stays intact.", true);
    }

    void SelectMask(int mask) {
        loading = true;
        mask &= allowed;
        for (int i = 0; i < options.Length; i++) options[i].Checked = (mask & (1 << i)) != 0;
        loading = false;
        UpdateChoices();
    }

    void Choice(int i, string title, int x, int y) {
        var c = options[i] = Place(new Setting(), title, x, y, 337, 34);
        c.Name = "option" + i;
        c.CheckedChanged += delegate {
            if (loading) return;
            bool combo = options[1].Checked && options[7].Checked;
            if (c.Checked && (i == 23 || i == 16 || i == 9 || (i == 4 && !combo))) options[6].Checked = true;
            if (!options[6].Checked) {
                if (!combo) options[4].Checked = false;
                options[9].Checked = false;
                options[16].Checked = false;
                options[23].Checked = false;
            }
            UpdateChoices();
        };
    }

    void RefreshFolder() {
        ready = false;
        modules.Items.Clear();
        RefreshModule();
        Compatibility("Choose game folder",false);
        try {
            string input=folder.Text.Trim().Trim('"');
            if (input.Length==0 || !Directory.Exists(input)) {
                Report("Browse to the Warband folder containing the game executable and Modules folder.",false);
                return;
            }
            path = Path.GetFullPath(input);
            script.Load(path);
            Invalidate(true);
            if (!File.Exists(Path.Combine(path,Package.Stock))) {
                Compatibility("WSE2 x64 missing",false);
                Report("Choose the game folder containing " + Package.Stock + ". Click the WSE2 link above for help.",false);
                return;
            }
            Compatibility("Check WSE2 x64 version",false);
            Package.Verify(path);
            Compatibility("WSE2 x64 1.1.5.9 verified",true);
            modules.Items.AddRange(Package.Modules(path));
            if (modules.Items.Count == 0) { Report("No modules found. Check the Modules folder.", false); return; }
            int pick = modules.FindStringExact(Package.Enhanced);
            if (pick < 0) pick = modules.FindStringExact("Native");
            modules.SelectedIndex = Math.Max(0, pick);
        } catch (Exception e) { Report(e.Message, false); }
    }

    void RefreshModule() {
        ready = play.Enabled = undo.Enabled = install.Enabled = shortcut.Enabled = remove.Enabled = false;
        menuState = allowed = previous = 0;
        current = -1;
        var edits = ModuleChoices();
        loading = true;
        foreach (var c in options.Concat(edits)) c.Enabled = c.Checked = false;
        loading = false;
        install.Text = "Install";
        if (Module == null) { UpdateChoices(); return; }
        try {
            string dest = Package.Tracker(path,Module);
            current = Package.Installed(dest);
            allowed = Package.Allowed(path,Module);
            int supported = 0;
            if (Enhanced) menuState = Package.ModuleState(path, out supported);
            upgrade = current >= 0 && (Package.NeedsUpgrade(dest) ||
                (Enhanced && Package.NeedsQolMenuUpgrade(path, current, menuState)) ||
                (Enhanced && (current & Package.Saber) != 0 && Package.NeedsSaberUpgrade(path)) ||
                (Enhanced && (current & Package.Templar) != 0 && Package.NeedsBannerUpgrade(path)));
            previous = current >= 0 ? Package.Previous(dest) : 0;
            remove.Enabled = current >= 0;
            if (remove.Enabled) install.Text = "Apply changes";
            for (int i=0; i<options.Length; i++) options[i].Enabled = (allowed & (1<<i)) != 0;
            for (int i=0; i<edits.Length; i++) {
                edits[i].Enabled = (supported & (1<<i)) != 0;
                edits[i].Checked = (menuState & (1<<i)) != 0;
            }
            foreach (var c in options.Concat(edits)) {
                string reason = c.Enabled ? "" : c == options[12] ? "Requires compatible kick and knockdown animations. " :
                    Enhanced ? "Unsupported by these Pendor files. " : "Requires Pendor Enhanced. ";
                string tip = reason + c.AccessibleDescription;
                var help = Controls[c.Name+"Help"];
                help.AccessibleDescription = tip;
                hints.SetToolTip(help,tip);
                hints.SetToolTip(c,tip);
            }
            warning.Text = Enhanced ? "Back up saves. Edits affect all Pendor launchers." :
                "Pendor-only cheats are disabled for other modules.";
            ready = true;
            SelectMask(current < 0 ? Package.Defaults : current);
        } catch (Exception e) { Report(e.Message, false); }
    }

    void AddLink() {
        string name = Package.Shortcut(path, (string)modules.SelectedItem, Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory));
        Report("Installed and verified. Launch " + Path.GetFileNameWithoutExtension(name) + " from your desktop.", true);
    }

    public Setup() {
        LayoutBook();
        var browse = Controls["browse"];
        SelectMask(Package.Defaults);
        browse.Click += delegate {
            using (var dialog = new FolderBrowserDialog()) {
                dialog.ShowNewFolderButton = false;
                if (dialog.ShowDialog() == DialogResult.OK) folder.Text = dialog.SelectedPath;
            }
        };
        modules.SelectedIndexChanged += delegate { RefreshModule(); };
        folder.TextChanged += delegate { RefreshFolder(); };
        undo.Click += delegate { SelectMask(previous); };
        install.Click += delegate {
            try {
                int mask = Mask();
                int next = SelectedMenus();
                Package.ConfigureModule(path, Module, mask, menuState, next);
                menuState = next;
                previous = Package.Previous(Package.Tracker(path,Module));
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
            if (MessageBox.Show(!Enhanced ? "Remove the Tracker for " + Module + " only? Delete its shortcuts manually." : "Remove " + Package.Output + " and revert recognized Pendor edits?\nSave-compatible item definitions stay registered for existing saves.\nDelete its desktop shortcuts manually.", "Uninstall tracker copy", MessageBoxButtons.YesNo) != DialogResult.Yes) return;
            try { Package.RemoveModule(path,Module); RefreshModule(); Report("Tracker executable removed. You can delete its desktop shortcuts.", true); } catch (Exception e) { Report(e.Message, false); }
        };
        string detected = Package.Discover(Application.StartupPath, Environment.CurrentDirectory);
        if (detected == null) RefreshFolder();
        else folder.Text = detected;
    }

    [STAThread]
    static int Main(string[] args) {
        if (args.Length == 0) { Application.EnableVisualStyles(); Application.Run(new Setup()); return 0; }
        if (args.Length != 2 && args.Length != 3) return 2;
        try {
            string folder = Path.GetFullPath(args[1]);
            if (args.Length == 3) {
                string module = args[2];
                string file = Package.Tracker(folder,module);
                if (args[0] == "--uninstall") Package.RemoveModule(folder,module);
                else if (args[0] == "--install") {
                    int prior = Package.Installed(file);
                    int mask = (prior < 0 ? Package.Defaults : prior) & Package.Allowed(folder,module);
                    Package.ConfigureModule(folder,module,mask,0,0);
                } else return 2;
                return 0;
            }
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
