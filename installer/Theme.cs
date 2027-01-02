using System;
using System.IO;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Collections.Generic;
using System.Windows.Forms;

partial class Setup {
    static readonly Color Ink=Color.FromArgb(62,43,29), Russet=Color.FromArgb(119,39,26),
        Gold=Color.FromArgb(164,121,63), Cream=Color.FromArgb(255,244,209), Green=Color.FromArgb(46,81,61);
    readonly WarbandFont script = new WarbandFont();
    readonly ToolTip hints = new ToolTip { InitialDelay=180, ReshowDelay=50, AutoPopDelay=20000,
        ShowAlways=true, IsBalloon=false, UseAnimation=false, UseFading=false };
    readonly List<Control>[] pages = {new List<Control>(),new List<Control>()};
    readonly Button[] tabs = new Button[2];
    readonly LinkLabel compatibility = new LinkLabel();
    const string WsePage = "https://forums.taleworlds.com/index.php?threads/warband-script-enhancer-2.384882/";
    void Compatibility(string text, bool ok) {
        compatibility.Text = text;
        compatibility.LinkColor = compatibility.VisitedLinkColor = ok ? Green : Russet;
    }
    int page;
    const int CanvasW=880, CanvasH=716;
    static void Diamond(Graphics g,int x,int y,int r,Brush b) {
        g.FillPolygon(b,new[]{new Point(x-r,y),new Point(x,y-r),new Point(x+r,y),new Point(x,y+r)});
    }

    static Bitmap Parchment() {
        var paper=new Bitmap(CanvasW,CanvasH);
        var random=new Random(174);
        var rgb=new int[CanvasW*CanvasH];
        for(int j=0;j<CanvasH;j++) for(int i=0;i<CanvasW;i++){
            int edge=Math.Min(Math.Min(i,CanvasW-i),Math.Min(j,CanvasH-j));
            double cloud=Math.Sin(i*.024+j*.009)+Math.Sin(j*.052-i*.014)+Math.Cos(i*.071+j*.037);
            double shade=2*cloud+random.Next(-5,6)-28*Math.Exp(-edge/22.0);
            if(j>=220 && j<546 && i>=30 && i<850)shade+=5;
            rgb[j*CanvasW+i]=Color.FromArgb(Math.Min(255,239+(int)(shade*.55)),
                224+(int)(shade*.82),190+(int)shade).ToArgb();
        }
        var bits=paper.LockBits(new Rectangle(0,0,CanvasW,CanvasH),System.Drawing.Imaging.ImageLockMode.WriteOnly,
            System.Drawing.Imaging.PixelFormat.Format32bppArgb);
        System.Runtime.InteropServices.Marshal.Copy(rgb,0,bits.Scan0,rgb.Length);
        paper.UnlockBits(bits);
        using(var g=Graphics.FromImage(paper))
        using(var pen=new Pen(Gold))
        using(var brown=new Pen(Color.FromArgb(95,63,29),2))
        using(var light=new Pen(Cream))
        using(var b=new SolidBrush(Russet)) {
            g.DrawRectangle(brown,4,4,871,707); g.DrawRectangle(pen,8,8,863,699);
            g.DrawRectangle(light,9,9,861,697);
            foreach(int x in new[]{9,870})foreach(int y in new[]{9,706}) {
                int dx=x<100?1:-1,dy=y<100?1:-1;
                g.DrawLine(pen,x+dx*25,y,x,y+dy*25);
                g.DrawLine(pen,x+dx*19,y,x,y+dy*19);
                Diamond(g,x+dx*7,y+dy*7,4,b);
            }
            foreach(int y in new[]{101,546,596}) {
                g.DrawLine(pen,30,y,849,y);g.DrawLine(light,30,y+1,849,y+1);
                Diamond(g,440,y,4,b);
            }
            g.DrawRectangle(pen,30,219,819,327);
            g.DrawLine(pen,440,241,440,525);
            Diamond(g,440,241,3,b);Diamond(g,440,525,3,b);
        }
        return paper;
    }
    class Setting : CheckBox {
        public string Key="";
        bool over;
        public Setting() {
            AutoSize=false;Cursor=Cursors.Hand;BackColor=Cream;
            SetStyle(ControlStyles.UserPaint|ControlStyles.OptimizedDoubleBuffer,true);
        }
        protected override void OnMouseEnter(EventArgs e){over=true;Invalidate();base.OnMouseEnter(e);}
        protected override void OnMouseLeave(EventArgs e){over=false;Invalidate();base.OnMouseLeave(e);}
        protected override void OnPaint(PaintEventArgs e) {
            // ButtonBase can skip background painting. Cover the entire reused
            // buffer with this row's part of the parchment before drawing text.
            var g=e.Graphics; float scale=Height/34f;
            g.Clear(BackColor);
            if(Parent!=null && Parent.BackgroundImage!=null)
                g.DrawImage(Parent.BackgroundImage,-Left,-Top,Parent.ClientSize.Width,Parent.ClientSize.Height);
            int side=(int)(18*scale),y=(Height-side)/2;
            Color color=Enabled?(over?Russet:Ink):Color.FromArgb(141,126,103);
            var box=new Rectangle(2,y,side,side);
            using(var p=new Pen(Enabled?Gold:Color.Tan))
            using(var b=new SolidBrush(Checked&&Enabled?Green:Cream)){
                g.FillRectangle(b,box);g.DrawRectangle(p,box);
                if(Checked) {
                    g.SmoothingMode=SmoothingMode.AntiAlias;
                    using(var tick=new Pen(Enabled?Cream:Color.Tan,Math.Max(2,2.4f*scale)))
                        g.DrawLines(tick,new[]{new PointF(2+side*.20f,y+side*.51f),new PointF(2+side*.43f,y+side*.74f),new PointF(2+side*.82f,y+side*.25f)});
                }
            }
            var flags=TextFormatFlags.VerticalCenter|TextFormatFlags.NoPadding|TextFormatFlags.SingleLine|TextFormatFlags.NoPrefix;
            int end=Width-3;
            if(Key!="") using(var small=new Font("Segoe UI",8.5f,FontStyle.Bold)) {
                int w=TextRenderer.MeasureText(g,Key,small).Width+(int)(9*scale);
                var r=new Rectangle(end-w,(int)(6*scale),w,(int)(22*scale));
                using(var p=new Pen(Color.FromArgb(171,141,96))) g.DrawRectangle(p,r);
                TextRenderer.DrawText(g,Key,small,r,Color.FromArgb(100,72,41),flags|TextFormatFlags.HorizontalCenter);
                end-=w+6;
            }
            int start=(int)(32*scale);
            TextRenderer.DrawText(g,Text,Font,new Rectangle(start,0,end-start,Height),color,flags|TextFormatFlags.EndEllipsis);
            if(Focused && ShowFocusCues) ControlPaint.DrawFocusRectangle(g,ClientRectangle);
        }
    }

    void PickPage(int selected) {
        page=selected;
        SuspendLayout();
        for(int i=0;i<2;i++) {
            foreach(Control c in pages[i])c.Visible=selected==i;
            tabs[i].Invalidate();
        }
        ResumeLayout();
    }
    void Group(int sheet,string title,int x,int y) {
        var heading=Place(new Label(),"",x,y,366,32);
        heading.BackColor=Color.Transparent;
        heading.AccessibleName=title;
        heading.Paint+=delegate(object o,PaintEventArgs e) {
            var r=heading.ClientRectangle;
            int unit=r.Height;
            using(var b=new SolidBrush(Gold))Diamond(e.Graphics,unit/6,unit/2,unit/7,b);
            r.X+=unit/2;r.Width-=unit/2;
            script.Draw(e.Graphics,title,r,Russet,false);
        };
        pages[sheet].Add(heading);
    }
    void Help(Control target,string message,int x,int y,int sheet) {
        var h=Place(new Label(),"",x,y,28,34);
        h.Name=target.Name+"Help"; h.AccessibleName="Help for "+target.Text;
        h.AccessibleDescription=target.AccessibleDescription=message;
        h.BackColor=Color.Transparent; h.Cursor=Cursors.Help;
        bool over=false;
        h.MouseEnter+=delegate{over=true;h.Invalidate();};
        h.MouseLeave+=delegate{over=false;h.Invalidate();};
        h.Paint+=delegate(object o,PaintEventArgs e){
            var g=e.Graphics;g.SmoothingMode=SmoothingMode.AntiAlias;
            int d=(int)(h.Height*.55);
            var r=new Rectangle((h.Width-d)/2,(h.Height-d)/2,d,d);
            using(var p=new Pen(over?Russet:Gold,1.3f))g.DrawEllipse(p,r);
            using(var f=new Font("Georgia",10,FontStyle.Bold))
                TextRenderer.DrawText(g,"?",f,h.ClientRectangle,over?Russet:Color.FromArgb(125,87,46),
                    TextFormatFlags.HorizontalCenter|TextFormatFlags.VerticalCenter|TextFormatFlags.NoPadding);
        };
        hints.SetToolTip(h,message); hints.SetToolTip(target,message);
        h.Click+=delegate{hints.Show(h.AccessibleDescription,h,0,h.Height,12000);};
        if(sheet>=0)pages[sheet].Add(h);
    }
    void Row(int sheet,int x,int y,int i,string title,string hint,string key="") {
        Choice(i,title,x,y);
        var c=(Setting)options[i]; c.Key=key;
        pages[sheet].Add(c); Help(c,hint,x+340,y,sheet);
        if (sheet==1 && x>400) c.Height=pages[sheet][pages[sheet].Count-1].Height=23;
        else if (sheet==1 || (sheet==0 && x<100 && y<400)) c.Height=pages[sheet][pages[sheet].Count-1].Height=sheet==1 ? 25 : 31;
        else if (sheet==0 && x>400) c.Height=pages[sheet][pages[sheet].Count-1].Height=29;
    }
    void ModuleRow(int sheet,int x,int y,CheckBox c,string id,string title,string hint) {
        Place(c,title,x,y,337,sheet==1?31:34); c.Name=id;
        c.CheckedChanged+=delegate{if(!loading)UpdateChoices();};
        pages[sheet].Add(c);Help(c,hint,x+340,y,sheet);
        if (sheet==1 && x>400) c.Height=pages[sheet][pages[sheet].Count-1].Height=23;
        else if (sheet==1) c.Height=pages[sheet][pages[sheet].Count-1].Height=25;
        else if (sheet==0 && x>400) c.Height=pages[sheet][pages[sheet].Count-1].Height=29;
    }
    Button ActionButton(Button button,string title,int x,int y,int w,int h,Color fill) {
        Place(button,title,x,y,w,h);
        button.Cursor=Cursors.Hand;button.FlatStyle=FlatStyle.Flat;
        button.Font=new Font("Georgia",10,FontStyle.Bold);
        button.UseVisualStyleBackColor=false;
        bool plain=fill==Cream;
        button.ForeColor=plain?Ink:Cream;
        button.FlatAppearance.BorderColor=plain?Gold:Ink;
        button.FlatAppearance.MouseOverBackColor=ControlPaint.Light(fill,.12f);
        EventHandler update=delegate{
            button.BackColor=button.Enabled?fill:Color.FromArgb(221,205,172);
        };
        button.EnabledChanged+=update;update(null,EventArgs.Empty);
        return button;
    }
    void MakeTab(int index,string title,int x) {
        var tab=tabs[index]=Place(new Button(),title,x,175,410,45);
        tab.FlatStyle=FlatStyle.Flat;tab.Cursor=Cursors.Hand;
        tab.Name=index==0?"qolTab":"cheatsTab";
        tab.AccessibleRole=AccessibleRole.PageTab;
        tab.Click+=delegate{PickPage(index);};
        tab.Paint+=delegate(object o,PaintEventArgs e) {
            bool selected=index==page; var r=tab.ClientRectangle;
            var g=e.Graphics;
            using(var b=new LinearGradientBrush(r,selected?Color.FromArgb(148,55,37):Color.FromArgb(237,219,180),
                          selected?Color.FromArgb(102,31,20):Color.FromArgb(217,193,148),90f)) g.FillRectangle(b,r);
            using(var p=new Pen(Gold)) {
                g.DrawRectangle(p,0,0,r.Width-1,r.Height-1);
                if(selected)g.DrawRectangle(p,4,4,r.Width-9,r.Height-9);
            }
            using(var b=new SolidBrush(selected?Color.FromArgb(234,197,127):Gold)){
                foreach(int dir in new[]{-1,1}) Diamond(g,r.Width/2+dir*(int)(r.Height*1.7),r.Height/2,r.Height/10,b);
            }
            r.Inflate(0,-5);
            script.Draw(g,title,r,selected?Cream:Ink,true);
            if(tab.Focused && ShowFocusCues)ControlPaint.DrawFocusRectangle(g,r);
        };
    }

    void LayoutBook() {
        SuspendLayout();
        Text="Warband QoL";
        Font=new Font("Georgia",11);
        DoubleBuffered=true;
        AutoScaleDimensions=new SizeF(96,96);
        AutoScaleMode=AutoScaleMode.Dpi;
        StartPosition=FormStartPosition.CenterScreen;
        FormBorderStyle=FormBorderStyle.FixedSingle;MaximizeBox=false;
        BackColor=Color.FromArgb(239,224,190);ForeColor=Ink;
        ClientSize=new Size(CanvasW,CanvasH);AutoScroll=true;
        BackgroundImage=Parchment();BackgroundImageLayout=ImageLayout.Stretch;
        using(var stream=AssemblyResource("templar.ico")) {
            Icon=new Icon(stream,32,32);
            stream.Position=0;
            using(var large=new Icon(stream,128,128)) {
                var pic=Place(new PictureBox(),"",31,15,80,80);
                pic.BackColor=Color.Transparent;pic.Image=large.ToBitmap();pic.SizeMode=PictureBoxSizeMode.Zoom;
                Disposed+=delegate{pic.Image.Dispose();};
            }
        }
        var logo=Place(new Label(),"",121,18,441,52);
        logo.BackColor=Color.Transparent;logo.AccessibleName="Warband QoL";
        logo.Paint+=delegate(object o,PaintEventArgs e){script.Draw(e.Graphics,"Warband QoL",logo.ClientRectangle,Ink,false);};
        Caption("MOUNT && BLADE   /   WARBAND 1.174    •    WSE2 x64 1.1.5.9",124,71,455);
        Place(count,"",569,35,277,36).TextAlign=ContentAlignment.MiddleRight;
        count.BackColor=Color.Transparent;count.Font=new Font("Georgia",13,FontStyle.Bold);count.ForeColor=Russet;
        Caption("GAME FOLDER",31,108,210);Caption("GAME MODULE",569,108,240);
        Place(compatibility,"",211,106,242,22);
        compatibility.Name="compatibility";
        compatibility.Font=new Font("Segoe UI",8.5f,FontStyle.Bold);
        compatibility.BackColor=Color.Transparent;
        compatibility.TextAlign=ContentAlignment.MiddleRight;
        compatibility.LinkBehavior=LinkBehavior.HoverUnderline;
        compatibility.Cursor=Cursors.Hand;
        hints.SetToolTip(compatibility,"Open the WSE2 project page. Setup requires the original x64 1.1.5.9 build and never installs WSE2.");
        compatibility.LinkClicked+=delegate {
            try { System.Diagnostics.Process.Start(new System.Diagnostics.ProcessStartInfo(WsePage){UseShellExecute=true}); }
            catch(Exception e) { Report(e.Message,false); }
        };
        Place(folder,"",31,131,422,30);folder.BackColor=Cream;folder.ForeColor=Ink;
        folder.Font=new Font("Segoe UI",10);
        var browse=ActionButton(new Button(),"Browse...",462,129,91,30,Cream);
        browse.Name="browse";
        Place(modules,"",569,131,280,30).DropDownStyle=ComboBoxStyle.DropDownList;
        modules.Font=new Font("Segoe UI",10);modules.BackColor=Cream;modules.ForeColor=Ink;
        hints.SetToolTip(folder,"Choose the Warband folder containing the original WSE2 x64 executable.");
        hints.SetToolTip(modules,"Select the module to configure, launch or uninstall. Switching reloads its saved settings.");
        MakeTab(0,"QoL",30);MakeTab(1,"Cheats",440);
        const int L=51,R=462;
        Group(0,"Inventory & map",L,231);
        Row(0,L,266,0,"Loot all","Take battlefield loot until your backpack fills. Includes items below the visible rows.","F8");
        Row(0,L,298,5,"Quick item transfer","Hold Ctrl and drag with the left mouse button to transfer items. In inventory, items left on the discard side are lost when you leave.","Ctrl + drag");
        Row(0,L,330,8,"Quest markers","Cycle through quest givers with F5 and destinations with F6 on the world map. Uses Pendor Enhanced quest IDs.","F5 / F6");
        Row(0,L,362,23,"Sort inventory","Sorts your backpack by category, then highest to lowest item value including quality modifiers. Equal values keep their order. Empty slots go last.");
        Group(0,"Controls",L,402);
        Row(0,L,436,6,"Show in-game buttons","Show clickable buttons. Garrison transfers, Max Stats and Sort inventory need this setting.");
        Row(0,L,470,7,"Enable hotkeys","Enable F5 to F10 for selected tools. F7 runs Cheat XP followed by Upgrade All when both are enabled.");
        Row(0,L,504,22,"Sprint on foot","Hold Left or Right Alt while moving forward on foot to sprint smoothly (1.55x to 1.85x with Athletics, no stamina). Works in all single-player modules.","Alt");
        Group(0,"Party & garrison",R,231);
        Row(0,R,263,1,"Upgrade all","Buy available promotions with your gold. Where both paths are available, the choice is random. F7 also grants XP if Cheat XP is enabled.");
        Row(0,R,293,2,"Recruit rescued troops","Recruit rescued regular soldiers after a battle up to your party limit.","F9");
        Row(0,R,323,3,"Capture prisoners","Capture regular prisoners after battle up to your prisoner limit. Heroes remain manual.","F10");
        Row(0,R,353,16,"Garrison transfers","Adds Give Troops, Give Prisoners, Take Troops and Take Prisoners to two-way exchanges. Each moves all eligible regular units in that group. Heroes stay put.");
        Group(0,"Pendor Enhanced",R,388);
        ModuleRow(0,R,422,steward,"steward","Repair steward dialogue","Repair the blocked construction conversation in supported Pendor versions. This affects all launchers of that module.");
        Row(0,R,452,18,"Fief & build queue manager","Pendor Enhanced. Talk to your Steward to manage all owned fiefs in one screen, pay upfront to queue up to 16 upgrades per fief, reorder or cancel the waiting queue for a 100% refund, and auto-advance builds every 12 hours.");
        ModuleRow(0,R,482,prisonTower,"prisonTower","Prisoner tower 0% escape","Pendor Enhanced. Lords imprisoned in any town or castle with a Prisoner Tower have a 0% chance to escape during the 48-hour check. Centers without a Prisoner Tower keep normal escape rates.");
        ModuleRow(0,R,512,noTaxIneff,"noTaxIneff","No tax inefficiency","Pendor Enhanced. Completely removes the weekly tax inefficiency penalty regardless of how many fiefs you own.");
        Group(1,"Equipment cheats",L,231);
        Row(1,L,264,11,"Knight Templar equipment","Pendor Enhanced. Claim Crusader, Templar or TemplarBoss with 10 free slots in Camp > Warband QoL. Apply rank colors to existing order gear. Unlocks all 30 pieces in the Steward's Custom Knighthood Order wardrobe (cheap & 1-day forge), speeds up companion CKO training to companion-level stats, and grows CKO chapter garrisons daily.");
        Row(1,L,289,13,"Personal hunting rifle","Pendor Enhanced. Claim in Camp > Warband QoL. Six shots, infinite reserve and T to reload. Discard from inventory if you want to remove it.");
        Row(1,L,314,20,"Lightsaber + Giant Bonk","Pendor Enhanced. Claim either in Camp > Warband QoL. Release a swing or thrust to break shields and hit enemies and their mounts within 4.8 metres. The lightsaber pierces and Giant Bonk knocks enemies out. Allies and your horse are safe.");
        Group(1,"Gameplay cheats",L,339);
        Row(1,L,371,10,"Multi Hit","Your melee swings can hit multiple enemies. Thrusts and AI attacks keep their normal behaviour.");
        Row(1,L,396,12,"Spartan Kick","Strength-scaled knockback, shield breaking and crowd control with your normal kick key on foot.");
        Row(1,L,421,4,"Cheat XP","Give regular soldiers enough XP for a promotion. With Upgrade All and hotkeys enabled, F7 also buys promotions.","F7 combo");
        Row(1,L,446,9,"Max Stats","Raise the viewed NPC hero to 63 attributes, capped skills and 699 proficiencies. In Pendor Enhanced, also adds a Camp > Warband QoL button to max all your village elders and fief stewards at once. Changes persist when saved.");
        Row(1,L,471,19,"No horse knockdowns","Stay on your feet when horses charge into you. You still take damage and can be knocked unconscious. Other troops and weapon hits are unaffected.");
        ModuleRow(1,L,496,tower,"tower","4x siege tower speed","Pendor Enhanced. A staffed siege tower moves four times as fast on the battlefield. Applies to both sides and quick sieges. The tower still needs pushers.");
        Group(1,"Campaign cheats",R,231);
        Row(1,R,260,14,"Sell prisoners in Camp","Pendor Enhanced. Sell regular prisoners in your party at broker rates from Camp > Warband QoL, or press F8 in the Party screen (with hotkeys enabled). Heroes and garrison prisoners stay put.","F8");
        Row(1,R,283,15,"4x village recruits","Pendor Enhanced. Quadruple the village volunteer offer before applying gold and party limits. A zero roll stays zero.");
        ModuleRow(1,R,306,build,"oneDay","One-day construction","Pendor Enhanced. Shorten new construction and repair projects to one day.");
        ModuleRow(1,R,329,love,"love","Fief relations to 99","Pendor Enhanced. Add an option in village and town menus to set relations to 99, plus a Camp > Warband QoL button to set all your faction's villages, castles and towns to 99 at once. Saved relations persist.");
        ModuleRow(1,R,352,personal,"personal","Character relations to 99","Pendor Enhanced. Add a dialogue choice to set relations with an individual hero to 99. Saved relations persist.");
        Row(1,R,375,17,"Always capture lords","Always capture defeated capturable lords and unique spawns after battle, and prevent them from escaping your party or owned castles and towns. Uncapturable quest and mercenary leaders are unaffected.");
        Row(1,R,398,21,"Favored auto-battle","Improves your auto-battle odds without removing risk: counts your commander (soft-capped) and companion live skills/stats, gives Custom Knighthood Order troops a secret boost and 2x dodge, applies real party Surgery and Tactics, and stops companion 1-hit KOs. Noldor multipliers and AI battles stay unchanged.");
        ModuleRow(1,R,421,wages,"wages","15% garrison wages","Pendor Enhanced. Your garrisons cost 15% of regular pay instead of 50%. Field armies and spouse rates stay unchanged.");
        ModuleRow(1,R,444,markets,"markets","3x market funds","Pendor Enhanced. Triples daily cash thresholds and refill ranges for town merchants, Quigfen and the Noldor merchant. Depleted shops reach the new minimum on refresh.");
        ModuleRow(1,R,467,siege,"siege","4x siege construction","Pendor Enhanced. New ladder and siege tower preparation takes a quarter of the normal time after Engineering, rounded up to whole hours.");
        ModuleRow(1,R,490,recruitTemplars,"recruitTemplars","Recruit Templars (Steward)","Pendor Enhanced. Adds a 'Recruit Templars' option when talking to your Steward that adds 25 Custom Knighthood Order Knights and 25 Sergeants directly to your party.");
        ModuleRow(1,L,521,books,"books","4x book reading","Pendor Enhanced. Gain 28 instead of 7 progress per eligible hour. Keeps the usual Intelligence requirement and rewards.");
        Place(warning,"",R+2,517,363,26);
        warning.BackColor=Color.Transparent;warning.ForeColor=Russet;warning.Font=new Font("Georgia",9,FontStyle.Italic);
        pages[1].Add(warning);
        ActionButton(undo,"Previous settings",30,555,179,32,Cream);
        ActionButton(new Button(),"Select all",491,555,113,32,Cream).Click+=delegate{SelectMask(Package.All);};
        ActionButton(new Button(),"Clear all",612,555,112,32,Cream).Click+=delegate{SelectMask(192);};
        ActionButton(new Button(),"Defaults",732,555,118,32,Cream).Click+=delegate{SelectMask(Package.Defaults);};
        Place(status,"",32,604,816,36);status.BackColor=Color.Transparent;status.Font=new Font("Segoe UI",10);
        status.TextAlign=ContentAlignment.MiddleLeft;
        ActionButton(remove,"Uninstall",30,652,143,41,Cream);
        ActionButton(shortcut,"Add shortcut",183,652,159,41,Cream);
        ActionButton(install,"Install",491,652,179,41,Russet);
        ActionButton(play,"Play",680,652,170,41,Green);
        hints.SetToolTip(undo,"Restore this module's previous Tracker selection. Independent Pendor file edits keep their settings.");
        hints.SetToolTip(install,"Close Warband before applying changes. Your original WSE2 executable is preserved.");
        hints.SetToolTip(remove,"Remove the selected module's Tracker and restore recognized edits. Saved relations and registered item IDs remain.");
        PickPage(0);
        Disposed+=delegate{script.Dispose();hints.Dispose();BackgroundImage.Dispose();};
        ResumeLayout();
    }
    static Stream AssemblyResource(string key) {
        return System.Reflection.Assembly.GetExecutingAssembly().GetManifestResourceStream(key);
    }
    void Caption(string title,int x,int y,int width) {
        var l=Place(new Label(),title,x,y,width,20);
        l.BackColor=Color.Transparent;l.ForeColor=Color.FromArgb(105,75,42);
        l.Font=new Font("Segoe UI",8.5f,FontStyle.Bold);
    }
}
