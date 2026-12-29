using System;
using System.IO;
using System.Drawing;
using System.Windows.Forms;
using System.Security.Cryptography;
using System.Reflection;
using System.Linq;

static class Package {
    public const string Stock = "mb_warband_wse2_x64.exe";
    public const string Output = "mb_warband_wse2_x64_QoL_Tracker.exe";
    public const string InputHash = "4cb88059839688ceac4f2b36c50825062d9b0ea148569510e5b1cca626b36a49";
    public const string OutputHash = "c9c0b23ea3c14cfd5d85233b61c0d7cf5145e414974eecda761c078bb7e2e7ee";
    static string Hash(byte[] bytes) {
        using (var h=SHA256.Create())
            return BitConverter.ToString(h.ComputeHash(bytes)).Replace("-","").ToLowerInvariant();
    }
    public const int Defaults=495;
    const int MaskOffset=7571968+0xf00, Checksum=416;
    public static bool Valid(int mask) {
        return mask>=0 && mask<=1023 && (mask&831)!=0 &&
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
        if(new FileInfo(path).Length==7588352 && (File.GetAttributes(path)&FileAttributes.ReparsePoint)==0){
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
            Array.Resize(ref image,7588352);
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
        string tmp=file+"."+Guid.NewGuid().ToString("N")+".tmp";
        string backup=file+".qol-"+DateTime.UtcNow.ToString("yyyyMMdd-HHmmss-fffffff")+".bak";
        try {
            File.WriteAllBytes(tmp,after);
            if(!File.ReadAllBytes(tmp).SequenceEqual(after) || !File.ReadAllBytes(file).SequenceEqual(before))
                throw new IOException("Pendor menus changed. Reopen setup.");
            File.Replace(tmp,file,backup);
        } finally { if(File.Exists(tmp))File.Delete(tmp); }
    }
    public static void Change(string folder,int mask,int from,int to) {
        if(from==to){Apply(folder,mask);return;}
        Verify(folder);
        SetMenus(folder,from,to);
        try { Apply(folder,mask); }
        catch { SetMenus(folder,to,from); throw; }
    }
    public static void Remove(string folder) {
        string dest=Path.Combine(folder,Output);
        if (!Ours(dest)) throw new IOException("No matching portable installation here. Nothing removed.");
        int supported, state=MenuState(folder,out supported);
        if(state!=0)SetMenus(folder,state,0);
        try { File.Delete(dest); }
        catch { if(state!=0)SetMenus(folder,0,state); throw; }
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
    int menuState;
    int SelectedMenus(){return (build.Checked?1:0)|(love.Checked?2:0);}
    bool ready, loading;
    int current=-1,previous;
    Button play=new Button(), undo=new Button();
    Label count=new Label();
    int Mask() {
        int mask=0;
        for(int i=0;i<10;i++)if(options[i].Checked) mask|=1<<i;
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
        else if(changed) Report("Setup will back up Pendor Enhanced menus.txt and apply the selected module cheats.",true);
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
        love.Enabled=love.Checked=false;
        build.Enabled=build.Checked=false;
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
            menuState=Package.MenuState(path,out supported);
            build.Enabled=ready && (supported&1)!=0;
            love.Enabled=ready && (supported&2)!=0;
            build.Checked=(menuState&1)!=0;
            love.Checked=(menuState&2)!=0;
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
        ClientSize=new Size(694,655);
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
        Place(love,"Make them love you   /   99 relation",362,474,306,28);
        love.Name="love";
        love.CheckedChanged+=delegate {if(!loading)UpdateChoices();};
        build.Name="oneDay";
        build.CheckedChanged+=delegate {if(!loading)UpdateChoices();};
        Place(status,"",26,504,642,39);
        Place(install,"Install",26,543,168,42);
        Place(play,"Play",204,543,131,42);
        install.BackColor=Color.FromArgb(33,74,63); install.ForeColor=Color.White; install.FlatStyle=FlatStyle.Flat;
        Place(shortcut,"Add shortcut",345,543,168,42);
        Place(remove,"Uninstall",523,543,145,42);
        Place(new Label(),"Close Warband before applying changes. Pendor cheats edit menus.txt for all launchers. Saved relations persist after removal.",26,597,642,46).Font=new Font("Segoe UI",9);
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
            if(MessageBox.Show("Remove "+Package.Output+" and revert recognized Pendor menu edits?\nDelete its desktop shortcuts manually.","Uninstall tracker copy",MessageBoxButtons.YesNo)!=DialogResult.Yes)return;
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
