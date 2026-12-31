using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.Reflection;

static partial class Package {
    public const int Templar=2048;
    const string IniHash="4ff7ce4f8fec9cb35f18692a52aac0ce77b2b5859c5743cd9b9866f45081ce0b";
    const string ItemHash="c447d0bbdbac93608466651319df8849c1cde9fef8b45bea2248121f28ca8573";
    const string CampHash="5382f65f08eee534d7e19b60d3e67e001004dd0a155d0c511e4b1d154ebddc26";
    const string Load="\r\nload_mod_resource = qolt_order\r\n";
    static string Recipe(){
        using(var reader=new StreamReader(Assembly.GetExecutingAssembly().GetManifestResourceStream("order")))
            return reader.ReadToEnd();
    }
    static string Claim(){
        const long first=288230376151711744L+1651;
        const string player="360287970189639680", local="1224979098644774912";
        // One campaign-local marker on an appended item. Also check inventory
        // and equipped slots in case items came from another source.
        string guards="2147484195 3 "+first+" 799 314159 ";
        string grant="";
        for(long id=first;id<first+10;id++){
            guards+="2147483798 1 "+id+" 2147483799 2 "+player+" "+id+" ";
            grant+="1530 3 "+player+" "+id+" 0 ";
        }
        guards+="2167 2 "+local+" "+player+" ";
        return " mno_qolt_claim  23 "+guards+"30 2 "+local+" 10  Claim_Knight_Templar_Equipment  12 "+
            grant+"507 3 "+first+" 799 314159 2040 0  . "+
            " mno_qolt_space  23 "+guards+"2147483678 2 "+local+" 10  Templar_equipment_needs_10_empty_inventory_slots.  1 2040 0  . ";
    }
    static void Check(bool ok,string part){
        if(!ok)throw new IOException("Unrecognized or changed Pendor "+part+". No Templar overwrite allowed.");
    }
    static Dictionary<string,byte[]> Assets(string dir,string commands){
        var input=new Dictionary<string,byte[]>();
        var output=new Dictionary<string,byte[]>();
        using(var brf=new MemoryStream())using(var w=new BinaryWriter(brf)){
            foreach(string line in commands.Split(new[]{'\n'},StringSplitOptions.RemoveEmptyEntries)){
                string[] a=line.Split(' ');
                switch(a[0]){
                case "source":
                    byte[] data=File.ReadAllBytes(Path.Combine(dir,a[1]));
                    Check(Hash(data)==a[2],a[1]);
                    input.Add(a[1],data);
                    break;
                case "hex":
                    for(int i=0;i<a[1].Length;i+=2)w.Write(Convert.ToByte(a[1].Substring(i,2),16));
                    break;
                case "copy":
                    int start=int.Parse(a[2]),length=int.Parse(a[3]);
                    if(a[4]=="1")w.Write(input[a[1]],start,length);
                    else {
                        float scale=float.Parse(a[4],System.Globalization.CultureInfo.InvariantCulture);
                        for(int i=start;i<start+length;i+=4)w.Write(BitConverter.ToSingle(input[a[1]],i)*scale);
                    }
                    break;
                case "paint":
                    output.Add("Textures/qolt_"+a[1]+".dds",Heraldry.Paint(a[1],input[a[2]]));
                    break;
                default:throw new IOException("Invalid Templar recipe");
                }
            }
            output.Add("Resource/qolt_order.brf",brf.ToArray());
        }
        return output;
    }
    // Register the save-compatible tail once. Publish the claim last.
    // Once published, disable and uninstall remove only the menu entries.
    static void SetOrder(string folder,bool enabled){
        string menu=Menu(folder),dir=Path.GetDirectoryName(menu);
        string ini=Path.Combine(dir,"module.ini"),items=Path.Combine(dir,"item_kinds1.txt");
        if(!enabled && !File.Exists(menu))return;
        byte[] before=File.ReadAllBytes(menu);
        string original=Bytes.GetString(before);
        if(!enabled && !original.Contains("mno_qolt_"))return;
        string[] lines=original.Split('\n');
        int k=Array.FindIndex(lines,l=>l.StartsWith("menu_camp "));
        Check(k>=0 && k+1<lines.Length && lines.Count(l=>l.StartsWith("menu_camp "))==1,"camp");
        string claim=Claim();
        bool active=lines[k+1].StartsWith(claim,StringComparison.Ordinal);
        if(active){
            lines[k+1]=lines[k+1].Substring(claim.Length);
            lines[k]=lines[k].Replace(" 15\r"," 13\r");
        }
        Check(Hash(Bytes.GetBytes(lines[k].TrimEnd('\r')+"\n"+lines[k+1].TrimEnd('\r')))==CampHash,"camp");
        if(enabled){
            string[] recipe=Recipe().Split(new[]{"\nitems\n"},StringSplitOptions.None);
            string tail=recipe[1].Replace("\n","\r\n");
            string oldItems=Bytes.GetString(File.ReadAllBytes(items)),oldIni=Bytes.GetString(File.ReadAllBytes(ini));
            string clean=oldItems.EndsWith(tail,StringComparison.Ordinal)?
                oldItems.Substring(0,oldItems.Length-tail.Length).Replace("version 3\r\n1661\r\n","version 3\r\n1651\r\n"):oldItems;
            string config=oldIni.EndsWith(Load,StringComparison.Ordinal)?oldIni.Substring(0,oldIni.Length-Load.Length):oldIni;
            Check(Hash(Bytes.GetBytes(clean))==ItemHash,"items");
            Check(Hash(Bytes.GetBytes(config))==IniHash,"module.ini");
            var assets=Assets(dir,recipe[0]);
            foreach(var pair in assets){
                string file=Path.Combine(dir,pair.Key);
                if(File.Exists(file))Check(File.ReadAllBytes(file).SequenceEqual(pair.Value),pair.Key);
            }
            foreach(var pair in assets){
                string file=Path.Combine(dir,pair.Key);
                if(!File.Exists(file)){
                    string tmp=file+"."+Guid.NewGuid().ToString("N")+".tmp";
                    try{
                        File.WriteAllBytes(tmp,pair.Value);
                        Check(File.ReadAllBytes(tmp).SequenceEqual(pair.Value),pair.Key);
                        File.Move(tmp,file);
                    }finally{if(File.Exists(tmp))File.Delete(tmp);}
                }
            }
            if(config==oldIni)ReplaceModule(ini,Bytes.GetBytes(config),Bytes.GetBytes(config+Load));
            if(clean==oldItems)ReplaceModule(items,Bytes.GetBytes(clean),
                Bytes.GetBytes(clean.Replace("version 3\r\n1651\r\n","version 3\r\n1661\r\n")+tail));
            lines[k]=lines[k].Replace(" 13\r"," 15\r");
            lines[k+1]=claim+lines[k+1];
        }
        if(enabled!=active)ReplaceModule(menu,before,Bytes.GetBytes(String.Join("\n",lines)));
    }
}
