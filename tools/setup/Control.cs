using System;
using System.IO;
using System.Drawing;
using System.Diagnostics;
using System.Text;
using System.Windows.Forms;

class ControlPanel : Window {
    Process server;
    TextBox key, address;
    Button start, open, show;
    Label state;
    Timer monitor;
    string adminKey="";
    string url="";
    bool HasServer {get {return File.Exists(At(@"Server\SomaServer.exe"));}}
    bool HasPC {get {return File.Exists(At(@"Desktop\Soma.exe"));}}

    Process Run(string directory,string arguments) {
        var info=new ProcessStartInfo(At(@"Server\SomaServer.exe"),
            "--language "+(Russian?"ru":"en")+" \""+directory+"\" "+arguments);
        info.WorkingDirectory=At("Server");
        info.UseShellExecute=false;
        info.CreateNoWindow=true;
        info.RedirectStandardInput=true;
        info.RedirectStandardOutput=true;
        info.RedirectStandardError=true;
        info.StandardOutputEncoding=Encoding.UTF8;
        info.StandardErrorEncoding=Encoding.UTF8;
        string temp=At("Runtime");
        Directory.CreateDirectory(temp);
        foreach(var name in new[]{"TEMP","TMP","TMPDIR","APPDATA","LOCALAPPDATA","USERPROFILE","HOME"})
            info.EnvironmentVariables[name]=temp;
        info.EnvironmentVariables["PYTHONIOENCODING"]="utf-8";
        return Process.Start(info);
    }

    string Command(string dir,string args) {
        using(var proc=Run(dir,args)) {
            string output=proc.StandardOutput.ReadToEnd();
            string error=proc.StandardError.ReadToEnd();
            proc.WaitForExit();
            if(proc.ExitCode!=0) throw new IOException(error);
            return output.Trim();
        }
    }
    void StartServer() {
        var home=At("ServerData");
        if(!Directory.Exists(home)) {
            string temp=At("NewServer-"+Guid.NewGuid().ToString("N"));
            Command(temp,"init");
            string token=Command(temp,"issue admin");
            if(token.Length<32) throw new IOException(T("Could not create the administrator key."));
            Command(temp,"role admin Administrator");
            Directory.Move(temp,home);
            adminKey=token;
            key.Text=adminKey;
            show.Enabled=true;
        }
        var child=Run(home,"serve --stdin");
        string line=child.StandardOutput.ReadLine();
        Uri uri;
        if(!Uri.TryCreate(line,UriKind.Absolute,out uri) || uri.Host!="127.0.0.1" || uri.Scheme!="http") {
            child.StandardInput.Close();
            var reason=child.StandardError.ReadToEnd();
            child.Dispose();
            throw new IOException(reason.Length>0 ? reason : T("Server failed to start."));
        }
        server=child;
        url=line;
        RefreshStatus();
    }

    void StopServer() {
        if(server==null) return;
        if(!server.HasExited) {
            server.StandardInput.Close();
            if(!server.WaitForExit(30000)) throw new IOException(T("Waiting for active requests to finish."));
        }
        server.Dispose();
        server=null;
        url="";
        RefreshStatus();
    }
    void RefreshStatus() {
        bool active=server!=null;
        state.Text=active?T("Running on this computer"):T("Stopped");
        address.Text=url;
        start.Text=active?T("Stop server"):T("Start server");
        open.Enabled=active;
        state.ForeColor=active ? Color.SeaGreen : Ink;
    }
    void OpenApp(string file) {
        if(file=="SomaStart.exe") Directory.CreateDirectory(@"D:\Soma\.local\tmp");
        var app=new ProcessStartInfo(At(file));
        app.WorkingDirectory=Path.GetDirectoryName(app.FileName);
        app.UseShellExecute=false;
        var runtime=At("Runtime");
        Directory.CreateDirectory(runtime);
        foreach(string name in new[]{"TEMP","TMP","TMPDIR"}) app.EnvironmentVariables[name]=runtime;
        Process.Start(app);
    }
    ControlPanel():base("Soma",HasHeight()) {
        Render();
        monitor=new Timer {Interval=1100};
        monitor.Tick+=delegate {if(server!=null && server.HasExited) StopServer();};
        monitor.Start();
        FormClosing+=delegate(object sender,FormClosingEventArgs e) {
            try { StopServer(); }
            catch(Exception ex) {e.Cancel=true; MessageBox.Show(this,ex.Message,Text);}
        };
    }
    static int HasHeight() {
        return 170+(File.Exists(At(@"Desktop\Soma.exe"))?140:0)+(File.Exists(At(@"Server\SomaServer.exe"))?348:0);
    }
    void Render() {
        SuspendLayout();
        while(Controls.Count>0) Controls[0].Dispose();
        Header("Soma",delegate {Try(delegate { File.WriteAllText(At("Soma.language"),Russian?"ru":"en"); Render(); });});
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
            state.Left=260; state.Width=332; state.TextAlign=ContentAlignment.MiddleRight;
            address=Field(url,y+46,564);
            address.AccessibleName=T("Server address");
            Controls.Add(address);
            start=ActionButton("",28,y+89,270,true,delegate {if(server==null) StartServer(); else StopServer();});
            open=ActionButton(T("Open editor"),312,y+89,280,false,delegate {Process.Start(url);});
            Caption(T("Administrator key"),y+149,29,11,true);
            key=Field(adminKey,y+184,398);
            key.AccessibleName=T("Administrator key");
            key.UseSystemPasswordChar=true;
            Controls.Add(key);
            show=ActionButton(T("Show key"),440,y+176,152,false,delegate {
                key.UseSystemPasswordChar=!key.UseSystemPasswordChar;
                show.Text=key.UseSystemPasswordChar ? T("Show key") : T("Hide key");
                if(!key.UseSystemPasswordChar) {key.Focus();key.SelectAll();}
            });
            show.Enabled=adminKey.Length>0;
            Caption(T("First start creates an admin key. Save it securely before closing this window. On later starts use your saved key to sign in."),y+224,65,10,false);
            Caption(T("Closing this window stops the server."),y+291,36,10,true);
            RefreshStatus();
            y+=348;
        }
        ActionButton(T("Open folder"),28,y,270,false,delegate {Process.Start(Root);});
        ActionButton(T("Instructions"),312,y,280,false,delegate {Process.Start("notepad.exe","\""+At("Guide.txt")+"\"");});
        FinishLayout();
    }
    [STAThread] static void Main() {
        Root=AppDomain.CurrentDomain.BaseDirectory.TrimEnd('\\');
        Init();
        if(!File.Exists(At("Soma.install"))) return;
        Russian=File.Exists(At("Soma.language")) && File.ReadAllText(At("Soma.language")).Trim()=="ru";
        Application.Run(new ControlPanel());
    }
}
