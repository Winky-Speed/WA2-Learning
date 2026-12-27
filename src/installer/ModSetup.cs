using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using System.Windows.Forms;

[assembly: AssemblyVersion("1.1.0.0")]
[assembly: AssemblyProduct("WA2 Learning MOD")]

internal sealed class ModSetup
{
    const string Title = "WA2 Learning MOD";
    const string Config = "WA2-Learning.ini";
    const string Guide = "WA2-Learning-使用说明.txt";
    const string Data = "WA2Text.dat", Dll = "WA2Text.dll";
    string Game, Chinese, Japanese, Edition, Prefix, Files;
    string OriginalHash, InstalledHash, DataHash, DllHash;
    string RevisionHash = null, RevisionDataHash = null, selectedChineseHash;
    string[] PreviousDllHashes;
    int Count;
    Func<byte[],byte[]> Patch;
    string Original { get { return Game + ".wa2-original"; } }
    static readonly string Home = AppDomain.CurrentDomain.BaseDirectory;
    static string Local(string name) { return Path.Combine(Home, name); }
    static void Require(bool ok, string reason) { if (!ok) throw new InvalidDataException(reason); }
    static bool Present(string name) { return File.Exists(Local(name)) || Directory.Exists(Local(name)); }
    static ModSetup Detect() {
        // The two Theatre builds share filenames. Select one complete profile
        // before validating the launcher, local scripts, fonts and plugins.
        bool theatre = Present("script_cn.pak") || Present("script_jp.pak") || Present("WA2.exe.wa2-original");
        bool ultimate = Present("mpdyn.dll") || Present("wa2s.dll");
        bool ck = Present("ck-gal.pak") || Present("WA2_chs.exe") || Present("WA2_chs.exe.wa2-original");
        Require(!(ck && (theatre || ultimate)) && !(ultimate && Present("d3d9.dll")),
                "检测到不同版本的文件。请将各版游戏分开放置，安装器未作修改。");
        Require(theatre || ck, "未识别到支持的游戏。请将安装器放在游戏根目录。");
        string key = ck ? "ck" : ultimate ? "ultimate" : "refined";
        foreach (ModSetup p in new ModSetup[] { @PROFILES@ })
            if (p.Prefix == key) return p;
        throw new InvalidDataException("此安装器不支持当前游戏版本。");
    }
    static string Digest(byte[] bytes) {
        using (var hash = SHA256.Create())
            return BitConverter.ToString(hash.ComputeHash(bytes)).Replace("-", "").ToLowerInvariant();
    }
    byte[] Read(string name, string expected) {
        string path = Local(name);
        Require(File.Exists(path), "缺少 " + name + "。请把安装器放在 " + Game + " 同一目录。");
        Require((File.GetAttributes(path) & FileAttributes.ReparsePoint) == 0, "请使用本地普通文件 " + name);
        byte[] bytes = File.ReadAllBytes(path);
        string actual = Digest(bytes);
        if (name == Chinese && RevisionHash != null) {
            Require(selectedChineseHash == null || actual == selectedChineseHash,
                    "确认期间中文剧本发生了变化，请重新运行安装器。");
            if (actual == RevisionHash) {
                expected = RevisionHash;
                Edition = "CK-GAL 旧版汉化 · 电弧之雨修正版";
                DataHash = RevisionDataHash;
            }
            selectedChineseHash = actual;
        }
        Require(actual == expected, name + " 版本不匹配或已被其他补丁修改。操作已停止。");
        return bytes;
    }
    byte[] MakeGame(byte[] exe) {
        exe = Patch(exe);
        Require(Digest(exe) == InstalledHash, "生成的 " + Game + " 校验失败。");
        return exe;
    }

    // The two script archives are read locally. Inflate only referenced entries.
    class Scripts {
        readonly byte[] file;
        readonly Dictionary<int, byte[]> entries = new Dictionary<int, byte[]>();
        public Scripts(byte[] bytes) { file = bytes; }
        byte[] Extract(int id) {
            int header = 16 + 44 * id;
            int p = BitConverter.ToInt32(file, header + 36);
            int size = BitConverter.ToInt32(file, header + 40);
            if (BitConverter.ToInt32(file, header) == 0) {
                byte[] plain = new byte[size];
                Buffer.BlockCopy(file, p, plain, 0, size);
                return plain;
            }
            byte[] ring = new byte[4096], text = new byte[BitConverter.ToInt32(file, p + 4)];
            int limit = p + size, write = 0xfee, dest = 0;
            p += 8;
            while (p < limit) {
                int flags = file[p++];
                for (int mask = 1; mask < 256 && p < limit; mask <<= 1) {
                    bool literal = (flags & mask) != 0;
                    int start = 0, length = 1;
                    if (!literal) {
                        start = file[p] | ((file[p+1] & 240) << 4);
                        length = 3 + (file[p+1] & 15);
                        p += 2;
                    }
                    for (int k = 0; k < length; ++k) {
                        byte b = literal ? file[p++] : ring[(start+k) & 4095];
                        text[dest++] = b;
                        ring[write++ & 4095] = b;
                    }
                }
            }
            Require(dest == text.Length, "本地脚本解压失败。");
            return text;
        }
        readonly Dictionary<int, List<int>> fields = new Dictionary<int, List<int>>();
        public byte[] Line(BinaryReader recipe, byte[] previous, bool byField = false) {
            int id = recipe.ReadUInt16(), start = recipe.ReadInt32(), length;
            byte[] entry;
            if (!entries.TryGetValue(id, out entry)) entries.Add(id, entry = Extract(id));
            if (byField) {
                List<int> offsets;
                if (!fields.TryGetValue(id, out offsets)) {
                    offsets = new List<int> { 0 };
                    for (int i=0; i<entry.Length; i++)
                        if (entry[i] == 44) offsets.Add(i+1);
                    offsets.Add(entry.Length+1);
                    fields.Add(id, offsets);
                }
                Require(start >= 0 && start < offsets.Count-1, "中文台词索引超出范围。");
                length = offsets[start+1] - offsets[start] - 1;
                start = offsets[start];
            } else length = recipe.ReadUInt16();
            int offset = previous == null ? 0 : previous.Length + 2;
            byte[] line = new byte[offset + length];
            if (previous != null) {
                Buffer.BlockCopy(previous, 0, line, 0, previous.Length);
                line[offset-2] = 92;
                line[offset-1] = 107;
            }
            Buffer.BlockCopy(entry, start, line, offset, length);
            return line;
        }
    }

    Stream Resource(string name) {
        return Assembly.GetExecutingAssembly().GetManifestResourceStream(Prefix + "." + name);
    }
    byte[] Assemble(Scripts cn, Scripts jp) {
        using (var r = new BinaryReader(new GZipStream(Resource("recipe"), CompressionMode.Decompress)))
        using (var output = new MemoryStream())
        using (var w = new BinaryWriter(output)) {
            bool byField = RevisionHash != null;
            Require(Encoding.ASCII.GetString(r.ReadBytes(4)) == (byField ? "WA2F" : "WA2R"), "注音索引格式有误。");
            int count = r.ReadInt32(), size = r.ReadInt32();
            Require(count == Count && (byField ? size == 0 : size > 0 && size < 24000000), "注音索引长度有误。");
            byte[][] readings = new byte[r.ReadUInt16()][];
            for (int i=0; i<readings.Length; i++) readings[i] = r.ReadBytes(r.ReadByte());
            int header = 8 + 24*count;
            w.Write(count); w.Write(size);
            output.Position = header;
            byte[] chinese = null, japanese = null;
            for (int i=0; i<count; i++) {
                int body = (int)output.Position;
                int index = r.ReadInt32();
                Require(index >= 0 && index < count, "无效的字幕序号。");
                output.Position = 8 + 24*index;
                w.Write(r.ReadBytes(20));
                w.Write(body - header);
                output.Position = body;
                bool append = r.ReadBoolean();
                chinese = cn.Line(r, append ? chinese : null, byField);
                japanese = jp.Line(r, append ? japanese : null);
                w.Write(chinese); w.Write((byte)0);
                byte op;
                while ((op=r.ReadByte()) != 0) {
                    switch (op) {
                        case 1: w.Write(japanese, r.ReadUInt16(), r.ReadUInt16()); break;
                        case 2: w.Write((byte)10); break;
                        case 3: w.Write((byte)1); break;
                        case 4: w.Write((byte)'['); break;
                        case 5:
                            w.Write((byte)'|'); w.Write(readings[r.ReadUInt16()]); w.Write((byte)']');
                            break;
                        default: throw new InvalidDataException("注音索引损坏。");
                    }
                }
                w.Write((byte)0); w.Write(japanese); w.Write((byte)0);
            }
            if (byField) {
                size = checked((int)output.Length - header);
                Require(size > 0 && size < 24000000, "中文剧本长度有误。");
                output.Position = 4;
                w.Write(size);
            }
            Require(output.Length == size + header && r.BaseStream.ReadByte() == -1, "重建字幕长度不符。");
            byte[] data = output.ToArray();
            Require(Digest(data) == DataHash, "字幕数据库校验失败，未安装。");
            return data;
        }
    }

    static void Idle() {
        foreach (string name in new[]{"WA2_chs", "WA2", "WA2_JP", "WA2-Learn", "WA2-Native"}) {
            foreach (Process process in Process.GetProcessesByName(name)) using (process) {
                string path;
                try {
                    path = process.MainModule.FileName;
                } catch (InvalidOperationException) {
                    if (process.HasExited) continue;
                    throw;
                } catch (System.ComponentModel.Win32Exception) {
                    throw new IOException("无法确认运行中的 " + name + ".exe 的位置。请先退出游戏再试。");
                }
                Require(!Path.GetFullPath(path).StartsWith(Home, StringComparison.OrdinalIgnoreCase),
                        "请先退出此目录中的游戏和学习版启动器，再重试。");
            }
        }
    }
    static void Free(string name) {
        Require(!File.Exists(Local(name)) && !Directory.Exists(Local(name)),
                "已有同名文件或文件夹 " + name + "。为避免覆盖，已停止。");
    }
    string Stage(string name, byte[] bytes, string hash, List<string> temps) {
        string temp = name + "." + Guid.NewGuid().ToString("N") + ".tmp";
        using (var f = new FileStream(Local(temp), FileMode.CreateNew, FileAccess.Write)) {
            temps.Add(temp);
            f.Write(bytes, 0, bytes.Length);
            f.Flush(true);
        }
        Read(temp, hash);
        return Local(temp);
    }
    void RemoveOwned(string name, string hash) {
        if (!File.Exists(Local(name))) return;
        Read(name, hash);
        File.Delete(Local(name));
    }
    void CheckFiles(out Scripts cn, out Scripts jp) {
        cn = null; jp = null;
        foreach (string row in Files.Split(new[]{'\r','\n'}, StringSplitOptions.RemoveEmptyEntries)) {
            string[] p = row.Split('|');
            byte[] bytes = Read(p[0], p[1]);
            if (p[0] == Chinese) cn = new Scripts(bytes);
            if (p[0] == Japanese) jp = new Scripts(bytes);
        }
        Require(cn != null && jp != null, "缺少中日文脚本。");
    }
    byte[] GuideBytes() {
        bool ck = Prefix == "ck";
        string template;
        using (var input = new StreamReader(Assembly.GetExecutingAssembly().GetManifestResourceStream("guide"),
                                            Encoding.UTF8))
            template = input.ReadToEnd().Replace("\r\n", "\n");
        string text = String.Format(template, Edition, Game + (ck ? " 启动学习版" : " 开始游戏"),
            ck ? "\nWA2.exe 仍会启动原生日文版。要使用 F5 至 F8，请打开 " + Game + "。" :
            Prefix == "ultimate" ? "\n动态立绘与 J 键跳转由剧场版提供。请保留原有 mpdyn、script_cn 文件夹和插件。\nWA2_JP.exe 仍是原生日文入口。没有对应日文的剧场台词保留中文。" : "",
            Path.GetFileName(Assembly.GetExecutingAssembly().Location), Original,
            Assembly.GetExecutingAssembly().GetName().Version.ToString(3));
        return Encoding.UTF8.GetBytes("\uFEFF" + text.Replace("\n", "\r\n"));
    }
    static byte[] ConfigBytes() {
        using (var input = new StreamReader(Assembly.GetExecutingAssembly().GetManifestResourceStream("config"), Encoding.UTF8))
            return Encoding.UTF8.GetBytes("\uFEFF" + input.ReadToEnd().Replace("\r\n", "\n").Replace("\n", "\r\n"));
    }
    static bool SameFile(string name, byte[] guide) {
        try {
            var info = new FileInfo(Local(name));
            return info.Exists && (info.Attributes & FileAttributes.ReparsePoint) == 0 &&
                   info.Length == guide.Length && Digest(File.ReadAllBytes(info.FullName)) == Digest(guide);
        } catch (IOException) { return false; }
        catch (UnauthorizedAccessException) { return false; }
    }
    bool Install(List<string> temps) {
        Free(Original); Free(Data); Free(Dll);
        byte[] original = Read(Game, OriginalHash);
        Scripts cn, jp;
        CheckFiles(out cn, out jp);
        byte[] renderer;
        using (Stream resource = Resource("renderer"))
        using (var buf = new MemoryStream()) { resource.CopyTo(buf); renderer = buf.ToArray(); }
        string data = Stage(Data, Assemble(cn, jp), DataHash, temps);
        string dll = Stage(Dll, renderer, DllHash, temps);
        string mod = Stage(Game, MakeGame(original), InstalledHash, temps);
        byte[] config = ConfigBytes();
        Require(!Directory.Exists(Local(Config)), "配置文件位置被同名目录占用，请检查 " + Config);
        string ini = Present(Config) ? null : Stage(Config, config, Digest(config), temps);
        byte[] guide = GuideBytes();
        string manual = Present(Guide) ? null : Stage(Guide, guide, Digest(guide), temps);
        Idle();
        Require(Detect().Prefix == Prefix, "目录内的版本已变化。");
        Read(Game, OriginalHash);
        bool addedData = false, addedDll = false, addedGuide = false, addedIni = false;
        try {
            File.Move(data, Local(Data)); addedData = true;
            File.Move(dll, Local(Dll)); addedDll = true;
            if (ini != null) { File.Move(ini, Local(Config)); addedIni = true; }
            if (manual != null) { File.Move(manual, Local(Guide)); addedGuide = true; }
            Free(Original);
            // The same-volume replacement creates a byte-exact backup of the old game.
            File.Replace(mod, Local(Game), Local(Original));
        } catch {
            if (File.Exists(Local(Game)) && Digest(File.ReadAllBytes(Local(Game))) == OriginalHash) {
                if (addedDll) RemoveOwned(Dll, DllHash);
                if (addedData) RemoveOwned(Data, DataHash);
                if (addedIni && SameFile(Config, config)) RemoveOwned(Config, Digest(config));
                if (addedGuide && SameFile(Guide, guide)) RemoveOwned(Guide, Digest(guide));
            }
            throw;
        }
        Verify();
        return addedGuide || SameFile(Guide, guide);
    }

    string RendererHash() {
        if (File.Exists(Local(Dll))) {
            string hash = Digest(File.ReadAllBytes(Local(Dll)));
            if (Array.IndexOf(PreviousDllHashes, hash) >= 0) return hash;
        }
        return DllHash;
    }
    void Verify() {
        Read(Original, OriginalHash); Read(Game, InstalledHash);
        Read(Data, DataHash); Read(Dll, RendererHash());
    }
    void Restore(List<string> temps) {
        byte[] original = Read(Original, OriginalHash);
        // Validate all existing components before replacing anything. Older separate
        // installers have the same data and executable, but can have a different DLL.
        string ownedDll = RendererHash();
        if (Present(Dll)) Read(Dll, ownedDll);
        if (Present(Data)) Read(Data, DataHash);
        if (File.Exists(Local(Game))) {
            string current = Digest(File.ReadAllBytes(Local(Game)));
            Require(current == OriginalHash || current == InstalledHash,
                    Game + " 已被其他程序更新，停止还原并保留备份。");
            if (current == InstalledHash) {
                string copy = Stage(Game, original, OriginalHash, temps);
                Read(Game, InstalledHash);
                File.Replace(copy, Local(Game), null);
            } else Read(Game, OriginalHash);
        } else {
            File.Move(Stage(Game, original, OriginalHash, temps), Local(Game));
        }
        Read(Game, OriginalHash);
        RemoveOwned(Data, DataHash);
        RemoveOwned(Dll, ownedDll);
        RemoveOwned(Original, OriginalHash);
        // Remove only the local INI after successful restoration. Never follow
        // links, recurse into a directory or remove feedback alongside it.
        try {
            var ini = new FileInfo(Local(Config));
            if (ini.Exists && (ini.Attributes & FileAttributes.ReparsePoint) == 0)
                ini.Delete();
        } catch (IOException) { } catch (UnauthorizedAccessException) { }
        if (SameFile(Guide, GuideBytes())) {
            try { File.Delete(Local(Guide)); }
            catch (IOException) { }
            catch (UnauthorizedAccessException) { }
        }
    }

    int Run(string[] args) {
        bool interactive = args.Length == 0;
        var temps = new List<string>();
        try {
            string action = interactive ? (File.Exists(Local(Original)) ? "--restore" : "--install") : args[0];
            if (action == "--restore-delete-config") action = "--restore"; // legacy CLI
            if (action == "--verify" || action == "--restore" || interactive) {
                Scripts cn, jp;
                CheckFiles(out cn, out jp);
            }
            if (action == "--verify") { Verify(); return 0; }
            Require(action == "--install" || action == "--restore", "未知操作。");
            bool installing = action == "--install";
            Idle();
            if (interactive) {
                if (installing) Read(Game, OriginalHash); else Read(Original, OriginalHash);
                string prompt = installing
                    ? "安装双语学习 MOD？\n\n适用版本：" + Edition + "\n将备份原版 " + Game + "，从本机脚本生成字幕，再更新启动入口。\n不会修改游戏资源包或存档。"
                    : "检测到 " + Edition + "。\n还原原版 " + Game + " 并卸载学习 MOD？\n将移除字幕文件和 " + Config + "，包括自定义按键和双语设置。\n存档和本机反馈会保留。";
                if (MessageBox.Show(prompt + "\n\n" + Home, Title, MessageBoxButtons.YesNo,
                                    MessageBoxIcon.Question) != DialogResult.Yes) return 0;
            }
            Require(Detect().Prefix == Prefix, "目录内的版本已变化。");
            if (installing) {
                bool hasGuide = Install(temps);
                if (interactive) MessageBox.Show(
                    "安装成功！请运行 " + Game + " 启动游戏。\n\n" +
                    "默认按键\nF5 或鼠标后退侧键  中日切换\nF6  平假名　F7  罗马音　F8  查词与纠错\n\n修改双语显示和按键请编辑 WA2-Learning.ini。\n" +
                    "请勿删除安装器和原版备份文件。\n再次运行安装器即可还原游戏。\n\n" +
                    (hasGuide ? "详细使用方法请查看游戏目录下的\n" + Guide
                              : "目录中已有同名文件，未覆盖：\n" + Guide), Title);
            } else {
                Idle();
                Restore(temps);
                Require(!Present(Config), "已还原原版 " + Game + "，但未能删除 " + Config + "。请检查该路径。");
                if (interactive) MessageBox.Show("已还原原版 " + Game + "。可以移除本安装器。", Title);
            }
            return 0;
        } finally {
            foreach (string temp in temps) if (File.Exists(Local(temp))) File.Delete(Local(temp));
        }
    }

    [STAThread]
    static int Main(string[] args) {
        try {
            Require(args.Length <= 1, "未知操作。");
            return Detect().Run(args);
        } catch (Exception e) {
            if (args.Length == 0) MessageBox.Show(e.Message, Title, MessageBoxButtons.OK, MessageBoxIcon.Warning);
            else Console.Error.WriteLine(e.Message);
            return 1;
        }
    }
}
