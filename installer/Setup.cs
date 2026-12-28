using System;
using System.IO;
using System.Drawing;
using System.Windows.Forms;
using System.Security.Cryptography;
using System.Reflection;
using System.Linq;

static class Package {
    public const string Stock = "mb_warband_wse2_x64.exe";
    public const string Output = "mb_warband_wse2_x64_QoL_Portable.exe";
    public const string InputHash = "4cb88059839688ceac4f2b36c50825062d9b0ea148569510e5b1cca626b36a49";
    public const string OutputHash = "9a085f8965c876a050924caef2ad9c6906a4babc1770b239c403a0ca6258bf21";
    static string Hash(byte[] bytes) {
        using (var h=SHA256.Create())
            return BitConverter.ToString(h.ComputeHash(bytes)).Replace("-","").ToLowerInvariant();
    }
    static bool Ours(string path) {
        return File.Exists(path) && new FileInfo(path).Length==7576064 &&
            (File.GetAttributes(path)&FileAttributes.ReparsePoint)==0 && Hash(File.ReadAllBytes(path))==OutputHash;
    }
    public static byte[] Verify(string folder) {
        string path=Path.Combine(folder,Stock);
        if (!File.Exists(path)) throw new IOException("Choose the Warband folder containing "+Stock+".");
        if (new FileInfo(path).Length!=7571968) throw new IOException("Unsupported WSE2 executable size. Use the original x64 1.1.5.9 build.");
        byte[] image=File.ReadAllBytes(path);
        if (Hash(image)!=InputHash) throw new IOException("This WSE2 build does not match the supported x64 1.1.5.9 file. No changes made.");
        using (var r=new BinaryReader(Assembly.GetExecutingAssembly().GetManifestResourceStream("qol.delta"))) {
            Array.Resize(ref image,7576064);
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
        byte[] image=Verify(folder);
        string dest=Path.Combine(folder,Output);
        if (Ours(dest)) return;
        if (File.Exists(dest)) throw new IOException("A different file already uses the portable executable name. Nothing overwritten.");
        string tmp=dest+"."+Guid.NewGuid().ToString("N")+".tmp";
        bool made=false;
        try {
            using (var f=new FileStream(tmp,FileMode.CreateNew,FileAccess.Write,FileShare.None)) {
                made=true; f.Write(image,0,image.Length); f.Flush(true);
            }
            if (!Ours(tmp)) throw new IOException("Written file verification failed.");
            File.Move(tmp,dest);
            made=false;
        } finally { if (made) File.Delete(tmp); }
    }
    public static void Remove(string folder) {
        string dest=Path.Combine(folder,Output);
        if (!Ours(dest)) throw new IOException("No matching portable installation here. Nothing removed.");
        File.Delete(dest);
    }
    public static string Shortcut(string folder,string module,string desktop) {
        string name="Warband QoL Portable - "+module+".lnk";
        string path=Path.Combine(desktop,name);
        if (!Ours(Path.Combine(folder,Output))) throw new IOException("Install the portable copy first.");
        if (!Modules(folder).Contains(module)) throw new IOException("Choose an installed module.");
        if (File.Exists(path)) throw new IOException("The portable game is installed. A shortcut with this name already exists and was left untouched.");
        dynamic shell=Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
        dynamic link=shell.CreateShortcut(path);
        link.TargetPath=Path.Combine(folder,Output);
        link.WorkingDirectory=folder;
        link.Arguments="--module \""+module+"\" --no-intro";
        link.Description="Warband QoL Portable 1.0 / Personal2";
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
    void RefreshFolder() {
        install.Enabled=shortcut.Enabled=remove.Enabled=false;
        modules.Items.Clear();
        try {
            path=Path.GetFullPath(folder.Text.Trim().Trim('"'));
            remove.Enabled=File.Exists(Path.Combine(path,Package.Output));
            modules.Items.AddRange(Package.Modules(path));
            if (modules.Items.Count>0) modules.SelectedIndex=Math.Max(0,modules.FindStringExact("Pendor Enhanced"));
            Package.Verify(path);
            install.Enabled=modules.SelectedIndex>=0;
            shortcut.Enabled=install.Enabled && remove.Enabled;
            Report(install.Enabled?"Verified WSE2 x64 1.1.5.9. Ready to install.":"No modules found. Check the Modules folder.",install.Enabled);
        } catch(Exception e) {Report(e.Message,false);}
    }
    void AddLink() {
        string name=Package.Shortcut(path,(string)modules.SelectedItem,Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory));
        Report("Installed and verified. Launch from your desktop using "+Path.GetFileNameWithoutExtension(name)+".",true);
    }
    public Setup() {
        Text="Warband QoL Portable 1.0";
        Font=new Font("Segoe UI",10);
        AutoScaleMode=AutoScaleMode.Font;
        StartPosition=FormStartPosition.CenterScreen;
        FormBorderStyle=FormBorderStyle.FixedDialog; MaximizeBox=false;
        BackColor=Color.FromArgb(249,247,241);
        ClientSize=new Size(604,455);
        Place(new Label(),"Warband QoL",24,18,540,41).Font=new Font("Georgia",21,FontStyle.Bold);
        Place(new Label(),"PERSONAL EDITION    /    WARBAND 1.174    /    WSE2 x64",26,65,550,25).ForeColor=Color.FromArgb(111,75,35);
        Place(new Label(),"Loot All, Upgrade All, Recruit All, Capture All and Cheat XP.\nCheat XP is optional in play. XP changes persist when you save.",26,98,552,54);
        Place(new Label(),"Warband game folder",26,162,530,24);
        Place(folder,"",26,188,444,30);
        var browse=Place(new Button(),"Browse...",480,185,96,32);
        Place(new Label(),"Module for the new desktop shortcut",26,230,550,24);
        Place(modules,"",26,256,550,32).DropDownStyle=ComboBoxStyle.DropDownList;
        Place(status,"",26,296,550,58);
        Place(install,"Install + shortcut",26,360,185,40);
        install.BackColor=Color.FromArgb(33,74,63); install.ForeColor=Color.White; install.FlatStyle=FlatStyle.Flat;
        Place(shortcut,"Add shortcut",224,360,162,40);
        Place(remove,"Uninstall",400,360,176,40);
        Place(new Label(),"Separate executable. Original game, saves and module files stay in place.",26,414,557,30).Font=new Font("Segoe UI",9);
        browse.Click+=delegate {using(var dialog=new FolderBrowserDialog()){
            dialog.ShowNewFolderButton=false;
            if(dialog.ShowDialog()==DialogResult.OK)folder.Text=dialog.SelectedPath;
        }};
        folder.TextChanged+=delegate {RefreshFolder();};
        install.Click+=delegate { try {Package.Install(path); remove.Enabled=shortcut.Enabled=true; AddLink();} catch(Exception e){Report(e.Message,false);} };
        shortcut.Click+=delegate {try{AddLink();}catch(Exception e){Report(e.Message,false);} };
        remove.Click+=delegate {
            if(MessageBox.Show("Remove only "+Package.Output+"?\nDelete its desktop shortcuts manually.","Uninstall portable copy",MessageBoxButtons.YesNo)!=DialogResult.Yes)return;
            try{Package.Remove(path);RefreshFolder();Report("Portable executable removed. You can delete its desktop shortcuts.",true);}catch(Exception e){Report(e.Message,false);}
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
