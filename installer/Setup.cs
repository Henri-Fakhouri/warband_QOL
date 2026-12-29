using System;
using System.IO;
using System.Drawing;
using System.Windows.Forms;
using System.Security.Cryptography;
using System.Reflection;
using System.Linq;

static class Package {
    public const string Stock = "mb_warband_wse2_x64.exe";
    public const string Output = "mb_warband_wse2_x64_QoL_Custom.exe";
    public const string InputHash = "4cb88059839688ceac4f2b36c50825062d9b0ea148569510e5b1cca626b36a49";
    public const string OutputHash = "35ff5a9e26f3ea8d4d87f2cd070bb7d32456e3a20cd600125d83b55495713ae3";
    static string Hash(byte[] bytes) {
        using (var h=SHA256.Create())
            return BitConverter.ToString(h.ComputeHash(bytes)).Replace("-","").ToLowerInvariant();
    }
    public const int Defaults=239;
    const int MaskOffset=7571968+0xf00, Checksum=416;
    public static bool Valid(int mask) {
        return mask>=0 && mask<=255 && (mask&63)!=0 &&
            ((mask&16)==0 || (mask&64)!=0) && ((mask&15)==0 || (mask&192)!=0);
    }
    static void Configure(byte[] image,int mask) {
        image[MaskOffset]=(byte)mask;
        // PE checksum is a folded 16-bit sum excluding its own field.
        ulong sum=0;
        for(int i=0;i<image.Length;i+=2)
            if(i!=Checksum && i!=Checksum+2) sum+=(uint)(image[i] | image[i+1]<<8);
        while(sum>65535) sum=(sum&65535)+(sum>>16);
        BitConverter.GetBytes((uint)sum+(uint)image.Length).CopyTo(image,Checksum);
    }
    public static int Installed(string path) {
        if(!File.Exists(path))return -1;
        if(new FileInfo(path).Length==7579648 && (File.GetAttributes(path)&FileAttributes.ReparsePoint)==0){
            byte[] image=File.ReadAllBytes(path);
            int mask=image[MaskOffset];
            uint saved=BitConverter.ToUInt32(image,Checksum);
            Configure(image,mask);
            if(Valid(mask) && saved==BitConverter.ToUInt32(image,Checksum)){
                Configure(image,255);
                if(Hash(image)==OutputHash)return mask;
            }
        }
        throw new IOException("Unrecognized custom executable. Nothing overwritten or removed.");
    }
    static bool Ours(string path){return Installed(path)>=0;}
    public static byte[] Verify(string folder) {
        string path=Path.Combine(folder,Stock);
        if (!File.Exists(path)) throw new IOException("Choose the Warband folder containing "+Stock+".");
        if (new FileInfo(path).Length!=7571968) throw new IOException("Unsupported WSE2 executable size. Use the original x64 1.1.5.9 build.");
        byte[] image=File.ReadAllBytes(path);
        if (Hash(image)!=InputHash) throw new IOException("This WSE2 build does not match the supported x64 1.1.5.9 file. No changes made.");
        using (var r=new BinaryReader(Assembly.GetExecutingAssembly().GetManifestResourceStream("qol.delta"))) {
            Array.Resize(ref image,7579648);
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
        Configure(image,mask);
        string dest=Path.Combine(folder,Output);
        int prior=Installed(dest);
        if(prior==mask)return;
        string tmp=dest+"."+Guid.NewGuid().ToString("N")+".tmp";
        bool made=false;
        try {
            using (var f=new FileStream(tmp,FileMode.CreateNew,FileAccess.Write,FileShare.None)) {
                made=true; f.Write(image,0,image.Length); f.Flush(true);
            }
            if (Installed(tmp)!=mask) throw new IOException("Written file verification failed.");
            if(prior<0) File.Move(tmp,dest);
            else {
                if(Installed(dest)!=prior) throw new IOException("Installation changed. Reopen setup.");
                File.Replace(tmp,dest,dest+"."+Guid.NewGuid().ToString("N")+".bak");
            }
            made=false;
        } finally { if (made) File.Delete(tmp); }
    }
    public static void Remove(string folder) {
        string dest=Path.Combine(folder,Output);
        if (!Ours(dest)) throw new IOException("No matching portable installation here. Nothing removed.");
        File.Delete(dest);
    }
    public static string Shortcut(string folder,string module,string desktop) {
        string name="Warband QoL Custom - "+module+".lnk";
        string path=Path.Combine(desktop,name);
        if (!Ours(Path.Combine(folder,Output))) throw new IOException("Install the portable copy first.");
        if (!Modules(folder).Contains(module)) throw new IOException("Choose an installed module.");

        dynamic shell=Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
        dynamic link=shell.CreateShortcut(path);
        if(File.Exists(path)) {
            if(String.Equals((string)link.TargetPath,Path.Combine(folder,Output),StringComparison.OrdinalIgnoreCase)
                && link.Arguments=="--module \""+module+"\" --no-intro" && link.WorkingDirectory==folder) return name;
            throw new IOException("Installed. An unrelated shortcut has this name and was left untouched.");
        }
        link.TargetPath=Path.Combine(folder,Output);
        link.WorkingDirectory=folder;
        link.Arguments="--module \""+module+"\" --no-intro";
        link.Description="Warband QoL Custom";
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
    CheckBox[] options=new CheckBox[8];
    bool ready, loading;
    Label count=new Label();
    int Mask() {
        int mask=0;
        for(int i=0;i<8;i++)if(options[i].Checked) mask|=1<<i;
        return mask;
    }
    void UpdateChoices() {
        int mask=Mask();
        count.Text=options.Take(6).Count(c=>c.Checked)+" of 6 selected";
        install.Enabled=ready && Package.Valid(mask);
        if(!ready)return;
        if((mask&63)==0) Report("Select at least one feature to install.",false);
        else if(!Package.Valid(mask)) Report("Enable buttons or hotkeys for the selected actions.",false);
        else Report("Ready. Settings apply to every module launched with this custom copy.",true);
    }
    void SelectMask(int mask) {
        loading=true;
        for(int i=0;i<8;i++)options[i].Checked=(mask&(1<<i))!=0;
        loading=false;
        UpdateChoices();
    }
    void Choice(int i,string title,int x,int y) {
        var c=options[i]=Place(new CheckBox(),title,x,y,305,28);
        c.Name="option"+i;
        c.CheckedChanged+=delegate {
            if(loading)return;
            if(i==4 && c.Checked)options[6].Checked=true;
            if(i==6 && !c.Checked)options[4].Checked=false;
            UpdateChoices();
        };
    }
    void Heading(string text,int x,int y) {
        var l=Place(new Label(),text,x,y,300,22);
        l.ForeColor=Color.FromArgb(111,75,35);
        l.Font=new Font(Font,FontStyle.Bold);
    }
    void RefreshFolder() {
        ready=install.Enabled=shortcut.Enabled=remove.Enabled=false;
        modules.Items.Clear();
        install.Text="Install + shortcut";
        try {
            path=Path.GetFullPath(folder.Text.Trim().Trim('"'));
            int prior=Package.Installed(Path.Combine(path,Package.Output));
            remove.Enabled=prior>=0;
            if(remove.Enabled)install.Text="Apply changes";
            modules.Items.AddRange(Package.Modules(path));
            if (modules.Items.Count>0) modules.SelectedIndex=Math.Max(0,modules.FindStringExact("Pendor Enhanced"));
            Package.Verify(path);
            ready=modules.SelectedIndex>=0;
            shortcut.Enabled=ready && remove.Enabled;
            SelectMask(prior<0?Package.Defaults:prior);
            if(!ready)Report("No modules found. Check the Modules folder.",false);
        } catch(Exception e) {Report(e.Message,false);}
    }
    void AddLink() {
        string name=Package.Shortcut(path,(string)modules.SelectedItem,Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory));
        Report("Installed and verified. Launch "+Path.GetFileNameWithoutExtension(name)+" from your desktop.",true);
    }
    public Setup() {
        Text="Warband QoL Custom";
        Font=new Font("Segoe UI",10);
        AutoScaleDimensions=new SizeF(96,96);
        AutoScaleMode=AutoScaleMode.Dpi;
        StartPosition=FormStartPosition.CenterScreen;
        FormBorderStyle=FormBorderStyle.FixedDialog; MaximizeBox=false;
        BackColor=Color.FromArgb(249,247,241);
        ClientSize=new Size(694,630);
        AutoScroll=true;
        Place(new Label(),"Warband QoL",24,14,340,42).Font=new Font("Georgia",21,FontStyle.Bold);
        Place(new Label(),"Warband 1.174   /   WSE2 x64 1.1.5.9",392,25,280,25).TextAlign=ContentAlignment.TopRight;
        Place(new Label(),"Game folder",26,72,124,26);
        Place(folder,"",154,69,410,28);
        var browse=Place(new Button(),"Browse...",574,66,94,32);
        Place(new Label(),"Launch module",26,111,125,26);
        Place(modules,"",154,108,514,30).DropDownStyle=ComboBoxStyle.DropDownList;
        Place(count,"",26,161,190,26).Font=new Font(Font,FontStyle.Bold);
        Place(new Button(),"Select all",344,154,100,32).Click+=delegate {SelectMask(255);};
        Place(new Button(),"Clear all",452,154,100,32).Click+=delegate {SelectMask(192);};
        Place(new Button(),"Defaults",560,154,108,32).Click+=delegate {SelectMask(Package.Defaults);};
        Heading("Inventory",26,203);
        Choice(0,"Loot All   /   F8",26,229);
        Choice(5,"Ctrl + drag to transfer items",26,259);
        var note=Place(new Label(),"In Inventory, the left panel discards items when you leave.",27,292,300,46);
        note.Font=new Font("Segoe UI",9);
        Heading("Party management",362,203);
        Choice(1,"Upgrade All   /   F7",362,229);
        Choice(2,"Recruit All rescued troops   /   F9",362,259);
        Choice(3,"Capture All prisoners   /   F10",362,289);
        Heading("Controls",26,347);
        Choice(6,"Show in-game buttons",26,372);
        Choice(7,"Enable F7 to F10 hotkeys",26,402);
        Heading("Cheat",362,347);
        Choice(4,"Cheat XP   /   button only",362,372);
        Place(new Label(),"Requires buttons. XP gains persist in saves.",363,405,304,42).Font=new Font("Segoe UI",9);
        Place(status,"",26,457,642,52);
        Place(install,"Install + shortcut",26,516,238,42);
        install.BackColor=Color.FromArgb(33,74,63); install.ForeColor=Color.White; install.FlatStyle=FlatStyle.Flat;
        Place(shortcut,"Add shortcut",278,516,191,42);
        Place(remove,"Uninstall",483,516,185,42);
        Place(new Label(),"Setup keeps your original game, modules and saves intact. Close the custom copy before updating.",26,573,642,46).Font=new Font("Segoe UI",9);
        SelectMask(Package.Defaults);
        browse.Click+=delegate {using(var dialog=new FolderBrowserDialog()){
            dialog.ShowNewFolderButton=false;
            if(dialog.ShowDialog()==DialogResult.OK)folder.Text=dialog.SelectedPath;
        }};
        folder.TextChanged+=delegate {RefreshFolder();};
        install.Click+=delegate { try {Package.Apply(path,Mask()); remove.Enabled=shortcut.Enabled=true; install.Text="Apply changes"; AddLink();} catch(Exception e){Report(e.Message,false);} };
        shortcut.Click+=delegate {try{AddLink();}catch(Exception e){Report(e.Message,false);} };
        remove.Click+=delegate {
            if(MessageBox.Show("Remove only "+Package.Output+"?\nDelete its desktop shortcuts manually.","Uninstall custom copy",MessageBoxButtons.YesNo)!=DialogResult.Yes)return;
            try{Package.Remove(path);RefreshFolder();Report("Custom executable removed. You can delete its desktop shortcuts.",true);}catch(Exception e){Report(e.Message,false);}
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
