using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Net;
using System.Net.NetworkInformation;
using System.Net.Sockets;
using System.Security.Principal;
using System.ServiceProcess;
using Microsoft.Win32;

sealed class Machine {
    public const string Name="SomaServer";
    public const string Config="Soma.network";
    public readonly string Cidr, IP;
    public readonly int Port;
    public readonly bool Public;
    public string Url {get {return "https://"+IP+":"+Port;}}
    public string[] Lines {get {return new[]{Cidr,Port.ToString(),Public?"public":"private"};}}
    public Machine(string cidr,int port,bool allowPublic) {
        if(!Interfaces().Contains(cidr) || port<1024 || port>65535) throw new InvalidDataException("Invalid IPv4 interface or port.");
        IP=cidr.Split('/')[0];
        Cidr=cidr;
        Port=port;
        Public=allowPublic;
    }
    Machine(string[] lines) {
        if(lines.Length!=3 || !InterfacesFormat(lines[0]) || !int.TryParse(lines[1],out Port) || Port<1024 || Port>65535
                || (lines[2]!="private" && lines[2]!="public")) throw new InvalidDataException(Config);
        Cidr=lines[0];
        IP=Cidr.Split('/')[0];
        Public=lines[2]=="public";
    }
    // Startup may precede DHCP. Keep the exact configured address even while offline.
    static bool InterfacesFormat(string value) {
        string[] parts=value.Split('/');
        IPAddress ip;
        int prefix;
        if(parts.Length!=2 || !IPAddress.TryParse(parts[0],out ip) || ip.AddressFamily!=AddressFamily.InterNetwork ||
           ip.ToString()!=parts[0] || !int.TryParse(parts[1],out prefix) || prefix>30 || prefix.ToString()!=parts[1]) return false;
        byte[] b=ip.GetAddressBytes();
        return (b[0]==10 && prefix>=8) || (b[0]==172 && b[1]>=16 && b[1]<32 && prefix>=12) ||
               (b[0]==192 && b[1]==168 && prefix>=16);
    }
    public static IEnumerable<string> Interfaces() {
        foreach(var nic in NetworkInterface.GetAllNetworkInterfaces()) {
            if(nic.OperationalStatus!=OperationalStatus.Up) continue;
            foreach(var unicast in nic.GetIPProperties().UnicastAddresses) {
                if(unicast.Address.AddressFamily!=AddressFamily.InterNetwork || unicast.IPv4Mask==null) continue;
                int bits=unicast.IPv4Mask.GetAddressBytes().Sum(b=>Convert.ToString(b,2).Count(c=>c=='1'));
                string value=unicast.Address+"/"+bits;
                if(InterfacesFormat(value)) yield return value;
            }
        }
    }
    public static Machine Load(string root) {return new Machine(File.ReadAllLines(Path.Combine(root,Config)));}
    public static bool Admin {get {return new WindowsPrincipal(WindowsIdentity.GetCurrent()).IsInRole(WindowsBuiltInRole.Administrator);}}
    public static string Host(string root) {return Path.Combine(root,@"Server\SomaService.exe");}
    public static bool Owned(string root) {
        using(var key=Registry.LocalMachine.OpenSubKey(@"SYSTEM\CurrentControlSet\Services\"+Name)) {
            if(key==null) return false;
            string path=key.GetValue("ImagePath") as string;
            if(!String.Equals(path,"\""+Host(root)+"\"",StringComparison.OrdinalIgnoreCase))
                throw new IOException(Name+" · "+path);
            return true;
        }
    }
    public static bool Running(string root) {
        if(!Owned(root)) return false;
        using(var svc=new ServiceController(Name)) return svc.Status==ServiceControllerStatus.Running;
    }
    public static void Switch(string root,bool start) {
        if(!Owned(root)) throw new IOException(Name);
        using(var svc=new ServiceController(Name)) {
            var target=start?ServiceControllerStatus.Running:ServiceControllerStatus.Stopped;
            if(svc.Status==target) return;
            if(start) svc.Start();
            else if(svc.Status!=ServiceControllerStatus.StopPending) svc.Stop();
            svc.WaitForStatus(target,TimeSpan.FromSeconds(100));
        }
    }
}
