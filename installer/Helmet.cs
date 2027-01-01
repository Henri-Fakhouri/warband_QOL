// Standalone build tool for the original Templar great helm. No game assets.
using System;
using System.IO;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.Collections.Generic;

class Helmet {
    static Color C(string hex) { return ColorTranslator.FromHtml("#"+hex); }
    static void Shape(Graphics g, string color, params int[] xy) {
        var p = new Point[xy.Length/2];
        for (int i=0;i<p.Length;i++) p[i]=new Point(xy[2*i],xy[2*i+1]);
        using(var b=new SolidBrush(C(color))) g.FillPolygon(b,p);
    }
    static void Shield(Graphics g, int inset, string top, string low) {
        using (var p=new GraphicsPath()) {
            p.AddLines(new[]{new Point(128,2+inset),new Point(246-inset,36+inset),new Point(240-inset,131)});
            p.AddBezier(240-inset,131,238-inset,187,190,228-inset,128,255-inset);
            p.AddBezier(128,255-inset,66,228-inset,18+inset,187,16+inset,131);
            p.AddLine(16+inset,131,10+inset,36+inset);
            p.CloseFigure();
            using(var b=new LinearGradientBrush(new Rectangle(0,0,256,256),C(top),C(low),72f))g.FillPath(b,p);
        }
    }
    static Bitmap Draw(int size) {
        var bmp=new Bitmap(size,size);
        using(var g=Graphics.FromImage(bmp)) {
            g.SmoothingMode=SmoothingMode.AntiAlias;
            g.ScaleTransform(size/256f,size/256f);
            Shield(g,0,"402817","21150E"); Shield(g,5,"FFE7A0","B57524");
            Shield(g,12,"6E2418","280E09"); Shield(g,16,"BA3722","5B130D");
            Shape(g,"301713",49,59,86,39,170,39,207,59,215,178,128,226,41,178);
            Shape(g,"F1E8CD",55,63,88,45,168,45,201,63,209,174,128,219,47,174);
            Shape(g,"625E53",56,64,128,78,200,64,207,173,128,216,49,173);
            Shape(g,"92958F",56,64,128,78,128,216,49,173);
            Shape(g,"DBDCD1",64,66,89,71,82,188,57,174);
            Shape(g,"B7BBB6",89,71,116,76,114,205,82,188);
            Shape(g,"3A3D3B",175,69,199,65,206,173,180,185);
            Shape(g,"99998F",143,75,170,70,176,187,145,204);
            Shape(g,"E7D7AC",56,64,90,49,166,49,200,64,128,79);
            Shape(g,"42321F",54,91,128,101,202,91,204,129,128,142,52,129);
            Shape(g,"DAA449",54,94,128,104,202,94,203,125,128,137,53,125);
            Shape(g,"171715",53,100,128,111,203,100,203,120,128,130,53,120);
            Shape(g,"F9D284",53,94,126,104,126,109,53,99);
            Shape(g,"5C361B",113,74,143,74,146,207,128,218,110,207);
            Shape(g,"F6CD76",116,75,128,77,128,215,114,206);
            Shape(g,"BE782B",128,77,140,75,142,206,128,215);
            if(size>=32) for(int i=0;i<3;i++){
                int x=64+16*i,y=140+3*i;
                foreach(int k in new[]{x,250-x}) {
                    Shape(g,"282821",k,y,k+7,y+1,k+7,y+29,k,y+25);
                }
            }
            if(size>=48) foreach(int y in new[]{86,122,191}){
                g.FillEllipse(Brushes.SaddleBrown,123,y-3,10,10);
                g.FillEllipse(Brushes.LemonChiffon,124,y-4,7,7);
            }
        }
        return bmp;
    }
    static void Main(string[] args) {
        int[] sizes={16,24,32,48,64,96,128,256};
        using(var w=new BinaryWriter(File.Create(args[0]))) {
            w.Write((short)0);w.Write((short)1);w.Write((short)sizes.Length);
            var frames=new List<byte[]>(); int offset=6+16*sizes.Length;
            foreach(int size in sizes) using(var bmp=Draw(size)) using(var ms=new MemoryStream()) {
                // Framework Icon.ToBitmap needs an uncompressed DIB frame.
                var dib=new BinaryWriter(ms);
                dib.Write(40);dib.Write(size);dib.Write(size*2);
                dib.Write((short)1);dib.Write((short)32);
                dib.Write(0);dib.Write(size*size*4);dib.Write(new byte[16]);
                for(int y=size-1;y>=0;y--)
                    for(int x=0;x<size;x++) dib.Write(bmp.GetPixel(x,y).ToArgb());
                dib.Write(new byte[((size+31)/32)*4*size]);
                byte[] data=ms.ToArray();frames.Add(data);
                w.Write((byte)size);w.Write((byte)size);w.Write((short)0);
                w.Write((short)1);w.Write((short)32);w.Write(data.Length);w.Write(offset);
                offset+=data.Length;
            }
            foreach(var frame in frames)w.Write(frame);
        }
    }
}
