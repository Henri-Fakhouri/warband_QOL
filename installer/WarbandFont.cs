using System;
using System.IO;
using System.Drawing;
using System.Xml;
using System.Windows.Forms;
using System.Collections.Generic;

// Read only the original local Warband DXT3 font, never ship the game's texture.
sealed class WarbandFont : IDisposable {
    sealed class Glyph {
        public Bitmap Image;
        public int Pre, Post, Up;
    }
    readonly Dictionary<char,Glyph> letters = new Dictionary<char,Glyph>();
    public void Dispose() {
        foreach (var glyph in letters.Values) if (glyph.Image != null) glyph.Image.Dispose();
        letters.Clear();
    }
    static int Number(XmlReader xml,string name) { return Int32.Parse(xml.GetAttribute(name)); }
    public void Load(string root) {
        Dispose();
        try {
            string texture = Path.Combine(root,"Textures","font.dds");
            string metrics = Path.Combine(root,"Data","font_data.xml");
            if (!File.Exists(texture) || !File.Exists(metrics) || new FileInfo(texture).Length < 2097280 || new FileInfo(texture).Length > 2796368) return;
            byte[] data = File.ReadAllBytes(texture);
            if (BitConverter.ToUInt32(data,84)!=0x33545844 || BitConverter.ToInt32(data,16)!=2048 ||
                BitConverter.ToInt32(data,12)!=1024) return;
            using (var xml=XmlReader.Create(metrics,new XmlReaderSettings { DtdProcessing=DtdProcessing.Prohibit,
                    XmlResolver=null, MaxCharactersInDocument=2000000 })) {
                while(xml.Read()) {
                    if(xml.NodeType!=XmlNodeType.Element || xml.Name!="character") continue;
                    int id=Number(xml,"code");
                    if(id<32 || id>126 || letters.ContainsKey((char)id)) continue;
                    var glyph=new Glyph { Post=Number(xml,"postshift") };
                    letters.Add((char)id,glyph);
                    if(id==32) continue;
                    int x=Number(xml,"u"),y=Number(xml,"v"),w=Number(xml,"w")-x,h=Number(xml,"h")-y;
                    if(w<1 || w>160 || h<1 || h>160 || x<0 || y<0 || x+w>2048 || y+h>1024) throw new InvalidDataException();
                    glyph.Pre=Number(xml,"preshift");
                    glyph.Up=Number(xml,"yadjust");
                    glyph.Image=new Bitmap(w,h);
                    for(int j=0;j<h;j++) for(int i=0;i<w;i++) {
                        int u=x+i,v=y+j;
                        int block=128+16*((v/4)*512+u/4);
                        int alpha=(data[block+2*(v%4)+(u%4)/2] >> ((u%2)*4)) & 15;
                        glyph.Image.SetPixel(i,j, Color.FromArgb(alpha*17,255,255,255));
                    }
                }
            }
        } catch (Exception) { Dispose(); } // Georgia fallback for other font layouts.
    }
    public void Draw(Graphics g,string text, Rectangle box,Color ink,bool centered) {
        float height=box.Height, advance=0;
        foreach(char ch in text) {
            Glyph glyph;
            if(!letters.TryGetValue(ch,out glyph)) {
                using(var f=new Font("Georgia",height*.57f,FontStyle.Bold,GraphicsUnit.Pixel))
                    TextRenderer.DrawText(g,text,f,box,ink,TextFormatFlags.VerticalCenter | TextFormatFlags.NoPrefix |
                        (centered ? TextFormatFlags.HorizontalCenter : TextFormatFlags.Left));
                return;
            }
            advance+=glyph.Pre+glyph.Post;
        }
        float scale=Math.Min(height/70f,box.Width/Math.Max(1f,advance));
        float left=box.Left+(centered ? (box.Width-advance*scale)*.5f : 0);
        float baseline=box.Top+height*.5f+scale*18;
        using (var attr=new System.Drawing.Imaging.ImageAttributes()) {
            var mat=new System.Drawing.Imaging.ColorMatrix();
            mat.Matrix00=ink.R/255f; mat.Matrix11=ink.G/255f;mat.Matrix22=ink.B/255f;
            attr.SetColorMatrix(mat);
            foreach(char ch in text) {
                var a=letters[ch]; left+=a.Pre*scale;
                if(a.Image!=null) {
                    var r=Rectangle.Round(new RectangleF(left,baseline-a.Up*scale,a.Image.Width*scale,a.Image.Height*scale));
                    g.DrawImage(a.Image,r,0,0,a.Image.Width,a.Image.Height,GraphicsUnit.Pixel,attr);
                }
                left+=a.Post*scale;
            }
        }
    }
}
