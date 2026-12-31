using System;
using System.IO;
using System.Linq;
using System.Reflection;

static partial class Package {
    public const int Spartan = 4096;
    const string KickWavName = "qol_spartan_kick.wav";
    const string KickSampleLine = " qol_spartan_kick.wav 3232";
    const string KickSoundPrefix = "snd_qol_spartan_kick 3232 1 ";

    static byte[] KickWavBytes() {
        using (var s = Assembly.GetExecutingAssembly().GetManifestResourceStream("spartan_kick.wav"))
        using (var ms = new MemoryStream()) {
            s.CopyTo(ms);
            return ms.ToArray();
        }
    }

    // Register or remove the custom positional impact sound at the tail of
    // Pendor's sounds.txt so existing sound indices never shift. If sounds.txt
    // is absent or unrecognized, skip cleanly (engine falls back to native blunt sound).
    static void SetSpartanSound(string folder, bool enabled) {
        string dir = Path.Combine(folder, "Modules", "Pendor Enhanced");
        string soundsFile = Path.Combine(dir, "sounds.txt");
        if (!File.Exists(soundsFile)) return;
        string wavDir = Path.Combine(dir, "Sounds");
        string wavPath = Path.Combine(wavDir, KickWavName);

        byte[] before = File.ReadAllBytes(soundsFile);
        string text = Bytes.GetString(before);
        bool crlf = text.Contains("\r\n");
        string nl = crlf ? "\r\n" : "\n";
        var rawLines = text.Split('\n').Select(l => l.TrimEnd('\r')).ToList();
        bool trailingNl = rawLines.Count > 0 && rawLines[rawLines.Count - 1] == "";
        if (trailingNl) rawLines.RemoveAt(rawLines.Count - 1);

        int nSamples, nSounds;
        if (rawLines.Count < 4 || rawLines[0] != "soundsfile version 3" ||
            !int.TryParse(rawLines[1].Trim(), out nSamples) || nSamples < 0 ||
            2 + nSamples >= rawLines.Count ||
            !int.TryParse(rawLines[2 + nSamples].Trim(), out nSounds) || nSounds < 0 ||
            3 + nSamples + nSounds > rawLines.Count) {
            return;
        }

        int soundStart = 3 + nSamples;
        int soundEnd = soundStart + nSounds;
        bool hasSound = rawLines.Skip(soundStart).Take(nSounds)
            .Any(l => l.StartsWith("snd_qol_spartan_kick ", StringComparison.Ordinal));

        if (enabled) {
            byte[] wav = KickWavBytes();
            if (!Directory.Exists(wavDir)) Directory.CreateDirectory(wavDir);
            if (!File.Exists(wavPath) || !File.ReadAllBytes(wavPath).SequenceEqual(wav)) {
                string tmp = wavPath + "." + Guid.NewGuid().ToString("N") + ".tmp";
                try {
                    File.WriteAllBytes(tmp, wav);
                    if (File.Exists(wavPath)) File.Replace(tmp, wavPath, null);
                    else File.Move(tmp, wavPath);
                } finally { if (File.Exists(tmp)) File.Delete(tmp); }
            }
            if (!hasSound) {
                int sampleIndex = nSamples;
                rawLines.Insert(2 + nSamples, KickSampleLine);
                rawLines[1] = (nSamples + 1).ToString();
                int newSoundCountIdx = 2 + (nSamples + 1);
                rawLines[newSoundCountIdx] = (nSounds + 1).ToString();
                rawLines.Insert(newSoundCountIdx + 1 + nSounds, KickSoundPrefix + sampleIndex + " 0 ");
                string updated = String.Join(nl, rawLines) + (trailingNl ? nl : "");
                ReplaceModule(soundsFile, before, Bytes.GetBytes(updated));
            }
        } else {
            if (hasSound && nSamples > 0 && nSounds > 0) {
                int lastSampleIdx = 2 + nSamples - 1;
                int lastSoundIdx = soundEnd - 1;
                string expectedSound = KickSoundPrefix + (nSamples - 1) + " 0 ";
                if (rawLines[lastSampleIdx] == KickSampleLine &&
                    (rawLines[lastSoundIdx] == expectedSound || rawLines[lastSoundIdx] == expectedSound.TrimEnd())) {
                    rawLines.RemoveAt(lastSoundIdx);
                    rawLines[2 + nSamples] = (nSounds - 1).ToString();
                    rawLines.RemoveAt(lastSampleIdx);
                    rawLines[1] = (nSamples - 1).ToString();
                    string updated = String.Join(nl, rawLines) + (trailingNl ? nl : "");
                    ReplaceModule(soundsFile, before, Bytes.GetBytes(updated));
                }
            }
            if (File.Exists(wavPath)) File.Delete(wavPath);
        }
    }
}
