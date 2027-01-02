using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.Reflection;

// Local DXT1 input. Render a new opaque RGB DDS with a complete mip chain.
// UV coordinates below are in a 420-unit reference square.
static class Heraldry {
    static int Clip(double a){return (int)Math.Max(0,Math.Min(255,a));}
    static int RGB(double r,double g,double b){return (Clip(r)<<16)|(Clip(g)<<8)|Clip(b);}
    static int Steel(int c){return RGB((c>>11)*255/31,(c>>5&63)*255/63,(c&31)*255/31);}
    static int Blend(int a,int b,int x,int y){
        return RGB(((a>>16)*x+(b>>16)*y)/(x+y),((a>>8&255)*x+(b>>8&255)*y)/(x+y),((a&255)*x+(b&255)*y)/(x+y));
    }
    static bool Cross(double x,double y,double cx,double cy,double w,double h){
        double a=Math.Abs((x-cx)/w),b=Math.Abs((y-cy)/h);
        double t=Math.Max(a,b);
        return t<=1 && Math.Min(a,b)<.155+.32*t*t;
    }
    static int Linen(int scheme,double l,bool red){
        l=Math.Max(0,Math.Min(245,l));
        if(scheme!=0){
            if(red)return scheme==1 ? RGB(l,l,l*.98) : RGB(l,.76*l,.24*l);
            return RGB(.135*l,.143*l,.16*l);
        }
        return red ? RGB(.72*l,.105*l,.15*l) : RGB(l,l*.967,l*.88);
    }
    static int Color(int scheme,string key,int c,int i,int j,int size){
        double x=i*420.0/size,y=j*420.0/size;
        int r=c>>16,g=c>>8&255,b=c&255;
        double l=.28*r+.57*g+.15*b;
        // Keep the original atlas masks. Darken leather, chainmail and exposed edges.
        int detail=scheme==0 ? c : RGB(.39*l,.41*l,.45*l);
        double weave=2*Math.Sin(i*2.7)+2*Math.Cos(j*2.9)+((i*73^j*17)&7)-3;
        if(key=="surcoat"){
            // Cloth and belt share the atlas. Leave mail, buckle, cord and straps intact.
            if(x>399 || r-b<8 || l<10 || (x<165 && y>=193 && y<210) ||
              (x>226 && y>164 && y<204 && y>165+.002*(x-315)*(x-315)) ||
              (x>97 && x<123 && y>254 && y<299 && r-g>13))return detail;
            bool emblem=Cross(x,y,84,148,38,38)||Cross(x,y,315,127,41,38);
            return Linen(scheme,74+2.55*l+weave,emblem);
        }
        if(key=="shield"){
            if(x>259 || y>354)return detail;
            // Mirror the light face across the center seam (done in Paint).
            if(l<96)return detail;

            return Linen(scheme,l*.97+weave, Cross(x,y,130,142,88,103));
        }
        if(key=="warhorse"){
            if(l<27 || (x>121 && x<214 && y<241) || (x>214 && y>225) ||
               (x<48 && y>226 && y<247) || (x>216 && y>245))return detail;
            // Preserve leather and the eye aperture. Replace the gilt border with woven binding.
            bool trim=(x<122 && y<240 && (x>86 || y>195)) ||
                 (x>=214 && y<224 && (x<253 || y>187)) ||
                 (y>247 && x>154+(386-y)*.21 && x<216);
            if(trim)return Linen(scheme,95+.61*l+weave,scheme==0);
            if(Math.Abs(r-b)>18 || l<64)return detail;
            return Linen(scheme,57+.98*l+weave,Cross(x,y,46,137,32,41) ||
                         Cross(x,y,327,111,54,55) || Cross(x,y,107,297,32,35));
        }
        if(key=="lance" && x<126 && y<204){
            double s=(x/420-.01)/.28,t=(y/420-.02)/.45;
            double folds=18*Math.Sin(16*s+2*t)+8*Math.Cos(28*s-t);
            return Linen(scheme,202+weave+folds,Cross(s,t,.37,.5,.21,.33) || (scheme==0 && (
                t<.055 || t>.945 || s<.044 || s> .95-.24*Math.Pow(1-Math.Abs(2*t-1),2))));
        }
        return detail;
    }
    public static byte[] Paint(int scheme,string key,byte[] input){
        int n=BitConverter.ToInt32(input,12);
        if(n!=BitConverter.ToInt32(input,16) || (n!=512 && n!=1024) ||
           BitConverter.ToInt32(input,84)!=0x31545844)throw new IOException("Unexpected source DDS.");
        int[] pixels=new int[n*n],pal=new int[4];
        int off=128;
        for(int y=0;y<n;y+=4)for(int x=0;x<n;x+=4){
            int a=BitConverter.ToUInt16(input,off),b=BitConverter.ToUInt16(input,off+2);
            uint bits=BitConverter.ToUInt32(input,off+4);off+=8;
            pal[0]=Steel(a);pal[1]=Steel(b);
            pal[2]=Blend(pal[0],pal[1],a>b?2:1,1);
            pal[3]=a>b?Blend(pal[0],pal[1],1,2):0;
            for(int j=0;j<16;j++,bits>>=2)pixels[(y+j/4)*n+x+j%4]=pal[bits&3];
        }
        if(key=="shield")for(int y=0;y<n;y++)for(int x=154;x<316;x++)pixels[y*n+x]=pixels[y*n+Math.Min(153,315-x)];
        for(int y=0;y<n;y++)for(int x=0;x<n;x++)pixels[y*n+x]=Color(scheme,key,pixels[y*n+x],x,y,n);
        using(var stream=new MemoryStream())using(var w=new BinaryWriter(stream)){
            foreach(int v in new[]{0x20534444,124,0x2100f,n,n,n*4,0,n==512?10:11})w.Write(v);
            w.Write(new byte[44]);
            foreach(int v in new[]{32,0x40,0,32,0xff0000,0xff00,0xff,0,0x401008,0,0,0,0})w.Write(v);
            while(n>0){
                for(int i=0;i<n*n;i++)w.Write(pixels[i]);
                for(int y=0;y<n/2;y++)for(int x=0;x<n/2;x++){
                    int k=2*y*n+2*x;
                    pixels[y*n/2+x]=Blend(Blend(pixels[k],pixels[k+1],1,1),Blend(pixels[k+n],pixels[k+n+1],1,1),1,1);
                }
                n/=2;
            }
            return stream.ToArray();
        }
    }
}
