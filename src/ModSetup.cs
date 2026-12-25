using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using System.Windows.Forms;

internal static class ModSetup
{
#if CKGAL
    const string Title = "WA2 Learning · CK-GAL 旧版 · 第二轮 AI 精校";
    const string Game = "WA2_chs.exe", Original = "WA2_chs.exe.wa2-original";
    const string Chinese = "ck-gal.pak", Japanese = "script.pak", Edition = "CK-GAL 旧版汉化";
    const int Count = 71138;
#else
    const string Title = "WA2 Learning · 第二轮 AI 精校";
    const string Game = "WA2.exe", Original = "WA2.exe.wa2-original";
    const string Chinese = "script_cn.pak", Japanese = "script_jp.pak", Edition = "2026-12-14 汉化精修整合包";
    const int Count = 76534;
#endif
    const string Data = "WA2Text.dat", Dll = "WA2Text.dll";
    const string OriginalHash = "@ORIGINAL@", InstalledHash = "@MOD@";
    const string DataHash = "@WA2Text.dat@", DllHash = "@WA2Text.dll@";
    const string Files = @"@FILES@";
    static string Home = AppDomain.CurrentDomain.BaseDirectory;
    static string Local(string name) { return Path.Combine(Home, name); }
    static void Require(bool ok, string reason) { if (!ok) throw new InvalidDataException(reason); }
    static string Digest(byte[] bytes) {
        using (var hash = SHA256.Create())
            return BitConverter.ToString(hash.ComputeHash(bytes)).Replace("-", "").ToLowerInvariant();
    }
    static byte[] Read(string name, string expected) {
        string path = Local(name);
        Require(File.Exists(path), "缺少 " + name + "。请把安装器放在 " + Game + " 同一目录。");
        Require((File.GetAttributes(path) & FileAttributes.ReparsePoint) == 0, "请使用本地普通文件 " + name);
        byte[] bytes = File.ReadAllBytes(path);
        Require(Digest(bytes) == expected, name + " 版本不匹配或已被其他补丁修改。操作已停止。");
        return bytes;
    }
    static byte[] MakeGame(byte[] exe) {
        // Only the reviewed build of WA2.exe can reach these generated edits.
        @EDITS@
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
        public byte[] Line(BinaryReader recipe, byte[] previous) {
            int id = recipe.ReadUInt16(), start = recipe.ReadInt32(), length = recipe.ReadUInt16();
            byte[] entry;
            if (!entries.TryGetValue(id, out entry)) entries.Add(id, entry = Extract(id));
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

    static Stream Resource(string name) {
        return Assembly.GetExecutingAssembly().GetManifestResourceStream(name);
    }
    static byte[] Assemble(Scripts cn, Scripts jp) {
        using (var r = new BinaryReader(new GZipStream(Resource("recipe"), CompressionMode.Decompress)))
        using (var output = new MemoryStream())
        using (var w = new BinaryWriter(output)) {
            Require(Encoding.ASCII.GetString(r.ReadBytes(4)) == "WA2R", "注音索引格式有误。");
            int count = r.ReadInt32(), size = r.ReadInt32();
            Require(count == Count && size > 0 && size < 24000000, "注音索引长度有误。");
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
                chinese = cn.Line(r, append ? chinese : null);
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
            Require(output.Length == size + header && r.BaseStream.ReadByte() == -1, "重建字幕长度不符。");
            byte[] data = output.ToArray();
            Require(Digest(data) == DataHash, "重建字幕与第二轮 AI 精校基准不一致，未安装。");
            return data;
        }
    }

    static void Idle() {
        foreach (string name in new[]{Path.GetFileNameWithoutExtension(Game), "WA2", "WA2_JP", "WA2-Learn", "WA2-Native"})
            Require(Process.GetProcessesByName(name).Length == 0, "请先关闭游戏和学习版启动器，然后重试。");
    }
    static void Free(string name) {
        Require(!File.Exists(Local(name)) && !Directory.Exists(Local(name)),
                "已有同名文件或文件夹 " + name + "。为避免覆盖，已停止。");
    }
    static string Stage(string name, byte[] bytes, string hash, List<string> temps) {
        string temp = name + "." + Guid.NewGuid().ToString("N") + ".tmp";
        using (var f = new FileStream(Local(temp), FileMode.CreateNew, FileAccess.Write)) {
            temps.Add(temp);
            f.Write(bytes, 0, bytes.Length);
            f.Flush(true);
        }
        Read(temp, hash);
        return Local(temp);
    }
    static void RemoveOwned(string name, string hash) {
        if (!File.Exists(Local(name))) return;
        Read(name, hash);
        File.Delete(Local(name));
    }
    static void Install(List<string> temps) {
        Free(Original); Free(Data); Free(Dll);
        byte[] original = Read(Game, OriginalHash);
        Scripts cn = null, jp = null;
        foreach (string row in Files.Split(new[]{'\r','\n'}, StringSplitOptions.RemoveEmptyEntries)) {
            string[] p = row.Split('|');
            byte[] bytes = Read(p[0], p[1]);
            if (p[0] == Chinese) cn = new Scripts(bytes);
            if (p[0] == Japanese) jp = new Scripts(bytes);
        }
        byte[] renderer;
        using (Stream resource = Resource("renderer"))
        using (var buf = new MemoryStream()) { resource.CopyTo(buf); renderer = buf.ToArray(); }
        string data = Stage(Data, Assemble(cn, jp), DataHash, temps);
        string dll = Stage(Dll, renderer, DllHash, temps);
        string mod = Stage(Game, MakeGame(original), InstalledHash, temps);
        Idle();
        Read(Game, OriginalHash);
        bool addedData = false, addedDll = false;
        try {
            File.Move(data, Local(Data)); addedData = true;
            File.Move(dll, Local(Dll)); addedDll = true;
            Free(Original);
            // The same-volume replacement creates a byte-exact backup of the old game.
            File.Replace(mod, Local(Game), Local(Original));
        } catch {
            if (File.Exists(Local(Game)) && Digest(File.ReadAllBytes(Local(Game))) == OriginalHash) {
                if (addedDll) RemoveOwned(Dll, DllHash);
                if (addedData) RemoveOwned(Data, DataHash);
            }
            throw;
        }
        Verify();
    }

    static void Verify() {
        Read(Original, OriginalHash); Read(Game, InstalledHash);
        Read(Data, DataHash); Read(Dll, DllHash);
    }
    static void Restore(List<string> temps) {
        byte[] original = Read(Original, OriginalHash);
        var retained = new List<string>();
        if (File.Exists(Local(Game))) {
            string current = Digest(File.ReadAllBytes(Local(Game)));
            Require(current == OriginalHash || current == InstalledHash,
                    Game + " 已被其他程序更新，停止还原并保留备份。");
            if (current == InstalledHash) {
                string copy = Stage(Game, original, OriginalHash, temps);
                Read(Game, InstalledHash);
                File.Replace(copy, Local(Game), null);
            }
        } else {
            File.Move(Stage(Game, original, OriginalHash, temps), Local(Game));
        }
        Read(Game, OriginalHash);
        foreach (string name in new[]{Data, Dll}) {
            try { RemoveOwned(name, name == Data ? DataHash : DllHash); }
            catch (Exception) { retained.Add(name); }
        }
        RemoveOwned(Original, OriginalHash);
        Require(retained.Count == 0, "已恢复原版，以下文件已变化或被占用，已保留：" + String.Join("、", retained));
    }

    [STAThread]
    static int Main(string[] args) {
        bool interactive = args.Length == 0;
        var temps = new List<string>();
        try {
            string action = interactive ? (File.Exists(Local(Original)) ? "--restore" : "--install") : args[0];
            if (action == "--verify") { Verify(); return 0; }
            Require(action == "--install" || action == "--restore", "未知操作。");
            bool installing = action == "--install";
            Idle();
            if (interactive) {
                if (installing) Read(Game, OriginalHash); else Read(Original, OriginalHash);
                string prompt = installing
                    ? "安装双语学习 MOD？\n\n适用版本：" + Edition + "\n将备份原版 " + Game + "，从本机脚本生成字幕，再更新启动入口。\n不会修改游戏资源包或存档。"
                    : "还原原版 " + Game + " 并移除本 MOD 的字幕文件？\n存档和旧版 WA2-Native 文件夹会保留。";
                if (MessageBox.Show(prompt + "\n\n" + Home, Title, MessageBoxButtons.YesNo,
                                    MessageBoxIcon.Question) != DialogResult.Yes) return 0;
            }
            if (installing) Install(temps); else Restore(temps);
            if (interactive) MessageBox.Show(installing
                ? "安装成功。直接运行 " + Game + "。\n\nF5  中日切换\nF6  平假名\nF7  罗马音\nF8  查词、译文报错与注音反馈\n\n请保留备份及本安装器。再次运行安装器即可还原。"
                : "已还原原版 WA2.exe。可以移除本安装器。", Title);
            return 0;
        } catch (Exception e) {
            if (interactive) MessageBox.Show(e.Message, Title, MessageBoxButtons.OK, MessageBoxIcon.Warning);
            else Console.Error.WriteLine(e.Message);
            return 1;
        } finally {
            foreach (string temp in temps) if (File.Exists(Local(temp))) File.Delete(Local(temp));
        }
    }
}
