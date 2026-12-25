using System;
using System.Diagnostics;
using System.IO;
using System.Net;
using System.Security.Cryptography;
using System.Security.Cryptography.X509Certificates;
using System.ServiceProcess;
using System.Text;
using System.Threading;

sealed class SomaService : ServiceBase {
    readonly string root=Directory.GetParent(AppDomain.CurrentDomain.BaseDirectory.TrimEnd('\\')).FullName;
    string At(string file) {return Path.Combine(root,file);}
    Process child;
    volatile bool stopping;
    readonly bool interactive;
    SomaService(bool console) {
        ServiceName=Machine.Name;
        CanShutdown=true;
        interactive=console;
    }
    Process Run(string args) {
        var info=new ProcessStartInfo(At(@"Server\SomaServer.exe"),
            "--language "+(File.ReadAllText(At("Soma.language")).Trim()=="ru"?"ru":"en")+
            " \""+At("ServerData")+"\" "+args);
        info.WorkingDirectory=At("Server");
        info.UseShellExecute=false;
        info.CreateNoWindow=true;
        info.RedirectStandardInput=true;
        info.RedirectStandardOutput=true;
        info.RedirectStandardError=true;
        info.StandardOutputEncoding=Encoding.UTF8;
        info.StandardErrorEncoding=Encoding.UTF8;
        var temp=At(@"ServiceState\Runtime");
        Directory.CreateDirectory(temp);
        foreach(var name in new[]{"TEMP","TMP","TMPDIR","APPDATA","LOCALAPPDATA","USERPROFILE","HOME"})
            info.EnvironmentVariables[name]=temp;
        info.EnvironmentVariables["PYTHONIOENCODING"]="utf-8";
        return Process.Start(info);
    }
    string Command(string args) {
        using(var proc=Run(args)) {
            var errorTask=proc.StandardError.ReadToEndAsync();
            string output=proc.StandardOutput.ReadToEnd();
            string error=errorTask.GetAwaiter().GetResult();
            proc.WaitForExit();
            if(proc.ExitCode!=0) throw new IOException(error);
            return output.Trim();
        }
    }
    static string Pem(string type,byte[] bytes) {
        return "-----BEGIN "+type+"-----\r\n"+Convert.ToBase64String(bytes,Base64FormattingOptions.InsertLineBreaks)
            +"\r\n-----END "+type+"-----\r\n";
    }
    void Certificate(string ip,string cert,string key) {
        var stamp=At(@"ServiceState\identity");
        var publish=At(@"ServicePublic\SomaServer.cer");
        string identity=Environment.MachineName+" "+ip;
        if(File.Exists(stamp) && File.ReadAllText(stamp)==identity &&
           File.Exists(cert) && File.Exists(key) && File.Exists(publish)) {
            using(var current=new X509Certificate2(publish))
                if(current.NotAfter>DateTime.Now.AddDays(14)) return;
        }
        File.Delete(stamp);
        var options=new CngKeyCreationParameters {ExportPolicy=CngExportPolicies.AllowPlaintextExport};
        options.Parameters.Add(new CngProperty("Length",BitConverter.GetBytes(3072),CngPropertyOptions.None));
        using(var handle=CngKey.Create(CngAlgorithm.Rsa,null,options))
        using(var rsa=new RSACng(handle)) {
            var request=new CertificateRequest("CN=Soma Server",rsa,HashAlgorithmName.SHA256,RSASignaturePadding.Pkcs1);
            var names=new SubjectAlternativeNameBuilder();
            names.AddIpAddress(IPAddress.Parse(ip));
            names.AddIpAddress(IPAddress.Loopback);
            names.AddDnsName("localhost");
            names.AddDnsName(Environment.MachineName);
            request.CertificateExtensions.Add(names.Build());
            request.CertificateExtensions.Add(new X509BasicConstraintsExtension(false,false,0,true));
            request.CertificateExtensions.Add(new X509KeyUsageExtension(X509KeyUsageFlags.DigitalSignature |
                X509KeyUsageFlags.KeyEncipherment,true));
            request.CertificateExtensions.Add(new X509EnhancedKeyUsageExtension(
                new OidCollection {new Oid("1.3.6.1.5.5.7.3.1")},false));
            var now=DateTimeOffset.UtcNow;
            using(var result=request.CreateSelfSigned(now.AddMinutes(-5),now.AddDays(365))) {
                File.WriteAllText(key,Pem("PRIVATE KEY",handle.Export(CngKeyBlobFormat.Pkcs8PrivateBlob)),Encoding.ASCII);
                File.WriteAllText(cert,Pem("CERTIFICATE",result.RawData),Encoding.ASCII);
                File.WriteAllBytes(publish,result.RawData);
                File.WriteAllText(stamp,identity);
            }
        }
    }
    protected override void OnStart(string[] args) {
        stopping=false;
        if(!interactive) RequestAdditionalTime(90000);
        try {
            var net=Machine.Load(root);
            var cert=At(@"ServiceState\server.pem");
            var key=At(@"ServiceState\private.pem");
            Certificate(net.IP,cert,key);
            var pending=At(@"ServiceState\initializing");
            if(Directory.GetFileSystemEntries(At("ServerData")).Length==0) {
                File.WriteAllText(pending,"init");
                Command("init");
            }
            if(File.Exists(pending)) {
                var secret=At(@"ServiceState\FirstKey.bin");
                string token;
                try {token=Command("issue admin");}
                catch(IOException) {token=Command("rotate admin");}
                if(token.Length<32) throw new IOException("Invalid initial key.");
                File.WriteAllBytes(secret,ProtectedData.Protect(Encoding.UTF8.GetBytes(token),null,DataProtectionScope.LocalMachine));
                Command("role admin Administrator");
                File.Delete(pending);
            }
            child=Run("serve --stdin --lan "+net.Cidr+" "+net.Port+" \""+cert+"\" \""+key+"\"");
            var ready=child.StandardOutput.ReadLineAsync();
            if(!ready.Wait(45000)) throw new IOException("Server readiness timed out.");
            if(ready.Result!="https://127.0.0.1:"+net.Port)
                throw new IOException(child.HasExited?child.StandardError.ReadToEnd():"HTTPS listener unavailable.");
            child.ErrorDataReceived+=delegate {};
            child.BeginErrorReadLine();
            child.Exited+=delegate {if(!stopping) Environment.Exit(1);};
            child.EnableRaisingEvents=true;
            if(interactive) {Console.WriteLine(net.Url); Console.Out.Flush();}
        } catch(Exception ex) {
            StopChild();
            File.WriteAllText(At(@"ServiceState\startup-error.txt"),ex.Message);
            throw;
        }
    }
    protected override void OnStop() {
        if(!interactive && child!=null) RequestAdditionalTime(40000);
        StopChild();
    }
    void StopChild() {
        stopping=true;
        if(child==null) return;
        if(!child.HasExited) {
            child.StandardInput.Close();
            if(!child.WaitForExit(30000)) throw new IOException("Soma Server is still busy.");
        }
        child.Dispose();
        child=null;
    }
    protected override void OnShutdown() {StopChild();}
    static int Main(string[] args) {
        bool console=args.Length==1 && args[0]=="--console";
        using(var service=new SomaService(console)) {
            if(!console) {ServiceBase.Run(service);return 0;}
            try {
                service.OnStart(args);
                Console.ReadLine();
                service.OnStop();
                return 0;
            } catch(Exception ex) {Console.Error.WriteLine(ex);return 1;}
        }
    }
}
