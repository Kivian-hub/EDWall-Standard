using System;
using System.Diagnostics;
using System.IO;
using System.Security.AccessControl;
using System.Security.Principal;

static class Deployment {
    const string Rule="Soma Server HTTPS (SomaSetup)";
    static void ServiceCommand(string command) {
        var info=new ProcessStartInfo(Path.Combine(Environment.SystemDirectory,"sc.exe"),command) {
            UseShellExecute=false,CreateNoWindow=true,RedirectStandardOutput=true
        };
        using(var p=Process.Start(info)) {
            string result=p.StandardOutput.ReadToEnd();
            p.WaitForExit();
            if(p.ExitCode!=0) throw new IOException(result);
        }
    }
    public static void Register(string root) {
        if(!Machine.Owned(root))
            ServiceCommand("create "+Machine.Name+" binPath= \"\\\""+Machine.Host(root)+
                "\\\"\" start= auto obj= \"NT AUTHORITY\\LocalService\" DisplayName= \"Soma Server\"");
        if(!Machine.Owned(root)) throw new IOException(Machine.Name);
        ServiceCommand("sidtype "+Machine.Name+" unrestricted");
        ServiceCommand("failure "+Machine.Name+" reset= 86400 actions= restart/15000/restart/60000");
    }
    public static void Delete(string root) {
        if(Machine.Owned(root)) {
            Machine.Switch(root,false);
            ServiceCommand("delete "+Machine.Name);
        }
    }
    public static void Firewall(string root,Machine net) {
        dynamic policy=Activator.CreateInstance(Type.GetTypeFromProgID("HNetCfg.FwPolicy2",true));
        string exe=Path.Combine(root,@"Server\SomaServer.exe");
        bool existing=false;
        foreach(dynamic item in policy.Rules) {
            if(item.Name!=Rule) continue;
            if(!String.Equals((string)item.ApplicationName,exe,StringComparison.OrdinalIgnoreCase))
                throw new IOException(Rule+" · "+item.ApplicationName);
            existing=true;
        }
        if(existing) policy.Rules.Remove(Rule);
        if(net==null) return;
        dynamic rule=Activator.CreateInstance(Type.GetTypeFromProgID("HNetCfg.FWRule",true));
        rule.Name=Rule;
        rule.ApplicationName=exe;
        rule.Protocol=6;
        rule.LocalPorts=net.Port.ToString();
        rule.LocalAddresses=net.IP;
        byte[] bytes=System.Net.IPAddress.Parse(net.IP).GetAddressBytes();
        int prefix=int.Parse(net.Cidr.Split('/')[1]);
        for(int i=prefix;i<32;i++) bytes[i/8]&=(byte)~(128>>(i%8));
        rule.RemoteAddresses=new System.Net.IPAddress(bytes).ToString()+"/"+prefix;
        rule.Direction=1;
        rule.Profiles=net.Public?7:3;
        rule.Action=1;
        rule.Enabled=true;
        policy.Rules.Add(rule);
    }

    static void Grant(DirectorySecurity acl,IdentityReference account,FileSystemRights rights) {
        acl.AddAccessRule(new FileSystemAccessRule(account,rights,InheritanceFlags.ContainerInherit |
            InheritanceFlags.ObjectInherit,PropagationFlags.None,AccessControlType.Allow));
    }
    // Same-volume moves retain the staging ACL. Protect the application and its private data separately.
    static SecurityIdentifier Admin=new SecurityIdentifier(WellKnownSidType.BuiltinAdministratorsSid,null);
    static SecurityIdentifier SystemAccount=new SecurityIdentifier(WellKnownSidType.LocalSystemSid,null);
    static SecurityIdentifier Users=new SecurityIdentifier(WellKnownSidType.BuiltinUsersSid,null);
    static NTAccount Service=new NTAccount("NT SERVICE",Machine.Name);
    static void Secure(string path,bool readable,bool serviceWrite,SecurityIdentifier desktopUser=null) {
        var dir=Directory.CreateDirectory(path);
        var acl=new DirectorySecurity();
        acl.SetOwner(Admin);
        acl.SetAccessRuleProtection(true,false);
        Grant(acl,Admin,FileSystemRights.FullControl);
        Grant(acl,SystemAccount,FileSystemRights.FullControl);
        if(readable) Grant(acl,Users,FileSystemRights.ReadAndExecute);
        if(desktopUser==null) Grant(acl,Service,serviceWrite?FileSystemRights.Modify:FileSystemRights.ReadAndExecute);
        if(desktopUser!=null) Grant(acl,desktopUser,FileSystemRights.Modify);
        dir.SetAccessControl(acl);
    }
    static void Inherit(FileSystemInfo entry) {
        if((entry.Attributes&FileAttributes.ReparsePoint)!=0) throw new IOException(entry.FullName);
        var dir=entry as DirectoryInfo;
        FileSystemSecurity acl=dir==null?(FileSystemSecurity)File.GetAccessControl(entry.FullName):dir.GetAccessControl();
        acl.SetOwner(Admin);
        acl.SetAccessRuleProtection(false,false);
        foreach(FileSystemAccessRule rule in acl.GetAccessRules(true,false,typeof(SecurityIdentifier)))
            acl.RemoveAccessRuleSpecific(rule);
        if(dir==null) File.SetAccessControl(entry.FullName,(FileSecurity)acl);
        else {
            dir.SetAccessControl((DirectorySecurity)acl);
            foreach(var item in dir.EnumerateFileSystemInfos()) Inherit(item);
        }
    }
    public static void DesktopPermissions(string root,SecurityIdentifier user) {
        Secure(Path.Combine(root,".local"),false,false,user);
        Secure(Path.Combine(root,@"Desktop\.local"),false,false,user);
    }
    public static void Permissions(string root,SecurityIdentifier user,bool desktop) {
        Secure(root,true,false);
        foreach(var file in new[]{"Soma.exe",Machine.Config,"Soma.language","Soma.install","Guide.txt"})
            Inherit(new FileInfo(Path.Combine(root,file)));
        Inherit(new DirectoryInfo(Path.Combine(root,"Server")));
        foreach(var dir in new[]{"ServiceState","ServerData","ServicePublic"}) {
            var path=Path.Combine(root,dir);
            Secure(path,dir=="ServicePublic",true);
            foreach(var entry in new DirectoryInfo(path).EnumerateFileSystemInfos()) Inherit(entry);
        }
        if(desktop) {
            Inherit(new FileInfo(Path.Combine(root,"SomaStart.exe")));
            DesktopPermissions(root,user);
        } else Secure(Path.Combine(root,".local"),false,false,user);
    }
}
