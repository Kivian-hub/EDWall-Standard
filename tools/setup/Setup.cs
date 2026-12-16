using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Reflection;
using System.Security.Cryptography;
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
        if(!path.StartsWith(@"D:\Soma\",StringComparison.OrdinalIgnoreCase) ||
           path.Substring(3).IndexOf(':')>=0) throw new IOException(T("Choose a directory inside D:/Soma."));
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
    static void Change(string mode, Action<int> report) {
        string old=Installed();
        if(mode=="removed" && (old=="" || old=="removed")) throw new IOException(T("Soma is not installed here."));
        if(mode!="removed" && old!="" && old!="removed" && mode!=old) mode="both";
        foreach(string pg in new[]{"Soma","SomaServer","SomaStart"}) {
            foreach(var process in Process.GetProcessesByName(pg)) using(process) {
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
                                bool same=Digest(dest)==Strings.Files[name];
                                if(same && selected.Contains(path)) continue;
                                if(!same) throw new IOException(T("A managed file has changed. Save it separately first.")+" "+dest);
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

    CheckBox Option(string title, int y, bool value) {
        var c=new CheckBox {Text=title,Location=new Point(28,y),Size=new Size(558,30),Checked=value,
            Font=new Font("Segoe UI",12,FontStyle.Bold)};
        c.CheckedChanged+=delegate { if(install!=null) install.Enabled=pc.Checked||server.Checked; };
        Controls.Add(c);
        return c;
    }
    Setup(string old) : base("Soma Setup",528) {
        string prior=old;
        Action render=null;
        render=delegate {
            bool desktop=pc==null ? prior!="server" : pc.Checked;
            bool host=server==null ? prior=="both" || prior=="server" : server.Checked;
            SuspendLayout();
            while(Controls.Count>0) Controls[0].Dispose();
            Header(T("Soma Setup"),render);
            Caption(T("Install on this computer"),87,38,16,true);
            pc=Option(T("PC  ·  Soma Desktop"),139,desktop);
            server=Option(T("Server  ·  Soma Server"),219,host);
            pc.Enabled=prior!="desktop" && prior!="both";
            server.Enabled=prior!="server" && prior!="both";
            var detail=Caption(T("Desktop editor, browser editor and training project."),172,36,10,false);
            detail.Left=49; detail.Width=543;
            detail=Caption(T("Local server with accounts, access control and review."),252,36,10,false);
            detail.Left=49; detail.Width=543;
            Caption(T("Installation folder"),303,25,10,true);
            Controls.Add(Field(Root,332,564));
            status=Caption(T("Includes CFIHOS Extended 2.0.0. Keep this setup private."),365,43,10,false);
            progress=new ProgressBar {Location=new Point(28,412),Size=new Size(564,6),Visible=false};
            Controls.Add(progress);
            bool active=prior!="" && prior!="removed";
            remove=ActionButton(T("Uninstall"),28,453,152,false,delegate {
                if(MessageBox.Show(this,T("Remove the programs and keep all project data?"),Text,
                    MessageBoxButtons.YesNo,MessageBoxIcon.Question,MessageBoxDefaultButton.Button2)==DialogResult.Yes)
                    Begin("removed");
            });
            remove.Visible=active;
            var cancel=ActionButton(T("Cancel"),214,453,133,false,Close);
            CancelButton=cancel;
            install=ActionButton(active ? T("Repair or add") : T("Install"),362,453,230,true,delegate {
                if(done) {
                    if(File.Exists(At("Soma.exe"))) Process.Start(new ProcessStartInfo(At("Soma.exe")) {
                        UseShellExecute=false, WorkingDirectory=Root
                    });
                    Close();
                } else Begin(pc.Checked?(server.Checked?"both":"desktop"):"server");
            });
            install.Enabled=pc.Checked||server.Checked;
            AcceptButton=install;
            FinishLayout();
        };
        render();
        FormClosing+=delegate(object sender,FormClosingEventArgs e){e.Cancel=busy;};
    }

    async void Begin(string mode) {
        busy=true;
        foreach(Control c in Controls) if(c is Button || c is Panel || c is CheckBox) c.Enabled=false;
        progress.Visible=true;
        status.Text=T("Checking files and updating the installation…");
        var notify=new Progress<int>(n=>progress.Value=n);
        try {
            await Task.Run(()=>Apply(mode,((IProgress<int>)notify).Report));
            done=true;
            remove.Visible=false;
            var cancel=(Button)CancelButton;
            cancel.Visible=mode!="removed";
            cancel.Text=T("Close");
            cancel.Enabled=true;
            status.Text=mode=="removed"?T("Soma removed. Your data is still in the installation folder."):T("Soma is ready. Use Soma.exe to open the installed applications.");
            install.Text=mode=="removed"?T("Close"):T("Open Soma");
            install.Enabled=true;
        } catch(Exception e) {
            status.Text=e.Message;
            foreach(Control c in Controls) if(c is Button || c is Panel) c.Enabled=true;
            progress.Visible=false;
        } finally { busy=false; }
    }

    [STAThread] static int Main(string[] args) {
        Root=@"D:\Soma\Installed";
        string mode=null;
        try {
            for(int i=0;i<args.Length;i++) {
                if(args[i]=="--target") Root=Path.GetFullPath(args[++i]).TrimEnd('\\');
                else if(args[i]=="--ru") Russian=true;
                else if(args[i]=="--install" && mode==null) {
                    mode=args[++i];
                    if(!new[]{"desktop","server","both"}.Contains(mode)) return 2;
                }
                else if(args[i]=="--uninstall" && mode==null) mode="removed";
                else return 2;
            }
            if(mode!=null) {
                Apply(mode,delegate {});
            } else {
                Init();
                var prior=Installed();
                CheckPath(At("Soma.language"));
                if(File.Exists(At("Soma.language"))) Russian=File.ReadAllText(At("Soma.language")).Trim()=="ru";
                Application.Run(new Setup(prior));
            }
            return 0;
        } catch(Exception ex) {
            if(args.Length==0) MessageBox.Show(ex.Message,"Soma Setup",MessageBoxButtons.OK,MessageBoxIcon.Error);
            else Console.Error.WriteLine(ex.Message);
            return 1;
        }
    }
}
