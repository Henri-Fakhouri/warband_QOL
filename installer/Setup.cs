using System;
using System.IO;
using System.Drawing;
using System.Windows.Forms;
using System.Security.Cryptography;
using System.Reflection;
using System.Linq;
using System.Collections.Generic;
using System.IO.Compression;
using System.Text;
using System.Text.RegularExpressions;

static class Package {
    public const string Stock = "mb_warband_wse2_x64.exe";
    public const string Output = "mb_warband_wse2_x64_QoL_Tracker.exe";
    public const string InputHash = "4cb88059839688ceac4f2b36c50825062d9b0ea148569510e5b1cca626b36a49";
    public const string OutputHash = "65760a33a88ea2d873548a55b70a8b4c2065ee75fd0ddf2a4c90c925da0f9c02";
    static string Hash(byte[] bytes) {
        using (var h=SHA256.Create())
            return BitConverter.ToString(h.ComputeHash(bytes)).Replace("-","").ToLowerInvariant();
    }
    public const int Defaults=495;
    const int OutputSize=7596544;
    const int MaskOffset=7571968+0xf00, Checksum=416;
    public static bool Valid(int mask) {
        return mask>=0 && mask<=2047 && (mask&1855)!=0 &&
            ((mask&528)==0 || (mask&64)!=0) && ((mask&15)==0 || (mask&192)!=0);
    }
    static void Configure(byte[] image,int mask,int previous=0) {
        // Bytes 0 and 2 hold active settings, 1 and 3 hold the previous selection.
        image[MaskOffset+2]=(byte)(mask>>8);
        image[MaskOffset+3]=(byte)(previous>>8);
        image[MaskOffset+1]=(byte)previous;
        image[MaskOffset]=(byte)mask;
        // PE checksum is a folded 16-bit sum excluding its own field.
        ulong sum=0;
        for(int i=0;i<image.Length;i+=2)
            if(i!=Checksum && i!=Checksum+2) sum+=(uint)(image[i] | image[i+1]<<8);
        while(sum>65535) sum=(sum&65535)+(sum>>16);
        BitConverter.GetBytes((uint)sum+(uint)image.Length).CopyTo(image,Checksum);
    }
    public static int Installed(string path) {return ReadSelection(path,false);}
    public static int Previous(string path) {return ReadSelection(path,true);}
    static int ReadSelection(string path,bool history) {
        if(!File.Exists(path))return -1;
        if(new FileInfo(path).Length==OutputSize && (File.GetAttributes(path)&FileAttributes.ReparsePoint)==0){
            byte[] image=File.ReadAllBytes(path);
            int mask=image[MaskOffset]+256*image[MaskOffset+2], previous=image[MaskOffset+1]+256*image[MaskOffset+3];
            uint saved=BitConverter.ToUInt32(image,Checksum);
            Configure(image,mask,previous);
            if((previous==0 || Valid(previous)) && Valid(mask) && saved==BitConverter.ToUInt32(image,Checksum)){
                Configure(image,1023);
                if(Hash(image)==OutputHash)return history ? previous : mask;
            }
        }
        throw new IOException("Unrecognized tracker executable. Nothing overwritten or removed.");
    }
    static bool Ours(string path){return Installed(path)>=0;}
    public static byte[] Verify(string folder) {
        string path=Path.Combine(folder,Stock);
        if (!File.Exists(path)) throw new IOException("Choose the Warband folder containing "+Stock+".");
        if (new FileInfo(path).Length!=7571968) throw new IOException("Unsupported WSE2 executable size. Use the original x64 1.1.5.9 build.");
        byte[] image=File.ReadAllBytes(path);
        if (Hash(image)!=InputHash) throw new IOException("This WSE2 build does not match the supported x64 1.1.5.9 file. No changes made.");
        using (var r=new BinaryReader(Assembly.GetExecutingAssembly().GetManifestResourceStream("qol.delta"))) {
            Array.Resize(ref image,OutputSize);
            while (r.BaseStream.Position<r.BaseStream.Length) {
                int offset=r.ReadInt32(), n=r.ReadInt32();
                if (offset<0 || n<1 || n>4096 || offset>image.Length-n) throw new InvalidDataException();
                var part=r.ReadBytes(n);
                if (part.Length!=n) throw new EndOfStreamException();
                Buffer.BlockCopy(part,0,image,offset,n);
            }
        }
        if (Hash(image)!=OutputHash) throw new IOException("Installer integrity check failed.");
        return image;
    }
    public static void Install(string folder) {
        int prior=Installed(Path.Combine(folder,Output));
        Apply(folder,prior<0?Defaults:prior);
    }
    public static void Apply(string folder,int mask) {
        if(!Valid(mask))throw new IOException("Choose at least one feature and an available control.");
        byte[] image=Verify(folder);
        string dest=Path.Combine(folder,Output);
        int prior=Installed(dest);
        if(prior==mask)return;
        // A verified template and the previous selection reproduce the prior game settings.
        Configure(image,mask,Math.Max(0,prior));
        string tmp=dest+"."+Guid.NewGuid().ToString("N")+".tmp";
        bool made=false;
        try {
            using (var f=new FileStream(tmp,FileMode.CreateNew,FileAccess.Write,FileShare.None)) {
                made=true; f.Write(image,0,image.Length); f.Flush(true);
            }
            if (Installed(tmp)!=mask || Previous(tmp)!=Math.Max(0,prior)) throw new IOException("Written file verification failed.");
            if(prior<0) File.Move(tmp,dest);
            else {
                if(Installed(dest)!=prior) throw new IOException("Installation changed. Reopen setup.");
                File.Replace(tmp,dest,null);
            }
            made=false;
        } finally { if (made) File.Delete(tmp); }
    }
    // Keep this module edit separate from the engine mask and its undo history.
    const string Normal="ddf1df0c8c31b37bcfd9dd13cf27aeeb5b956177ba2b129dabbf8df1a20be79e";
    const string Fast="eb6c89935ad952efa994bb226202e908f1cec14b2b0284c47957fb93569b2632";
    static readonly System.Text.Encoding Bytes=System.Text.Encoding.GetEncoding(28591);
    static string Menu(string folder) {
        return Path.Combine(folder,"Modules","Pendor Enhanced","menus.txt");
    }
    static int Construction(byte[] data,out string[] lines,out int index) {
        lines=Bytes.GetString(data).Split('\n');
        index=Array.FindIndex(lines,l=>l.StartsWith("menu_center_improve ",StringComparison.Ordinal));
        if(index<0 || index+1>=lines.Length || lines.Count(l=>l.StartsWith("menu_center_improve ",StringComparison.Ordinal))!=1)return -1;
        string digest=Hash(Bytes.GetBytes(lines[index].TrimEnd('\r')+"\n"+lines[index+1].TrimEnd('\r')));
        return digest==Normal?0:digest==Fast?1:-1;
    }
    public static int Construction(string folder) {
        string file=Menu(folder);
        if(!File.Exists(file) || !File.Exists(Path.Combine(Path.GetDirectoryName(file),"module.ini")))return -1;
        string[] lines; int index;
        return Construction(File.ReadAllBytes(file),out lines,out index);
    }
    // Pendor Enhanced uses global 271 for the current center, slot 0 for
    // its type and slot 26 for player relation. Town and castle share a menu.
    static int RelationMenu(string[] lines,bool town,int target) {
        string name=town?"town":"village";
        int i=town?316:246;
        if(lines.Length<=i+1 || !lines[i].StartsWith("menu_"+name+" ",StringComparison.Ordinal))return -1;
        string original=town?"9d2bc4de9a84ebb5121f0d65dc55a03046363a21ebb2693380f1a141a8d3ce26":
                             "8af1246b2008f4b4c1646b0362dd1926db2d061cb85e215384d6c604ccc1d76c";
        string option="mno_qol_love_"+name+"  1 541 3 144115188075856143 0 "+(town?"3":"4")+
            "  CHEAT_:_Make_them_love_you  2 501 3 144115188075856143 26 99 2060 1 "+
            (town?"864691128455135389":"864691128455135354")+"  .  ";
        string leave="mno_"+name+"_leave ";
        string header=lines[i].TrimEnd('\r'), choices=lines[i+1];
        int state=choices.Contains(option+leave)?1:0;
        int n=town?28:13;
        if(!header.EndsWith(" "+(n+state),StringComparison.Ordinal))return -1;
        string prefix=header.Substring(0,header.LastIndexOf(' ')+1);
        string clean=choices.Replace(option+leave,leave);
        if(Hash(Bytes.GetBytes(prefix+n+"\n"+clean.TrimEnd('\r')))!=original)return -1;
        if(target>=0 && target!=state) {
            lines[i]=prefix+(n+target)+lines[i].Substring(header.Length);
            lines[i+1]=target==1?clean.Replace(leave,option+leave):clean;
        }
        return state;
    }
    // Bits 0 and 1 are independent module edits, separate from the engine mask.
    static int MenuState(byte[] data,out int supported) {
        string[] lines; int i;
        int days=Construction(data,out lines,out i);
        int love=RelationMenu(lines,false,-1);
        if(RelationMenu(lines,true,-1)!=love)love=-1;
        supported=(days>=0?1:0)|(love>=0?2:0);
        return (days==1?1:0)|(love==1?2:0);
    }
    public static int MenuState(string folder,out int supported) {
        supported=0;
        string file=Menu(folder);
        if(!File.Exists(file) || !File.Exists(Path.Combine(Path.GetDirectoryName(file),"module.ini")))return 0;
        return MenuState(File.ReadAllBytes(file),out supported);
    }
    static void SetMenus(string folder,int from,int to) {
        string file=Menu(folder);
        byte[] before=File.ReadAllBytes(file);
        int supported, i;
        if(MenuState(before,out supported)!=from || (to & ~supported)!=0)
            throw new IOException("Pendor menus changed. Reopen setup.");
        string[] lines;
        Construction(before,out lines,out i);
        if(((from^to)&1)!=0) {
            const string assignment="2133 2 72057594037927942 ";
            string normal=assignment+"1224979098644774917 3", fast=assignment+"1 3";
            lines[i]=(to&1)!=0 ? lines[i].Replace(normal,fast).Replace("{reg6}_days.","{reg6}_day.")
                               : lines[i].Replace(fast,normal).Replace("{reg6}_day.","{reg6}_days.");
        }
        if(((from^to)&2)!=0) {
            RelationMenu(lines,false,to>>1);
            RelationMenu(lines,true,to>>1);
        }
        byte[] after=Bytes.GetBytes(String.Join("\n",lines));
        int verified;
        if(MenuState(after,out verified)!=to || verified!=supported)throw new IOException("Menu verification failed.");
        ReplaceModule(file,before,after);
    }
    static void ReplaceModule(string file,byte[] before,byte[] after) {
        string tmp=file+"."+Guid.NewGuid().ToString("N")+".tmp";
        string backup=file+".qol-"+DateTime.UtcNow.ToString("yyyyMMdd-HHmmss-fffffff")+".bak";
        try {
            File.WriteAllBytes(tmp,after);
            if(!File.ReadAllBytes(tmp).SequenceEqual(after) || !File.ReadAllBytes(file).SequenceEqual(before))
                throw new IOException("Pendor menus changed. Reopen setup.");
            File.Replace(tmp,file,backup);
        } finally { if(File.Exists(tmp))File.Delete(tmp); }
    }
    // Personal Hunting Rifle save-safe Pendor Enhanced module integration (bit 16 in ModuleState).
    const string RifleItemId="itm_personal_hunting_rifle";
    const string AmmoItemId="itm_personal_rifle_cartridges";
    const string RifleResLine="load_mod_resource = warband_qol_rifle";
    static readonly string[] RifleSoundFiles={
        "qol_rifle_shot.wav","qol_rifle_empty.wav","qol_rifle_mag_out.wav",
        "qol_rifle_mag_in.wav","qol_rifle_reload_done.wav","qol_rifle_casing.wav"
    };
    static readonly string[] RifleSoundIds={
        "snd_qol_rifle_shot","snd_qol_rifle_empty","snd_qol_rifle_mag_out",
        "snd_qol_rifle_mag_in","snd_qol_rifle_reload_done","snd_qol_rifle_casing"
    };
    static readonly int[] RifleSoundFlags={2720,512,512,512,640,384};
    static readonly string[] RiflePsysIds={"psys_qol_rifle_flash","psys_qol_rifle_smoke","psys_qol_rifle_casing"};
    static readonly string[] RifleActionIds={"qol_rifle_recoil","qol_rifle_reload"};
    static string PendorDir(string folder){return Path.Combine(folder,"Modules","Pendor Enhanced");}
    static bool RifleSupported(string folder) {
        string d=PendorDir(folder);
        string[] req={"module.ini","item_kinds1.txt","menus.txt","sounds.txt","particle_systems.txt","actions.txt"};
        return req.All(f=>File.Exists(Path.Combine(d,f)));
    }
    public static int RifleState(string folder) {
        if(!RifleSupported(folder))return -1;
        string txt=Bytes.GetString(File.ReadAllBytes(Path.Combine(PendorDir(folder),"item_kinds1.txt")));
        return txt.Contains(" "+RifleItemId+" Personal_Hunting_Rifle ") ? 1 : 0;
    }
    static void WriteModFile(string path,string content) {
        byte[] before=File.ReadAllBytes(path);
        byte[] after=Bytes.GetBytes(content);
        if(!before.SequenceEqual(after)) ReplaceModule(path,before,after);
    }
    static string[] SplitLines(string path) {
        return Bytes.GetString(File.ReadAllBytes(path)).Replace("\r\n","\n").TrimEnd('\n').Split('\n');
    }
    static void ExtractRifleAssets(string modDir) {
        using(var raw=Assembly.GetExecutingAssembly().GetManifestResourceStream("rifle.assets"))
        using(var def=new DeflateStream(raw,CompressionMode.Decompress))
        using(var ms=new MemoryStream()) {
            def.CopyTo(ms);
            ms.Position=0;
            using(var br=new BinaryReader(ms)) {
                int count=br.ReadInt32();
                for(int i=0;i<count;i++) {
                    int plen=br.ReadInt32();
                    string rel=Encoding.UTF8.GetString(br.ReadBytes(plen)).Replace('/',Path.DirectorySeparatorChar);
                    int dlen=br.ReadInt32();
                    byte[] data=br.ReadBytes(dlen);
                    string dst=Path.Combine(modDir,rel);
                    Directory.CreateDirectory(Path.GetDirectoryName(dst));
                    File.WriteAllBytes(dst,data);
                }
            }
        }
    }
    static void RemoveRifleAssets(string modDir) {
        var rels=new List<string>{
            Path.Combine("Resource","warband_qol_rifle.brf"),
            Path.Combine("Textures","qol_hunting_rifle_diff.dds"),
            Path.Combine("Textures","qol_hunting_rifle_n.dds"),
            Path.Combine("Textures","qol_hunting_rifle_s.dds")
        };
        foreach(var s in RifleSoundFiles) rels.Add(Path.Combine("Sounds",s));
        foreach(var r in rels) { string p=Path.Combine(modDir,r); if(File.Exists(p)) File.Delete(p); }
    }
    static void PatchRifleIni(string modDir,bool enable) {
        string p=Path.Combine(modDir,"module.ini");
        var lines=SplitLines(p).ToList();
        bool has=lines.Any(l=>l.Trim()==RifleResLine);
        if(enable && !has){ if(lines.Count>0 && lines[lines.Count-1].Trim()!="")lines.Add(""); lines.Add(RifleResLine); }
        else if(!enable && has){ lines=lines.Where(l=>l.Trim()!=RifleResLine).ToList(); }
        else return;
        WriteModFile(p,String.Join("\r\n",lines)+"\r\n");
    }
    static Dictionary<string,int> PatchRifleSounds(string modDir,bool enable) {
        string p=Path.Combine(modDir,"sounds.txt");
        var lines=SplitLines(p);
        int nSamp=int.Parse(lines[1].Trim());
        var samples=lines.Skip(2).Take(nSamp).ToList();
        int nSnd=int.Parse(lines[2+nSamp].Trim());
        var sounds=lines.Skip(3+nSamp).Take(nSnd).ToList();
        var tail=lines.Skip(3+nSamp+nSnd).ToList();
        var map=new Dictionary<string,int>();
        for(int i=0;i<sounds.Count;i++){
            string tok=sounds[i].Trim().Split(' ')[0];
            if(RifleSoundIds.Contains(tok)) map[tok]=i;
        }
        if(enable) {
            if(map.Count==RifleSoundIds.Length)return map;
            var sNames=samples.Select(s=>s.Trim().Split(' ')[0]).ToList();
            for(int k=0;k<RifleSoundIds.Length;k++) {
                int sidx=sNames.IndexOf(RifleSoundFiles[k]);
                if(sidx<0){ sidx=samples.Count; samples.Add(" "+RifleSoundFiles[k]+" "+RifleSoundFlags[k]); sNames.Add(RifleSoundFiles[k]); }
                if(!map.ContainsKey(RifleSoundIds[k])){ map[RifleSoundIds[k]]=sounds.Count; sounds.Add(RifleSoundIds[k]+" "+RifleSoundFlags[k]+" 1 "+sidx+" 0 "); }
            }
        } else {
            if(map.Count==0)return map;
            while(sounds.Count>0 && RifleSoundIds.Contains(sounds[sounds.Count-1].Trim().Split(' ')[0])) sounds.RemoveAt(sounds.Count-1);
            while(samples.Count>0 && RifleSoundFiles.Contains(samples[samples.Count-1].Trim().Split(' ')[0])) samples.RemoveAt(samples.Count-1);
            map.Clear();
        }
        var outL=new List<string>{lines[0],samples.Count.ToString()};
        outL.AddRange(samples); outL.Add(sounds.Count.ToString()); outL.AddRange(sounds); outL.AddRange(tail);
        WriteModFile(p,String.Join("\r\n",outL)+"\r\n");
        return map;
    }
    static Dictionary<string,int> PatchRifleParticles(string modDir,bool enable) {
        string p=Path.Combine(modDir,"particle_systems.txt");
        var lines=SplitLines(p);
        var blocks=new List<List<string>>();
        List<string> cur=null;
        foreach(var l in lines.Skip(2)) {
            if(l.StartsWith("psys_")) { if(cur!=null)blocks.Add(cur); cur=new List<string>{l}; }
            else if(cur!=null) cur.Add(l);
        }
        if(cur!=null)blocks.Add(cur);
        var map=new Dictionary<string,int>();
        for(int i=0;i<blocks.Count;i++){ string id=blocks[i][0].Split(' ')[0]; if(RiflePsysIds.Contains(id))map[id]=i; }
        if(enable) {
            if(map.Count==RiflePsysIds.Length)return map;
            string[][] defs={
                new[]{"psys_qol_rifle_flash 530 prt_mesh_fire_2  12 0.060000 0.200000 0.000000 10.000000 0.000000 ","0.000000 0.950000   1.000000 0.000000","0.000000 1.000000   1.000000 0.900000","0.000000 0.850000   1.000000 0.550000","0.000000 0.450000   1.000000 0.150000","0.000000 0.220000   1.000000 0.420000","0.020000 0.020000 0.020000   0.000000 1.800000 0.000000   0.400000 ","40.000000 0.000000 "},
                new[]{"psys_qol_rifle_smoke 512 prtcl_dust_a  22 0.750000 0.550000 -0.150000 30.000000 1.200000 ","0.000000 0.280000   1.000000 0.000000","0.000000 0.850000   1.000000 0.780000","0.000000 0.850000   1.000000 0.780000","0.000000 0.820000   1.000000 0.760000","0.000000 0.100000   1.000000 0.360000","0.030000 0.030000 0.030000   0.000000 1.100000 0.250000   0.600000 ","15.000000 0.000000 "},
                new[]{"psys_qol_rifle_casing 256 qol_rifle_casing  1 1.800000 0.080000 1.600000 0.000000 0.000000 ","0.000000 1.000000   0.920000 1.000000","0.000000 1.000000   1.000000 1.000000","0.000000 1.000000   1.000000 1.000000","0.000000 1.000000   1.000000 1.000000","0.000000 1.000000   1.000000 1.000000","0.010000 0.010000 0.010000   -0.900000 -0.250000 2.300000   0.350000 ","320.000000 0.000000 "}
            };
            foreach(var d in defs){ string id=d[0].Split(' ')[0]; if(!map.ContainsKey(id)){ map[id]=blocks.Count; blocks.Add(d.ToList()); } }
        } else {
            if(map.Count==0)return map;
            while(blocks.Count>0 && RiflePsysIds.Contains(blocks[blocks.Count-1][0].Split(' ')[0])) blocks.RemoveAt(blocks.Count-1);
            map.Clear();
        }
        var outL=new List<string>{lines[0],blocks.Count.ToString()};
        foreach(var b in blocks) outL.AddRange(b);
        WriteModFile(p,String.Join("\r\n",outL)+"\r\n");
        return map;
    }
    static void PatchRifleActions(string modDir,bool enable) {
        string p=Path.Combine(modDir,"actions.txt");
        var lines=SplitLines(p);
        var entries=new List<List<string>>();
        List<string> cur=null;
        foreach(var l in lines.Skip(1)) {
            if(l.Length>0 && l[0]!=' ') { if(cur!=null)entries.Add(cur); cur=new List<string>{l}; }
            else if(cur!=null) cur.Add(l);
        }
        if(cur!=null)entries.Add(cur);
        var has=new HashSet<string>(entries.Select(e=>e[0].Split(' ')[0]).Where(id=>RifleActionIds.Contains(id)));
        if(enable) {
            if(has.Count==RifleActionIds.Length)return;
            if(!has.Contains("qol_rifle_recoil")) entries.Add(new List<string>{"qol_rifle_recoil 1678770176 572534794  1","  0.220000 pa_pop_shoot_musket_ani 120 131 2 0 0.0 0.0 0.0 0.0 "});
            if(!has.Contains("qol_rifle_reload")) entries.Add(new List<string>{"qol_rifle_reload 0 35651644  1","  2.500000 reload_pistol_new 60 250 4 0 0.0 0.0 0.0 0.0 "});
        } else {
            if(has.Count==0)return;
            while(entries.Count>0 && RifleActionIds.Contains(entries[entries.Count-1][0].Split(' ')[0])) entries.RemoveAt(entries.Count-1);
        }
        var outL=new List<string>{entries.Count.ToString()};
        foreach(var e in entries) outL.AddRange(e);
        WriteModFile(p,String.Join("\r\n",outL)+"\r\n");
    }
    static void PatchRifleItems(string modDir,bool enable,bool saveCompatible,Dictionary<string,int> snd,Dictionary<string,int> psys,out int rifleIdx,out int ammoIdx) {
        string p=Path.Combine(modDir,"item_kinds1.txt");
        var lines=SplitLines(p);
        var blocks=new List<List<string>>();
        List<string> cur=null;
        foreach(var l in lines.Skip(2)) {
            if(l.StartsWith(" itm_")) { if(cur!=null)blocks.Add(cur); cur=new List<string>{l}; }
            else if(cur!=null) cur.Add(l);
        }
        if(cur!=null)blocks.Add(cur);
        rifleIdx=blocks.FindIndex(b=>b[0].Trim().Split(' ')[0]==RifleItemId);
        ammoIdx=blocks.FindIndex(b=>b[0].Trim().Split(' ')[0]==AmmoItemId);
        if(enable) {
            long tagSnd=1152921504606846976L, tagPsys=1008806316530991104L;
            string trig=string.Format("-51.000000  8 600 1 {0} 700 2 2 1 721 2 1 90 1969 3 {1} 1 12 1969 3 {2} 1 10 721 2 2 12 722 2 2 5 1969 3 {3} 2 1 ",
                tagSnd|(uint)snd["snd_qol_rifle_shot"],tagPsys|(uint)psys["psys_qol_rifle_flash"],tagPsys|(uint)psys["psys_qol_rifle_smoke"],tagPsys|(uint)psys["psys_qol_rifle_casing"]);
            var rBlk=new List<string>{" "+RifleItemId+" Personal_Hunting_Rifle Personal_Hunting_Rifle 2  qol_hunting_rifle 0  qol_hunting_rifle_inv 1152921504606846976  17043729 555393482752 1 0 3.600000 0 0 0 99 30 0 115 260 95 6 380 0"," 0","1",trig,""};
            var aBlk=new List<string>{" "+AmmoItemId+" Rifle_Cartridges Rifle_Cartridges 3  qol_rifle_cartridge 0  qol_rifle_bullet_fly 2305843009213693952  qol_rifle_cartridge 1152921504606846976  17039378 0 1 0 1.200000 0 0 0 0 0 0 0 0 5 120 286 0"," 0","0",""};
            if(rifleIdx>=0) blocks[rifleIdx]=rBlk; else { rifleIdx=blocks.Count; blocks.Add(rBlk); }
            if(ammoIdx>=0) blocks[ammoIdx]=aBlk; else { ammoIdx=blocks.Count; blocks.Add(aBlk); }
        } else if(saveCompatible) {
            if(rifleIdx<0 && ammoIdx<0) return;
            var rStub=new List<string>{" "+RifleItemId+" Personal_Hunting_Rifle_(Disabled) Personal_Hunting_Rifle_(Disabled) 1  invalid_item 0  0 0 1 0 0.000000 0 0 0 0 0 0 0 0 0 0 0 0"," 0","0",""};
            var aStub=new List<string>{" "+AmmoItemId+" Rifle_Cartridges_(Disabled) Rifle_Cartridges_(Disabled) 1  invalid_item 0  0 0 1 0 0.000000 0 0 0 0 0 0 0 0 0 0 0 0"," 0","0",""};
            if(rifleIdx>=0) blocks[rifleIdx]=rStub;
            if(ammoIdx>=0) blocks[ammoIdx]=aStub;
        } else {
            while(blocks.Count>0 && (blocks[blocks.Count-1][0].Trim().Split(' ')[0]==RifleItemId || blocks[blocks.Count-1][0].Trim().Split(' ')[0]==AmmoItemId))
                blocks.RemoveAt(blocks.Count-1);
            rifleIdx=ammoIdx=-1;
        }
        var outL=new List<string>{lines[0],blocks.Count.ToString()};
        foreach(var b in blocks) outL.AddRange(b);
        WriteModFile(p,String.Join("\r\n",outL)+"\r\n");
    }
    static void PatchRifleCampMenu(string modDir,bool enable,int rifleIdx,int ammoIdx) {
        string p=Path.Combine(modDir,"menus.txt");
        var lines=SplitLines(p);
        int i=Array.FindIndex(lines,l=>l.StartsWith("menu_camp ",StringComparison.Ordinal));
        if(i<0 || i+1>=lines.Length) throw new IOException("menu_camp not found in Pendor menus.txt.");
        int sp=lines[i].LastIndexOf(' ');
        int n=int.Parse(lines[i].Substring(sp+1));
        string choices=lines[i+1];
        foreach(var opt in new[]{"mno_qol_rifle_claim","mno_qol_rifle_remove"}) {
            var rx=new Regex(" "+opt+"  .*?  \\. ");
            int hits=rx.Matches(choices).Count;
            if(hits>0){ choices=rx.Replace(choices,""); n-=hits; }
        }
        if(enable) {
            long itmR=288230376151711744L|(uint)rifleIdx, itmA=288230376151711744L|(uint)ammoIdx;
            const string trp="360287970189639680", loc="1224979098644774912";
            string claim=" mno_qol_rifle_claim  4 2147483798 1 "+itmR+" 2147483799 2 "+trp+" "+itmR+
                " 2167 2 "+loc+" "+trp+" 30 2 "+loc+" 2  CHEAT_:_Acquire_Personal_Hunting_Rifle  3 "+
                "1530 3 "+trp+" "+itmR+" 0 1530 3 "+trp+" "+itmA+" 0 2040 0  . ";
            string rem=" mno_qol_rifle_remove  4 1073741974 1 "+itmR+" 1073741975 2 "+trp+" "+itmR+
                " 1073741974 1 "+itmA+" 151 2 "+trp+" "+itmA+"  Safely_Remove_Personal_Hunting_Rifle  5 "+
                "1531 2 "+trp+" "+itmR+" 1531 2 "+trp+" "+itmR+" 1531 2 "+trp+" "+itmA+" 1531 2 "+trp+" "+itmA+" 2040 0  . ";
            const string anchor=" mno_camp_action_1 ";
            int pos=choices.IndexOf(anchor,StringComparison.Ordinal);
            if(pos<0) throw new IOException("menu_camp anchor not found.");
            choices=choices.Substring(0,pos)+claim+rem+choices.Substring(pos);
            n+=2;
        }
        lines[i]=lines[i].Substring(0,sp+1)+n;
        lines[i+1]=choices;
        WriteModFile(p,String.Join("\r\n",lines)+"\r\n");
    }
    static void SetRifle(string folder,bool enable,bool saveCompatible=true) {
        string d=PendorDir(folder);
        if(enable) {
            ExtractRifleAssets(d);
            PatchRifleIni(d,true);
            var snd=PatchRifleSounds(d,true);
            var psys=PatchRifleParticles(d,true);
            PatchRifleActions(d,true);
            int rIdx,aIdx;
            PatchRifleItems(d,true,saveCompatible,snd,psys,out rIdx,out aIdx);
            PatchRifleCampMenu(d,true,rIdx,aIdx);
        } else {
            PatchRifleCampMenu(d,false,-1,-1);
            int rIdx,aIdx;
            PatchRifleItems(d,false,saveCompatible,null,null,out rIdx,out aIdx);
            PatchRifleActions(d,false);
            PatchRifleParticles(d,false);
            PatchRifleSounds(d,false);
            PatchRifleIni(d,false);
            RemoveRifleAssets(d);
        }
    }
    static string DialogFile(string folder) {
        return Path.Combine(folder,"Modules","Pendor Enhanced","conversation.txt");
    }
    // Insert before any uncounted tail, preserving both known Pendor editions.
    // Never make the cheat the sole (implicitly selected) reply in a conversation.
    static string WithDialogue(string original,int count) {
        var lines=original.Split('\n');
        var entries=lines.Skip(2).Take(count).Select(l=>l.Split(new[]{' '},5,StringSplitOptions.RemoveEmptyEntries));
        var added=new System.Text.StringBuilder();
        int n=0;
        foreach(var group in entries.GroupBy(t=>int.Parse(t[2]))) {
            int id=group.Key;
            if(id==0)continue;
            var answers=group.Where(t=>(int.Parse(t[1])&65536)!=0).ToArray();
            if(answers.Length<2)continue;
            // Lord exits are exhaustive (prisoner, positive or negative relation).
            // Other hubs must have an unconditional reply for this speaker.
            var exit=answers.FirstOrDefault(t=>t[3]=="0" && t[1]=="69631");
            if(exit==null)exit=answers.FirstOrDefault(t=>t[3]=="0" && (int.Parse(t[1])&~4095)==65536);
            if(exit==null && id!=475)continue;
            if(group.Count()!=answers.Length && id!=991)continue;
            string flags=exit==null?"69631":exit[1];
            int reply=2000+id;
            // 2200 reads the actual speaker. 1507 excludes shared ordinary troop templates.
            const string speaker="1224979098644774912";
            string guard="2200 1 "+speaker+" 32 2 "+speaker+" 0 1507 1 "+speaker;
            added.Append("dlga_qol_like_"+id+":qol_reply_"+id+" "+flags+" "+id+" 3 "+guard+
                " CHEAT_:_Make_them_love_you "+reply+" 4 "+guard+" 500 3 "+speaker+" 22 99 NO_VOICEOVER\r\n");
            // Recompute the cached relation and refresh the panel only if this
            // character owns it. Return to the same choices without closing.
            added.Append("dlga_qol_reply_"+id+":qol_like_"+id+" 4095 "+reply+
                " 0 [Personal_relation_set_to_99.] "+id+" 7 2200 1 "+speaker+
                " 4 0 31 2 "+speaker+" 144115188075855892 1 2 936748722493063441 "+speaker+
                " 2133 2 144115188075855895 72057594037927936 1 1 936748722493063305 3 0 NO_VOICEOVER\r\n");
            n+=2;
        }
        lines[1]=(count+n)+"\r";
        lines[count+2]=added.ToString()+lines[count+2];
        return String.Join("\n",lines);
    }
    // Keep an extra space between numeric tokens on the repaired line so a
    // pre-existing manual fix can never be mistaken for one to roll back.
    const string BrokenLine="dlga_villages_up2:close_window 4095 1876 ";
    const string FixedLine="dlga_villages_up2:close_window 4095  1885 ";
    const string BrokenHash="779794f347ca5ad51f45ce7b735d0599912e88e55322022b3600fe5b35f0afbf";
    const string ManualHash="f2790fa028c1c90a9f3fa129bbe7a7d54bf55522d12502870e590ed6c9ed5be2";
    static string RenderDialogue(string original,int state) {
        if((state&8)!=0)original=original.Replace("\r\n4303\r\n","\r\n4308\r\n").Replace(BrokenLine,FixedLine);
        return (state&4)==0?original:WithDialogue(original,original.StartsWith("dialogsfile version 2\r\n4308\r\n",StringComparison.Ordinal)?4308:4303);
    }
    static int Dialogue(byte[] bytes,out string original,out bool repairable) {
        original=null; repairable=false;
        string text=Bytes.GetString(bytes);
        string[] lines=text.Split('\n');
        if(lines.Length<4311 || lines[0]!="dialogsfile version 2\r")return -1;
        int count;
        if(!int.TryParse(lines[1],out count))return -1;
        int baseCount=count-(lines.Length-4311);
        if(baseCount!=4308 && baseCount!=4303)return -1;
        string[] clean=lines.Take(baseCount+2).Concat(lines.Skip(count+2)).ToArray();
        clean[1]=baseCount+"\r";
        original=String.Join("\n",clean);
        int state=count==baseCount?0:4;
        if(original.Contains(FixedLine)){
            original=original.Replace("\r\n4308\r\n","\r\n4303\r\n").Replace(FixedLine,BrokenLine);
            state|=8;
        }
        string digest=Hash(Bytes.GetBytes(original));
        repairable=digest==BrokenHash;
        if(!repairable && digest!=ManualHash)return -1;
        return text==RenderDialogue(original,state)?state:-1;
    }
    public static int ModuleState(string folder,out int supported) {
        int state=MenuState(folder,out supported);
        int rifle=RifleState(folder);
        if(rifle>=0){ supported|=16; if(rifle==1)state|=16; }
        string file=DialogFile(folder);
        if(!File.Exists(file))return state;
        string original; bool repairable;
        int enabled=Dialogue(File.ReadAllBytes(file),out original,out repairable);
        if(enabled<0)return state;
        if(repairable)supported|=8;
        string scripts=Path.Combine(Path.GetDirectoryName(file),"scripts.txt");
        if((enabled&4)!=0 || (File.Exists(scripts) &&
            Hash(File.ReadAllBytes(scripts))=="c5cc44062f513811bf81bbb5bc68f1ab90044b8d0488c91e01bb9d757e2a88ca"))supported|=4;
        return state|enabled;
    }
    static void SetDialogue(string folder,int from,int to) {
        string file=DialogFile(folder), original; bool repairable;
        byte[] before=File.ReadAllBytes(file);
        if(Dialogue(before,out original,out repairable)!=(from&12))throw new IOException("Dialogue changed. Reopen setup.");
        byte[] after=Bytes.GetBytes(RenderDialogue(original,to));
        if(Dialogue(after,out original,out repairable)!=(to&12))throw new IOException("Dialogue verification failed.");
        ReplaceModule(file,before,after);
    }
    static void SetModule(string folder,int from,int to) {
        int supported;
        if(ModuleState(folder,out supported)!=from || (to & ~supported)!=0)
            throw new IOException("Pendor files changed. Reopen setup.");
        bool dialogue=((from^to)&12)!=0;
        bool menus=((from^to)&3)!=0;
        bool rifle=((from^to)&16)!=0;
        if(dialogue)SetDialogue(folder,from,to);
        try {
            if(menus)SetMenus(folder,from&3,to&3);
            try { if(rifle)SetRifle(folder,(to&16)!=0,true); }
            catch { if(menus)SetMenus(folder,to&3,from&3); throw; }
        } catch { if(dialogue)SetDialogue(folder,to,from); throw; }
    }
    public static void Change(string folder,int mask,int from,int to) {
        if(from==to){Apply(folder,mask);return;}
        Verify(folder);
        SetModule(folder,from,to);
        try { Apply(folder,mask); }
        catch { SetModule(folder,to,from); throw; }
    }
    public static void Remove(string folder) {
        string dest=Path.Combine(folder,Output);
        if (!Ours(dest)) throw new IOException("No matching portable installation here. Nothing removed.");
        int supported, state=ModuleState(folder,out supported);
        if(state!=0)SetModule(folder,state,0);
        try { File.Delete(dest); }
        catch { if(state!=0)SetModule(folder,0,state); throw; }
    }
    public static System.Diagnostics.ProcessStartInfo LaunchInfo(string folder,string module) {
        string game=Path.Combine(folder,Output);
        if(!Ours(game)) throw new IOException("Install the tracker copy first.");
        if(!Modules(folder).Contains(module)) throw new IOException("Choose an installed module.");
        return new System.Diagnostics.ProcessStartInfo(game,"--module \""+module+"\" --no-intro") {
            WorkingDirectory=folder, UseShellExecute=false
        };
    }
    public static string Shortcut(string folder,string module,string desktop) {
        string name="Warband QoL Tracker - "+module+".lnk";
        string path=Path.Combine(desktop,name);
        var launch=LaunchInfo(folder,module);

        dynamic shell=Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
        dynamic link=shell.CreateShortcut(path);
        if(File.Exists(path)) {
            if(String.Equals((string)link.TargetPath,Path.Combine(folder,Output),StringComparison.OrdinalIgnoreCase)
                && link.Arguments==launch.Arguments && link.WorkingDirectory==folder) return name;
            throw new IOException("Installed. An unrelated shortcut has this name and was left untouched.");
        }
        link.TargetPath=Path.Combine(folder,Output);
        link.WorkingDirectory=folder;
        link.Arguments=launch.Arguments;
        link.Description="Warband QoL Tracker";
        link.Save();
        return name;
    }
    public static string[] Modules(string folder) {
        string dir=Path.Combine(folder,"Modules");
        return Directory.Exists(dir) ? Directory.GetDirectories(dir).Where(p=>File.Exists(Path.Combine(p,"module.ini")))
            .Select(p=>Path.GetFileName(p)).OrderBy(n=>n).ToArray() : new string[0];
    }
}
class Setup : Form {
    TextBox folder=new TextBox();
    ComboBox modules=new ComboBox();
    Label status=new Label();
    Button install=new Button(), shortcut=new Button(), remove=new Button();
    string path;
    T Place<T>(T c,string title,int x,int y,int w,int h) where T:Control {
        c.Text=title; c.SetBounds(x,y,w,h); Controls.Add(c); return c;
    }
    void Report(string message,bool ok) {
        status.Text=message;
        status.ForeColor=ok?Color.FromArgb(32,92,70):Color.FromArgb(148,52,32);
    }
    CheckBox[] options=new CheckBox[10];
    CheckBox build=new CheckBox();
    CheckBox love=new CheckBox();
    CheckBox personal=new CheckBox();
    CheckBox steward=new CheckBox();
    CheckBox rifle=new CheckBox();
    int menuState;
    int SelectedMenus(){return (build.Checked?1:0)|(love.Checked?2:0)|(personal.Checked?4:0)|(steward.Checked?8:0)|(rifle.Checked?16:0);}
    bool ready, loading;
    int current=-1,previous;
    Button play=new Button(), undo=new Button();
    Label count=new Label();
    int Mask() {
        int mask=0;
        for(int i=0;i<10;i++)if(options[i].Checked) mask|=1<<i;
        if(rifle.Checked) mask|=1024;
        return mask;
    }
    void UpdateChoices() {
        int mask=Mask();
        bool changed=SelectedMenus()!=menuState;
        count.Text=(options.Take(6).Count(c=>c.Checked)+(options[8].Checked?1:0)+(options[9].Checked?1:0))+" of 8 tracker tools";
        install.Enabled=ready && Package.Valid(mask) && (mask!=current || changed);
        play.Enabled=shortcut.Enabled=ready && mask==current && !changed;
        undo.Enabled=ready && previous>0;
        if(!ready)return;
        if((mask&831)==0) Report("Select at least one feature to install.",false);
        else if(!Package.Valid(mask)) Report("Enable buttons or hotkeys for the selected actions.",false);
        else if(changed) Report("Setup will back up each affected Pendor file before applying changes.",true);
        else if(current==mask) Report("Installed. Choose Play or add an optional desktop shortcut.",true);
        else Report("Tracker options apply to all modules launched with this copy.",true);
    }
    void SelectMask(int mask) {
        loading=true;
        for(int i=0;i<10;i++)options[i].Checked=(mask&(1<<i))!=0;
        loading=false;
        UpdateChoices();
    }
    void Choice(int i,string title,int x,int y) {
        var c=options[i]=Place(new CheckBox(),title,x,y,305,28);
        c.Name="option"+i;
        c.CheckedChanged+=delegate {
            if(loading)return;
            if((i==4 || i==9) && c.Checked)options[6].Checked=true;
            if(i==6 && !c.Checked){options[4].Checked=false;options[9].Checked=false;}
            UpdateChoices();
        };
    }
    void Heading(string text,int x,int y) {
        var l=Place(new Label(),text,x,y,300,22);
        l.ForeColor=Color.FromArgb(111,75,35);
        l.Font=new Font(Font,FontStyle.Bold);
    }
    void RefreshFolder() {
        ready=play.Enabled=undo.Enabled=install.Enabled=shortcut.Enabled=remove.Enabled=false;
        menuState=0;
        steward.Enabled=steward.Checked=false;
        personal.Enabled=personal.Checked=false;
        love.Enabled=love.Checked=false;
        build.Enabled=build.Checked=false;
        rifle.Enabled=rifle.Checked=false;
        modules.Items.Clear();
        install.Text="Install";
        try {
            path=Path.GetFullPath(folder.Text.Trim().Trim('"'));
            int prior=Package.Installed(Path.Combine(path,Package.Output));
            current=prior;
            previous=prior>=0?Package.Previous(Path.Combine(path,Package.Output)):0;
            remove.Enabled=prior>=0;
            if(remove.Enabled)install.Text="Apply changes";
            modules.Items.AddRange(Package.Modules(path));
            if (modules.Items.Count>0) modules.SelectedIndex=Math.Max(0,modules.FindStringExact("Pendor Enhanced"));
            Package.Verify(path);
            ready=modules.SelectedIndex>=0;
            shortcut.Enabled=ready && remove.Enabled;
            int supported;
            menuState=Package.ModuleState(path,out supported);
            steward.Enabled=ready && (supported&8)!=0;
            steward.Checked=(menuState&8)!=0;
            personal.Enabled=ready && (supported&4)!=0;
            personal.Checked=(menuState&4)!=0;
            build.Enabled=ready && (supported&1)!=0;
            love.Enabled=ready && (supported&2)!=0;
            build.Checked=(menuState&1)!=0;
            love.Checked=(menuState&2)!=0;
            rifle.Enabled=ready && (supported&16)!=0;
            rifle.Checked=(menuState&16)!=0;
            SelectMask(prior<0?Package.Defaults:prior);
            if(!ready)Report("No modules found. Check the Modules folder.",false);
        } catch(Exception e) {Report(e.Message,false);}
    }
    void AddLink() {
        string name=Package.Shortcut(path,(string)modules.SelectedItem,Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory));
        Report("Installed and verified. Launch "+Path.GetFileNameWithoutExtension(name)+" from your desktop.",true);
    }
    public Setup() {
        Text="Warband QoL Tracker";
        Font=new Font("Segoe UI",10);
        AutoScaleDimensions=new SizeF(96,96);
        AutoScaleMode=AutoScaleMode.Dpi;
        StartPosition=FormStartPosition.CenterScreen;
        FormBorderStyle=FormBorderStyle.FixedDialog; MaximizeBox=false;
        BackColor=Color.FromArgb(249,247,241);
        ClientSize=new Size(694,710);
        AutoScroll=true;
        Place(new Label(),"Warband QoL",24,14,340,42).Font=new Font("Georgia",21,FontStyle.Bold);
        Place(new Label(),"Warband 1.174   /   WSE2 x64 1.1.5.9",392,25,280,25).TextAlign=ContentAlignment.TopRight;
        Place(new Label(),"Game folder",26,72,124,26);
        Place(folder,"",154,69,410,28);
        var browse=Place(new Button(),"Browse...",574,66,94,32);
        Place(new Label(),"Launch module",26,111,125,26);
        Place(modules,"",154,108,514,30).DropDownStyle=ComboBoxStyle.DropDownList;
        Place(undo,"Previous settings",173,154,163,32);
        Place(count,"",26,161,145,26).Font=new Font(Font,FontStyle.Bold);
        Place(new Button(),"Select all",344,154,100,32).Click+=delegate {SelectMask(1023);};
        Place(new Button(),"Clear all",452,154,100,32).Click+=delegate {SelectMask(192);};
        Place(new Button(),"Defaults",560,154,108,32).Click+=delegate {SelectMask(Package.Defaults);};
        Heading("Inventory and map",26,203);
        Choice(0,"Loot All   /   F8",26,229);
        Choice(5,"Ctrl + drag to transfer items",26,259);
        Choice(8,"Quest markers   /   F5 givers, F6 targets",26,289);
        var note=Place(new Label(),"Inventory left panel discards items on exit.",27,318,315,24);
        note.Font=new Font("Segoe UI",9);
        Heading("Party management",362,203);
        Choice(1,"Upgrade All   /   F7",362,229);
        Choice(2,"Recruit All rescued troops   /   F9",362,259);
        Choice(3,"Capture All prisoners   /   F10",362,289);
        Heading("Controls",26,347);
        Choice(6,"Show in-game buttons",26,372);
        Choice(7,"Enable F5 to F10 hotkeys",26,402);
        Heading("Cheats",362,347);
        Choice(4,"Cheat XP   /   button only",362,372);
        Choice(9,"Max Stats   /   companions only",362,402);
        Place(new Label(),"Both cheats need buttons and persist in saves.",363,432,315,23).Font=new Font("Segoe UI",9);
        Place(build,"One-day construction and repairs",26,474,303,28);
        Heading("Pendor Enhanced",26,453);
        Place(love,"Fiefs   /   99 relation",362,474,306,28);
        Place(personal,"Characters   /   99 personal relation",26,502,306,27);
        Place(steward,"Fix stuck steward building dialogue",362,502,306,27);
        Place(rifle,"Personal Hunting Rifle — Exclusive semi-automatic cheat weapon",26,530,642,27);
        rifle.Name="rifle";
        rifle.CheckedChanged+=delegate {if(!loading)UpdateChoices();};
        steward.Name="steward";
        steward.CheckedChanged+=delegate {if(!loading)UpdateChoices();};
        personal.Name="personal";
        personal.CheckedChanged+=delegate {if(!loading)UpdateChoices();};
        love.Name="love";
        love.CheckedChanged+=delegate {if(!loading)UpdateChoices();};
        build.Name="oneDay";
        build.CheckedChanged+=delegate {if(!loading)UpdateChoices();};
        Place(status,"",26,563,642,39);
        Place(install,"Install",26,602,168,42);
        Place(play,"Play",204,602,131,42);
        install.BackColor=Color.FromArgb(33,74,63); install.ForeColor=Color.White; install.FlatStyle=FlatStyle.Flat;
        Place(shortcut,"Add shortcut",345,602,168,42);
        Place(remove,"Uninstall",523,602,145,42);
        Place(new Label(),"Close Warband before applying changes. Pendor changes affect all launchers. Uninstall uses save-compatible stubs for rifle saves.",26,654,642,46).Font=new Font("Segoe UI",9);
        SelectMask(Package.Defaults);
        browse.Click+=delegate {using(var dialog=new FolderBrowserDialog()){
            dialog.ShowNewFolderButton=false;
            if(dialog.ShowDialog()==DialogResult.OK)folder.Text=dialog.SelectedPath;
        }};
        folder.TextChanged+=delegate {RefreshFolder();};
        undo.Click+=delegate {SelectMask(previous);};
        install.Click+=delegate {
            try {
                int mask=Mask();
                int next=SelectedMenus();
                Package.Change(path,mask,menuState,next);
                menuState=next;
                previous=Package.Previous(Path.Combine(path,Package.Output));
                current=mask;
                remove.Enabled=true;
                install.Text="Apply changes";
                UpdateChoices();
            } catch(Exception e){Report(e.Message,false);}
        };
        play.Click+=delegate {
            try {
                var info=Package.LaunchInfo(path,(string)modules.SelectedItem);
                if(Package.Installed(info.FileName)!=Mask())throw new IOException("Settings changed. Reopen setup.");
                using(var game=System.Diagnostics.Process.Start(info)) { Close(); }
            } catch(Exception e){Report(e.Message,false);}
        };
        shortcut.Click+=delegate {try{AddLink();}catch(Exception e){Report(e.Message,false);} };
        remove.Click+=delegate {
            if(MessageBox.Show("Remove "+Package.Output+" and revert recognized Pendor edits?\nDelete its desktop shortcuts manually.","Uninstall tracker copy",MessageBoxButtons.YesNo)!=DialogResult.Yes)return;
            try{Package.Remove(path);RefreshFolder();Report("Tracker executable removed. You can delete its desktop shortcuts.",true);}catch(Exception e){Report(e.Message,false);}
        };
        string[] candidates={Application.StartupPath,Environment.CurrentDirectory,@"C:\Games\Mount and Blade - Warband",
            Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFilesX86),@"Steam\steamapps\common\MountBlade Warband")};
        folder.Text=candidates.FirstOrDefault(x=>File.Exists(Path.Combine(x,Package.Stock)))??Application.StartupPath;
    }
    [STAThread] static int Main(string[] args) {
        if(args.Length==0){Application.EnableVisualStyles();Application.Run(new Setup());return 0;}
        if(args.Length!=2)return 2;
        try {
            string folder=Path.GetFullPath(args[1]);
            switch(args[0]){
                case "--verify":Package.Verify(folder);break;
                case "--install":Package.Install(folder);break;
                case "--uninstall":Package.Remove(folder);break;
                default:return 2;
            }
            return 0;
        }catch(Exception){return 1;}
    }
}
