using System;
using System.IO;
using System.Collections.Generic;
using System.Text.RegularExpressions;
using Microsoft.Win32;

[assembly: System.Reflection.AssemblyTitle("Warband QoL")]
[assembly: System.Reflection.AssemblyProduct("Warband QoL")]
[assembly: System.Reflection.AssemblyVersion("1.1.0.0")]
[assembly: System.Reflection.AssemblyFileVersion("1.1.0.0")]

static partial class Package {
    // Discovery is advisory. Installation always rechecks the full input hash.
    static void Optional(Action read) {
        try { read(); }
        catch (IOException) {}
        catch (UnauthorizedAccessException) {}
        catch (System.Security.SecurityException) {}
        catch (ArgumentException) {}
        catch (NotSupportedException) {}
    }

    static bool Local(string path) {
        return !String.IsNullOrEmpty(path) && path.Length >= 3 && path[1]==':' &&
            (path[2]=='\\' || path[2]=='/') && char.IsLetter(path[0]);
    }

    static void SteamLibrary(List<string> paths, string root) {
        if (!Local(root)) return;
        string apps=Path.Combine(root,"steamapps");
        string manifest=Path.Combine(apps,"appmanifest_48700.acf");
        Optional(delegate {
            if (!File.Exists(manifest)) return;
            foreach (string line in File.ReadLines(manifest)) {
                Match m=Regex.Match(line,"^\\s*\"installdir\"\\s+\"([^\"/\\\\]+)\"");
                if (m.Success && m.Groups[1].Value!=".." && m.Groups[1].Value!=".") {
                    paths.Add(Path.Combine(apps,"common",m.Groups[1].Value));
                    break;
                }
            }
        });
        paths.Add(Path.Combine(apps,"common","MountBlade Warband"));
    }

    public static string[] SteamPaths(string root) {
        var paths=new List<string>();
        if (Local(root)) Optional(delegate {
            SteamLibrary(paths,root);
            string file=Path.Combine(root,"steamapps","libraryfolders.vdf");
            if (!File.Exists(file) || new FileInfo(file).Length>2097152) return;
            foreach (string line in File.ReadLines(file)) {
                Match m=Regex.Match(line,"^\\s*\"(?:path|[0-9]+)\"\\s+\"([^\"]+)\"",RegexOptions.IgnoreCase);
                if (m.Success) SteamLibrary(paths,m.Groups[1].Value.Replace(@"\\",@"\"));
            }
        });
        return paths.ToArray();
    }

    static void Registered(RegistryKey root, string branch, List<string> paths) {
        using (var key=root.OpenSubKey(branch)) {
            if (key==null) return;
            foreach (var name in key.GetSubKeyNames()) Optional(delegate {
                using (var entry=key.OpenSubKey(name)) {
                    if (entry==null) return;
                    string title=(entry.GetValue("DisplayName") ?? entry.GetValue("gameName")) as string;
                    if (title==null || title.IndexOf("Warband",StringComparison.OrdinalIgnoreCase)<0) return;
                    paths.Add((entry.GetValue("InstallLocation") ?? entry.GetValue("path")) as string);
                }
            });
        }
    }

    public static string BestFolder(string[] paths) {
        var seen=new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        string best=null;
        int score=0;
        foreach (var candidate in paths) {
            if (score==4) break;
            if (String.IsNullOrWhiteSpace(candidate)) continue;
            Optional(delegate {
                string dir=candidate.Trim().Trim('"');
                if (!Local(dir)) return;
                dir=Path.GetFullPath(dir).TrimEnd('\\');
                if (dir.Length<3 || !seen.Add(dir)) return;
                string stock=Path.Combine(dir,Stock);
                int rank=0;
                if (File.Exists(stock)) {
                    rank=2;
                    if (new FileInfo(stock).Length==7571968 && Hash(File.ReadAllBytes(stock))==InputHash)
                        rank=Modules(dir).Length==0 ? 3 : 4;
                } else if (Directory.Exists(Path.Combine(dir,"Modules")) &&
                    (File.Exists(Path.Combine(dir,"mb_warband.exe")) ||
                     File.Exists(Path.Combine(dir,"Modules","Native","module.ini")))) rank=1;
                if (rank>score) { best=dir; score=rank; }
            });
        }
        return best;
    }

    public static string Discover(string startup, string current) {
        var paths=new List<string>{startup,current};
        foreach (var view in new[]{RegistryView.Registry64,RegistryView.Registry32})
            foreach (var hive in new[]{RegistryHive.CurrentUser,RegistryHive.LocalMachine})
                Optional(delegate {
                    using (var root=RegistryKey.OpenBaseKey(hive,view)) {
                        Optional(delegate {
                            using (var steam=root.OpenSubKey(@"Software\Valve\Steam"))
                                if (steam!=null) paths.AddRange(SteamPaths((steam.GetValue("SteamPath") ?? steam.GetValue("InstallPath")) as string));
                        });
                        Optional(delegate { Registered(root,@"Software\Microsoft\Windows\CurrentVersion\Uninstall",paths); });
                        Optional(delegate { Registered(root,@"Software\GOG.com\Games",paths); });
                    }
                });
        foreach (string dir in new[]{Environment.GetFolderPath(Environment.SpecialFolder.ProgramFilesX86),
                Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles)}) {
            paths.AddRange(SteamPaths(Path.Combine(dir,"Steam")));
            paths.Add(Path.Combine(dir,"GOG Galaxy","Games","Mount & Blade Warband"));
            paths.Add(Path.Combine(dir,"Mount&Blade Warband"));
        }
        paths.Add(@"C:\GOG Games\Mount & Blade Warband");
        paths.Add(@"C:\Games\Mount and Blade - Warband");
        return BestFolder(paths.ToArray());
    }
}
