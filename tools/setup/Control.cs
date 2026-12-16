using System;
using System.IO;
using System.Drawing;
using System.Diagnostics;
using System.Text;
using System.Security.Cryptography;
using System.Windows.Forms;

class ControlPanel : Window {
    TextBox address;
    Button start, open;
    Label state;
    Timer monitor;
    bool HasServer {get {return File.Exists(At(@"Server\SomaService.exe"));}}
    bool HasPC {get {return File.Exists(At(@"Desktop\Soma.exe"));}}

    void RefreshStatus() {
        bool active=false,available=false;
        try {
            address.Text=Machine.Load(Root).Url;
            available=Machine.Owned(Root);
            active=available && Machine.Running(Root);
        } catch(Exception) {available=false;}
        state.Text=active?T("Service running"):available?T("Stopped"):T("Service unavailable");
        start.Text=active?T("Stop server"):T("Start server");
        start.Enabled=available;
        open.Enabled=active;
        state.ForeColor=active ? Color.SeaGreen : Ink;
    }
    void Manage(string action) {
        Process.Start(new ProcessStartInfo(Application.ExecutablePath,action+(Russian?" --ru":"")) {
            UseShellExecute=true,Verb="runas",WorkingDirectory=Root
        });
    }
    static void ShowKey() {
        string file=At(@"ServiceState\FirstKey.bin");
        if(!File.Exists(file)) {
            MessageBox.Show(T("The initial key has already been collected. See the instructions to rotate it."),"Soma");
            return;
        }
        using(var form=new KeyWindow(file)) form.ShowDialog();
    }
    sealed class KeyWindow : Window {
        internal KeyWindow(string file):base(T("Administrator key"),205) {
            SuspendLayout();
            Caption(T("Save this key privately. Confirm to remove the recovery copy."),10,52,10,true);
            var key=Field(Encoding.UTF8.GetString(ProtectedData.Unprotect(File.ReadAllBytes(file),
                null,DataProtectionScope.LocalMachine)),76,564);
            key.UseSystemPasswordChar=true;
            Controls.Add(key);
            Button toggle=null;
            toggle=ActionButton(T("Show key"),28,138,200,false,delegate {
                key.UseSystemPasswordChar=!key.UseSystemPasswordChar;
                toggle.Text=key.UseSystemPasswordChar?T("Show key"):T("Hide key");
                if(!key.UseSystemPasswordChar) {key.Focus();key.SelectAll();}
            });
            ActionButton(T("I saved the key"),287,138,305,true,delegate {File.Delete(file);Close();});
            FinishLayout();
        }
    }
    void OpenApp(string file) {
        var app=new ProcessStartInfo(At(file));
        app.WorkingDirectory=Path.GetDirectoryName(app.FileName);
        app.UseShellExecute=false;
        var runtime=At(@".local\tmp");
        Directory.CreateDirectory(runtime);
        foreach(string name in new[]{"TEMP","TMP","TMPDIR"}) app.EnvironmentVariables[name]=runtime;
        Process.Start(app);
    }
    ControlPanel():base("Soma",HasHeight()) {
        Render();
        monitor=new Timer {Interval=1600};
        monitor.Tick+=delegate {if(HasServer) RefreshStatus();};
        monitor.Start();
        FormClosed+=delegate {monitor.Dispose();};
    }
    static int HasHeight() {
        return 170+(File.Exists(At(@"Desktop\Soma.exe"))?140:0)+(File.Exists(At(@"Server\SomaService.exe"))?335:0);
    }
    void Render() {
        SuspendLayout();
        while(Controls.Count>0) Controls[0].Dispose();
        Header("Soma",delegate {Try(delegate {Directory.CreateDirectory(At(".local"));File.WriteAllText(At(@".local\Soma.language"),Russian?"ru":"en");Render();});});
        int y=90;
        if(HasPC) {
            Caption("Soma Desktop",y,32,14,true);
            Caption(T("Use Desktop for your projects. Training runs in a separate workspace."),y+32,40,10,false);
            ActionButton(T("Open Desktop"),28,y+79,270,true,delegate {OpenApp(@"Desktop\Soma.exe");});
            ActionButton(T("Open training project"),312,y+79,280,false,delegate {OpenApp("SomaStart.exe");});
            y+=140;
        }
        if(HasServer) {
            Caption("Soma Server",y,33,14,true).Width=214;
            state=Caption("",y,33,10,true);
            state.Left=260;state.Width=332;state.TextAlign=ContentAlignment.MiddleRight;
            address=Field("",y+46,564);
            address.AccessibleName=T("Server address");
            Controls.Add(address);
            start=ActionButton("",28,y+89,270,false,delegate {Manage(Machine.Running(Root)?"--stop":"--start");});
            open=ActionButton(T("Open editor"),312,y+89,280,true,delegate {Process.Start(Machine.Load(Root).Url);});
            ActionButton(T("Administrator key"),28,y+144,270,false,delegate {Manage("--key");});
            ActionButton(T("Certificate"),312,y+144,280,false,delegate {Process.Start(At(@"ServicePublic\SomaServer.cer"));});
            Caption(T("The service continues after you close Soma. Share the address and verify the certificate before signing in."),y+194,63,10,false);
            string cert=At(@"ServicePublic\SomaServer.cer");
            Caption("SHA-256",y+254,26,9,true);
            using(var hash=SHA256.Create()) {
                var print=Field(File.Exists(cert)?BitConverter.ToString(hash.ComputeHash(File.ReadAllBytes(cert))).Replace("-",""):"",y+283,564);
                print.Font=new Font("Consolas",9);
                Controls.Add(print);
            }
            RefreshStatus();
            y+=335;
        }
        ActionButton(T("Open folder"),28,y,270,false,delegate {Process.Start(Root);});
        ActionButton(T("Instructions"),312,y,280,false,delegate {Process.Start(Path.Combine(Environment.SystemDirectory,"notepad.exe"),"\""+At("Guide.txt")+"\"");});
        FinishLayout();
    }
    [STAThread] static void Main(string[] args) {
        Root=AppDomain.CurrentDomain.BaseDirectory.TrimEnd('\\');
        Init();
        try {
            if(!File.Exists(At("Soma.install"))) return;
            Russian=args.Length>0?Array.IndexOf(args,"--ru")>=0:File.ReadAllText(File.Exists(At(@".local\Soma.language"))?At(@".local\Soma.language"):At("Soma.language")).Trim()=="ru";
            if(args.Length==0) Application.Run(new ControlPanel());
            else if(Machine.Admin && Machine.Owned(Root)) {
                if(args[0]=="--key") ShowKey();
                else if(args[0]=="--start" || args[0]=="--stop") Machine.Switch(Root,args[0]=="--start");
            }
        } catch(Exception ex) {MessageBox.Show(ex.Message,"Soma",MessageBoxButtons.OK,MessageBoxIcon.Error);}
    }
}
