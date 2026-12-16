using System;
using System.Drawing;
using System.IO;
using System.Reflection;
using System.Windows.Forms;

[assembly: AssemblyTitle("Soma")]
[assembly: AssemblyProduct("Soma")]
[assembly: AssemblyVersion("1.0.0.3")]

class Window : Form {
    protected static string Root=String.Empty;
    protected static bool Russian;
    protected static string T(string text) { return Russian ? Strings.Ru[text] : text; }
    protected static string At(string file) { return Path.Combine(Root, file); }
    protected static readonly Color Ink = Color.FromArgb(24,46,76);
    protected static readonly Color Blue = Color.FromArgb(29,87,173);
    protected static readonly Color Pale = Color.FromArgb(235,242,251);
    protected ComboBox language;
    readonly float scale;
    protected static void Init() {
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
    }

    protected Window(string title, int height) {
        Text = title;
        Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        StartPosition = FormStartPosition.CenterScreen;
        FormBorderStyle = FormBorderStyle.FixedSingle;
        MaximizeBox = false;
        Font = new Font("Segoe UI",10);
        ForeColor = Ink;
        BackColor = Color.White;
        AutoScaleMode = AutoScaleMode.None;
        using(var graphics = CreateGraphics()) scale = graphics.DpiX/96f;
        AutoScroll = true;
        ClientSize = new Size((int)(620*scale),Math.Min((int)(height*scale),Screen.FromControl(this).WorkingArea.Height-60));
    }
    protected void FinishLayout() {
        foreach(Control c in Controls) c.Scale(new SizeF(scale,scale));
        ResumeLayout();
    }

    protected Label Caption(string text, int y, int h, float size, bool bold) {
        var l = new Label {Text=text, AutoSize=false, Location=new Point(28,y), Size=new Size(564,h),
            TextAlign=ContentAlignment.MiddleLeft, UseMnemonic=false,
            Font=new Font("Segoe UI",size,bold ? FontStyle.Bold : FontStyle.Regular)};
        Controls.Add(l);
        return l;
    }

    protected void Header(string text, Action render) {
        var bar = new Panel {Dock=DockStyle.Top, BackColor=Ink, Height=70};
        Controls.Add(bar);
        bar.Controls.Add(new PictureBox {Image=Icon.ToBitmap(), SizeMode=PictureBoxSizeMode.Zoom,
            Location=new Point(26,16), Size=new Size(38,38)});
        bar.Controls.Add(new Label {Text=text, ForeColor=Color.White, Location=new Point(76,11),
            Size=new Size(360,46), TextAlign=ContentAlignment.MiddleLeft,Font=new Font("Segoe UI",16,FontStyle.Bold)});
        language = new ComboBox {DropDownStyle=ComboBoxStyle.DropDownList, Location=new Point(455,21),
            Width=137, AccessibleName=T("Language")};
        language.Items.AddRange(new object[]{"English",Strings.Language});
        language.SelectedIndex=Russian ? 1 : 0;
        language.SelectedIndexChanged += delegate {Russian=language.SelectedIndex==1; render();};
        bar.Controls.Add(language);
    }

    protected Button ActionButton(string title, int x, int y, int w, bool primary, Action action) {
        var b = new Button {Text=title,Location=new Point(x,y),Size=new Size(w,41),
            FlatStyle=FlatStyle.Flat,BackColor=primary?Blue:Pale,ForeColor=primary?Color.White:Ink,
            Cursor=Cursors.Hand,Font=new Font("Segoe UI",10,FontStyle.Bold)};
        b.FlatAppearance.BorderSize=0;
        b.Click += delegate {Try(action);};
        Controls.Add(b);
        return b;
    }
    protected void Try(Action action) {
        try {action();} catch(Exception ex) {MessageBox.Show(this,ex.Message,Text,MessageBoxButtons.OK,MessageBoxIcon.Error);}
    }
    protected static TextBox Field(string value, int top, int width) {
        return new TextBox {Location=new Point(28,top),Width=width,ReadOnly=true,Text=value,
            BackColor=Pale,ForeColor=Ink,BorderStyle=BorderStyle.FixedSingle};
    }
}
