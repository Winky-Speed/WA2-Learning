using System;
using System.Diagnostics;
using System.IO;
using System.Security.Cryptography;
using System.Windows.Forms;
class Launch {
    [STAThread] static void Main(){
        try{
            string install=AppDomain.CurrentDomain.BaseDirectory;
            string home=AppDomain.CurrentDomain.BaseDirectory;
            string exe=Path.Combine(home,@"engine\WA2-Learn.exe");
            if(!File.Exists(exe))throw new Exception("请把启动器和 engine 子目录放在一起。");
            if(File.Exists(Path.Combine(home,"WA2.exe")))install=home;
            else if(File.Exists(Path.Combine(home,@"..\WA2.exe")))install=Path.GetFullPath(Path.Combine(home,".."));
            if(!File.Exists(Path.Combine(install,"WA2.exe")))throw new Exception("找不到游戏。请将 WA2-Native 文件夹整体放到 WA2.exe 所在的目录里。");
            foreach(string app in new[]{"WA2","WA2_JP","WA2-Learn"}){
                if(Process.GetProcessesByName(app).Length!=0)throw new Exception("请先退出已打开的 WA2，再使用原生字幕启动器。");
            }
            using(var sha=SHA256.Create()){
                foreach(string row in Manifest.Split(new[]{'\r','\n'},StringSplitOptions.RemoveEmptyEntries)){
                    var p=row.Split('|');
                    string file=Path.Combine(p[0]=="game"?install:home,p[1]);
                    using(FileStream stream=File.OpenRead(file)){
                        var actual=BitConverter.ToString(sha.ComputeHash(stream)).Replace("-","").ToLowerInvariant();
                        if(p[1]=="WA2.exe" && actual=="@MOD@"){
                            using(var backup=File.OpenRead(file+".wa2-original")){
                                actual=BitConverter.ToString(sha.ComputeHash(backup)).Replace("-","").ToLowerInvariant();
                            }
                        }
                        if(actual!=p[2])throw new Exception("版本不匹配或文件已改变，请检查 "+p[1]);
                    }
                }
            }
            Process.Start(new ProcessStartInfo(exe){WorkingDirectory=install,UseShellExecute=false});
        }catch(Exception e){MessageBox.Show(e.Message,"WA2  ·  原生双语字幕",MessageBoxButtons.OK,MessageBoxIcon.Information);}
    }
    const string Manifest=@"@FILES@";
}
