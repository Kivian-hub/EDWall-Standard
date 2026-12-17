using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Reflection;
using System.Security.Cryptography;
using System.Security.Principal;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;

class Setup : Window {
    const string Marker = "Soma.install";
    const string Signature = "Soma Windows Setup 1";
    const string Library = "cfihos-2.0.0.sqlite";
    CheckBox pc, server;
    Button install, remove;
    ProgressBar progress;
    Label status;
    bool busy, done;
    static string Hash(Stream input) {
        using(var sha=SHA256.Create()) return BitConverter.ToString(sha.ComputeHash(input)).Replace("-","");
    }
    static string Digest(string path) {using(var f=File.OpenRead(path)) return Hash(f);}
    static void CheckPath(string path) {
        path=Path.GetFullPath(path);
        if(path.StartsWith(@"\\") || path.Substring(3).IndexOf(':')>=0 ||
           new DriveInfo(Path.GetPathRoot(path)).DriveType!=DriveType.Fixed)
            throw new IOException(T("Choose a folder on a local fixed drive."));
        for(string p=path;p!=null;p=Path.GetDirectoryName(p)) {
            try {
                if((File.GetAttributes(p)&FileAttributes.ReparsePoint)!=0) throw new IOException(T("Linked folders are not supported."));
            } catch(FileNotFoundException) {} catch(DirectoryNotFoundException) {}
        }
    }
    static string Installed() {
        CheckPath(At(Marker));
        if(!File.Exists(At(Marker))) {
            if(Directory.Exists(Root) && Directory.EnumerateFileSystemEntries(Root).Any())
                throw new IOException(T("Choose an empty directory. Existing files have been left in place."));
            return "";
        }
        var lines=File.ReadAllLines(At(Marker));
        if(lines.Length!=3 || lines[0]!=Signature || !new[]{"desktop","server","both","removed"}.Contains(lines[1]))
            throw new IOException(T("Unrecognized installation record."));
        return lines[1];
    }

    static IEnumerable<string> Targets(string entry,string mode) {
        if(mode=="" || mode=="removed") yield break;
        if(entry==Library) {
            if(mode!="server") {
                yield return @"Desktop\.local\library\"+Library;
                yield return @"Desktop\_internal\src\server\"+Library;
            }
            if(mode!="desktop") yield return @"Server\_internal\src\server\"+Library;
        } else if(entry.StartsWith("Desktop/") || entry=="SomaStart.exe") {
            if(mode!="server") yield return entry.Replace('/','\\');
        } else if(entry.StartsWith("Server/")) {
            if(mode!="desktop") yield return entry.Replace('/','\\');
        } else yield return entry;
    }

    static void Apply(string mode, Action<int> report) {
        CheckPath(Root);
        using(var guard=new Mutex(false,@"Local\SomaSetup-037A997C")) {
            try {if(!guard.WaitOne(0)) throw new IOException(T("Another setup is running."));}
            catch(AbandonedMutexException) {}
            try { Change(mode,report); } finally {guard.ReleaseMutex();}
        }
    }
    static void CheckServer(DirectoryInfo dir,HashSet<string> allowed) {
        foreach(var entry in dir.EnumerateFileSystemInfos()) {
            CheckPath(entry.FullName);
            if(entry is DirectoryInfo) CheckServer((DirectoryInfo)entry,allowed);
            else if(!allowed.Contains(entry.FullName)) throw new IOException(T("A file already exists.")+" "+entry.FullName);
        }
    }
    static void Change(string mode, Action<int> report) {
        string old=Installed();
        if(mode=="removed" && (old=="" || old=="removed")) throw new IOException(T("Soma is not installed here."));
        if(mode!="removed" && old!="" && old!="removed" && mode!=old) mode="both";
        bool host=ServerMode(mode) || ServerMode(old);
        bool manage=host && !extract;
        if(host && extract && (File.Exists(At(Machine.Config)) && !File.Exists(At("Soma.extract"))))
            throw new IOException(Machine.Name);
        if(host && Machine.Owned(Root) && extract) throw new IOException(Machine.Name);
        if(ServerMode(mode) && network==null) {
            if(File.Exists(At(Machine.Config))) network=Machine.Load(Root);
            else throw new IOException(T("Select a LAN address."));
        }
        foreach(var dir in new[]{".local",@"Desktop\.local","Server","ServiceState","ServicePublic","ServerData",Machine.Config,"Soma.extract"})
            CheckPath(At(dir));
        foreach(string pg in new[]{"Soma","SomaServer","SomaStart"}) {
            if(pg!="SomaServer" || !manage) foreach(var process in Process.GetProcessesByName(pg)) using(process) {
                string exe;
                try { exe=process.MainModule.FileName; } catch {continue;}
                if(exe.StartsWith(Root+"\\",StringComparison.OrdinalIgnoreCase))
                    throw new IOException(T("Close the installed applications before changing Soma."));
            }
        }
        var stage=Path.Combine(Path.GetDirectoryName(Root),".soma-setup-"+Guid.NewGuid().ToString("N"));
        var staged=new List<string>();
        var erase=new List<string>();
        var undo=new Stack<Action>();
        bool clean=true;
        bool registered=manage && Machine.Owned(Root);
        bool running=registered && Machine.Running(Root);
        Machine previous=registered?Machine.Load(Root):null;
        try {
            using(var stream=Assembly.GetExecutingAssembly().GetManifestResourceStream("payload")) {
                if(Hash(stream)!=Strings.Digest) throw new InvalidDataException(T("Setup integrity check failed."));
                stream.Position=0;
                using(var archive=new ZipArchive(stream,ZipArchiveMode.Read)) {
                    int n=0;
                    foreach(var entry in archive.Entries) {
                        string name=entry.FullName;
                        var known=Targets(name,old).ToList();
                        var selected=Targets(name,mode).ToList();
                        foreach(string path in known.Concat(selected).Distinct()) {
                            var dest=At(path);
                            CheckPath(dest);
                            if(File.Exists(dest)) {
                                if(!known.Contains(path)) throw new IOException(T("A file already exists.")+" "+dest);
                                string hash=Digest(dest);
                                bool same=hash==Strings.Files[name];
                                if(same && selected.Contains(path)) continue;
                                string[] earlier;
                                if(!same && (!Strings.Previous.TryGetValue(name,out earlier) || !earlier.Contains(hash))) throw new IOException(T("A managed file has changed. Save it separately first.")+" "+dest);
                                erase.Add(path);
                            }
                            if(!selected.Contains(path)) continue;
                            var pending=Path.Combine(stage,"new",path);
                            Directory.CreateDirectory(Path.GetDirectoryName(pending));
                            using(var output=new FileStream(pending,FileMode.CreateNew,FileAccess.Write))
                            using(var input=entry.Open()) input.CopyTo(output);
                            if(Digest(pending)!=Strings.Files[name]) throw new IOException(T("Setup integrity check failed."));
                            staged.Add(path);
                        }
                        report(5+85*(++n)/archive.Entries.Count);
                    }
                }
            }
            if(manage && ServerMode(mode) && Directory.Exists(At("Server"))) {
                var allowed=new HashSet<string>(Strings.Files.Keys.SelectMany(n=>Targets(n,mode)).Select(At),StringComparer.OrdinalIgnoreCase);
                CheckServer(new DirectoryInfo(At("Server")),allowed);
            }
            var newDir=Path.Combine(stage,"new");
            Directory.CreateDirectory(newDir);
            File.WriteAllLines(Path.Combine(newDir,Marker),new[]{Signature,mode,Strings.Revision});
            if(File.Exists(At(Marker))) erase.Add(Marker);
            if(mode!="removed") {
                foreach(var rel in mode=="server" ? new[]{"Soma.language"} : new[]{"Soma.language",@"Desktop\.local\language.txt"}) {
                    CheckPath(At(rel));
                    if(File.Exists(At(rel))) continue;
                    var lang=Path.Combine(newDir,rel);
                    Directory.CreateDirectory(Path.GetDirectoryName(lang));
                    File.WriteAllText(lang,Russian?"ru":"en");
                    staged.Add(rel);
                }
            }
            if(host) {
                if(File.Exists(At(Machine.Config))) erase.Add(Machine.Config);
                if(File.Exists(At("Soma.extract"))) erase.Add("Soma.extract");
                if(ServerMode(mode)) {
                    File.WriteAllLines(Path.Combine(newDir,Machine.Config),network.Lines);
                    staged.Add(Machine.Config);
                    if(extract) {
                        File.WriteAllText(Path.Combine(newDir,"Soma.extract"),"Offline");
                        staged.Add("Soma.extract");
                    }
                }
            }
            if(running) {
                Machine.Switch(Root,false);
                undo.Push(delegate {Machine.Switch(Root,true);});
            }
            staged.Add(Marker);
            Directory.CreateDirectory(Root);
            foreach(string rel in erase) {
                string path=At(rel), saved=Path.Combine(stage,"old",rel);
                Directory.CreateDirectory(Path.GetDirectoryName(saved));
                File.Move(path,saved);
                undo.Push(delegate {File.Move(saved,path);});
            }
            foreach(string rel in staged) {
                var path=At(rel);
                Directory.CreateDirectory(Path.GetDirectoryName(path));
                var temp=Path.Combine(newDir,rel);
                File.Move(temp,path);
                undo.Push(delegate {File.Move(path,temp);});
            }
            if(ServerMode(mode)) {
                if(manage) {
                    if(!registered) undo.Push(delegate {Deployment.Delete(Root);});
                    Deployment.Register(Root);
                    Deployment.Permissions(Root,user,mode=="both");
                    undo.Push(delegate {Machine.Switch(Root,false);});
                    Machine.Switch(Root,true);
                    undo.Push(delegate {Deployment.Firewall(Root,previous);});
                    Deployment.Firewall(Root,network);
                } else foreach(var dir in new[]{"ServerData","ServicePublic","ServiceState"})
                    Directory.CreateDirectory(At(dir));
            } else if(mode=="desktop" && Machine.Admin && !extract) {
                Deployment.DesktopPermissions(Root,user);
            } else if(manage) {
                Deployment.Firewall(Root,null);
                undo.Push(delegate {Deployment.Firewall(Root,previous);});
                Deployment.Delete(Root);
            }
            report(100);
        } catch {
            while(undo.Count!=0) {
                try {undo.Pop()();} catch {clean=false;}
            }
            if(!clean) throw new IOException(T("Recovery files are available in")+" "+stage);
            throw;
        } finally {
            if(clean && Directory.Exists(stage)) {
                CheckPath(stage);
                Directory.Delete(stage,true);
            }
        }
    }

    static bool ServerMode(string mode) {return mode=="both" || mode=="server";}
    static bool extract, showError;
    static Machine network;
    static SecurityIdentifier user=WindowsIdentity.GetCurrent().User;
    static string DefaultFolder(bool host) {
        string parent=Environment.GetFolderPath(host ? Environment.SpecialFolder.CommonApplicationData :
            Environment.SpecialFolder.LocalApplicationData);
        if(String.IsNullOrEmpty(parent)) parent=Environment.GetEnvironmentVariable(host?"ProgramData":"LOCALAPPDATA");
        if(String.IsNullOrEmpty(parent) || !Path.IsPathRooted(parent))
            parent=Path.Combine(Path.GetPathRoot(Environment.SystemDirectory),"ProgramData");
        return Path.Combine(parent,"Soma");
    }
    static string Folder(string value) {
        if(value.Length<4 || value[1]!=':' || (value[2]!='\\' && value[2]!='/'))
            throw new IOException(T("Choose a folder on a local fixed drive."));
        var result=Path.GetFullPath(value).TrimEnd('\\');
        if(result.Length>3) CheckPath(result);
        if(result.Length<4 || result.Length>145 || result.Contains("%"))
            throw new IOException(T("Choose a shorter local folder below the drive root."));
        return result;
    }
    static void Execute(string mode) {
        var old=Installed();
        bool host=ServerMode(mode) || ServerMode(old);
        bool elevate=host && !extract;
        if(!elevate && !Machine.Admin && !extract) {
            try {Apply(mode,delegate {});return;}
            catch(UnauthorizedAccessException) {elevate=true;}
        }
        if(elevate && !Machine.Admin) {
            string args="--elevated --user "+user.Value+" --target \""+Root+"\" "+(mode=="removed"?"--uninstall":"--install "+mode);
            if(network!=null) args+=" --lan "+network.Cidr+" --port "+network.Port+(network.Public?" --public":"");
            if(Russian) args+=" --ru";
            using(var process=Process.Start(new ProcessStartInfo(Application.ExecutablePath,args) {
                UseShellExecute=true,Verb="runas",WorkingDirectory=Path.GetDirectoryName(Application.ExecutablePath)
            })) {
                process.WaitForExit();
                if(process.ExitCode!=0) throw new IOException(T("Setup could not finish. Check the folder and server settings."));
            }
        } else Apply(mode,delegate {});
    }

    TextBox folder;
    ComboBox addresses;
    NumericUpDown port;
    CheckBox allowPublic;
    bool custom;
    string prior;
    void Discover() {
        try {
            Root=Folder(folder.Text);
            prior=Installed();
            network=File.Exists(At(Machine.Config))?Machine.Load(Root):null;
            if(network!=null) {
                addresses.SelectedItem=network.Cidr;
                port.Value=network.Port;
                allowPublic.Checked=network.Public;
            } else allowPublic.Checked=false;
            if(prior=="desktop" || prior=="both") pc.Checked=true;
            if(prior=="server") pc.Checked=false;
            if(ServerMode(prior)) server.Checked=true;
            status.Text=T("Includes CFIHOS Extended 2.0.0. Keep this setup private.");
        } catch(Exception ex) {prior="";status.Text=ex.Message;}
        UpdateOptions();
    }
    void UpdateOptions() {
        if(busy || done) return;
        pc.Enabled=prior!="desktop" && prior!="both";
        server.Enabled=!ServerMode(prior);
        addresses.Enabled=port.Enabled=allowPublic.Enabled=server.Checked;
        bool active=prior!="" && prior!="removed";
        remove.Visible=active;
        install.Text=active?T("Repair or add"):T("Install");
        install.Enabled=pc.Checked || server.Checked;
    }
    CheckBox Option(string text,int y,bool value) {
        var c=new CheckBox {Text=text,Location=new Point(28,y),Size=new Size(560,30),Checked=value,
            Font=new Font("Segoe UI",11,FontStyle.Bold)};
        Controls.Add(c);
        return c;
    }
    Setup(bool selected) : base("Soma Setup",595) {
        custom=selected;
        Render();
        Discover();
        FormClosing+=delegate(object sender,FormClosingEventArgs e){e.Cancel=busy;};
    }
    void Render() {
        bool desktop=pc==null ? prior!="server" : pc.Checked;
        bool host=server==null ? ServerMode(prior) : server.Checked;
        string path=folder==null?Root:folder.Text;
        string ip=addresses==null?null:addresses.Text;
        decimal number=port==null?8743:port.Value;
        bool pub=allowPublic!=null && allowPublic.Checked;
        SuspendLayout();
        while(Controls.Count>0) Controls[0].Dispose();
        Header(T("Soma Setup"),Render);
        Caption(T("Installation folder"),84,25,10,true);
        folder=Field(path,117,429);
        folder.ReadOnly=false;
        folder.AccessibleName=T("Installation folder");
        Controls.Add(folder);
        ActionButton(T("Browse…"),469,108,123,false,delegate {
            using(var dialog=new FolderBrowserDialog {SelectedPath=folder.Text,Description=T("Installation folder"),
                   RootFolder=Environment.SpecialFolder.Desktop}) {
                if(dialog.ShowDialog(this)==DialogResult.OK) folder.Text=dialog.SelectedPath;
            }
        });
        pc=Option(T("PC  ·  Soma Desktop"),164,desktop);
        Caption(T("Desktop editor, browser editor and training project."),193,30,10,false);
        server=Option(T("Server  ·  Soma Server"),235,host);
        Caption(T("Windows service with automatic startup. Requires administrator rights."),265,43,10,false);
        Caption(T("LAN address and prefix"),314,25,10,true).Width=365;
        var label=Caption(T("HTTPS port"),314,25,10,true);
        label.Left=424;label.Width=164;
        addresses=new ComboBox {Location=new Point(28,345),Width=375,DropDownStyle=ComboBoxStyle.DropDownList};
        addresses.Items.AddRange(Machine.Interfaces().Distinct().ToArray());
        if(addresses.Items.Count>0) addresses.SelectedIndex=0;
        if(ip!=null) addresses.SelectedItem=ip;
        Controls.Add(addresses);
        port=new NumericUpDown {Location=new Point(424,345),Width=168,Minimum=1024,Maximum=65535,Value=number};
        Controls.Add(port);
        allowPublic=new CheckBox {Location=new Point(28,385),Size=new Size(564,49),Checked=pub,
            Text=T("Also allow this subnet on the Windows Public profile. Only use on a trusted LAN.")};
        Controls.Add(allowPublic);
        status=Caption(T("Includes CFIHOS Extended 2.0.0. Keep this setup private."),437,62,10,false);
        progress=new ProgressBar {Location=new Point(28,502),Size=new Size(564,6),Visible=false};
        Controls.Add(progress);
        remove=ActionButton(T("Uninstall"),28,527,152,false,delegate {
            if(MessageBox.Show(this,T("Remove the programs and keep all project data?"),Text,
                MessageBoxButtons.YesNo,MessageBoxIcon.Question,MessageBoxDefaultButton.Button2)==DialogResult.Yes)
                Begin("removed");
        });
        CancelButton=ActionButton(T("Cancel"),214,527,133,false,Close);
        install=ActionButton(T("Install"),362,527,230,true,delegate {
            if(done) {
                if(File.Exists(At("Soma.exe"))) Process.Start(new ProcessStartInfo(At("Soma.exe")) {
                    UseShellExecute=false, WorkingDirectory=Root
                });
                Close();
            } else Begin(pc.Checked?(server.Checked?"both":"desktop"):"server");
        });
        pc.CheckedChanged+=delegate {UpdateOptions();};
        server.CheckedChanged+=delegate {
            if(!custom) {folder.Text=DefaultFolder(server.Checked);custom=false;}
            UpdateOptions();
        };
        folder.TextChanged+=delegate {custom=true;Discover();};
        AcceptButton=install;
        UpdateOptions();
        FinishLayout();
    }
    void Begin(string mode) {
        Root=Folder(folder.Text);
        network=null;
        if(mode!="removed" && (ServerMode(mode)||ServerMode(Installed()))) {
            if(addresses.SelectedIndex<0) {
                status.Text=T("Connect to a private IPv4 LAN and reopen setup.");
                return;
            }
            network=new Machine(addresses.Text,(int)port.Value,allowPublic.Checked);
        }
        RunInstall(mode);
    }
    async void RunInstall(string mode) {
        busy=true;
        foreach(Control c in Controls) if(!(c is Label)) c.Enabled=false;
        progress.Visible=true;
        progress.Style=ProgressBarStyle.Marquee;
        status.Text=T("Checking files and updating the installation…");
        try {
            await Task.Run(()=>Execute(mode));
            done=true;
            remove.Visible=false;
            var cancel=(Button)CancelButton;
            cancel.Text=T("Close");
            cancel.Enabled=true;
            status.Text=mode=="removed"?T("Soma removed. Your data is still in the installation folder."):T("Soma is ready. Use Soma.exe to open the installed applications.");
            install.Text=mode=="removed"?T("Close"):T("Open Soma");
            install.Enabled=true;
        } catch(Exception e) {
            status.Text=e.Message;
            foreach(Control c in Controls) c.Enabled=true;
        } finally { busy=false;progress.Visible=false;UpdateOptions(); }
    }
    [STAThread] static int Main(string[] args) {
        string mode=null,ip=null,target=null;
        int port=8743;
        bool pub=false;
        try {
            for(int i=0;i<args.Length;i++) {
                if(args[i]=="--target") target=Folder(args[++i]);
                else if(args[i]=="--user" && showError) user=new SecurityIdentifier(args[++i]);
                else if(args[i]=="--ru") Russian=true;
                else if(args[i]=="--extract") extract=true;
                else if(args[i]=="--lan") ip=args[++i];
                else if(args[i]=="--port") port=int.Parse(args[++i]);
                else if(args[i]=="--public") pub=true;
                else if(args[i]=="--elevated") {
                    if(!Machine.Admin) return 1;
                    showError=true;
                } else if(args[i]=="--install" && mode==null) {
                    mode=args[++i];
                    if(!new[]{"desktop","server","both"}.Contains(mode)) return 2;
                } else if(args[i]=="--uninstall" && mode==null) mode="removed";
                else return 2;
            }
            Root=target??DefaultFolder(ServerMode(mode));
            if(mode!=null) {
                if(ip!=null) network=new Machine(ip,port,pub);
                Execute(mode);
            } else {
                Init();
                try {
                    Installed();
                    CheckPath(At("Soma.language"));
                    string lang=File.Exists(At(@".local\Soma.language"))?At(@".local\Soma.language"):At("Soma.language");
                    CheckPath(lang);
                    if(File.Exists(lang)) Russian=File.ReadAllText(lang).Trim()=="ru";
                } catch(IOException) {}
                var setup=new Setup(target!=null);
                Application.Run(setup);
            }
            return 0;
        } catch(Exception ex) {
            if(args.Length==0 || showError) MessageBox.Show(ex.Message,"Soma Setup",MessageBoxButtons.OK,MessageBoxIcon.Error);
            else Console.Error.WriteLine(ex.Message);
            return 1;
        }
    }
}
