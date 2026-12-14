// Records what a process tree plays (WASAPI process loopback, Windows 10 2004 and later), or
// with pid 0 everything Windows plays, to a WAV file, for the game's sound in a clip
// (record_sound.py compiles this with PowerShell's Add-Type and runs it).
//
//   Loopback.Recorder.Run(wav, markDir, log, stopFile, pid)
//
// Packets are placed by their timestamps (QPC), so time with nothing playing (loopback sends
// nothing then) is written as silence and the file's time is the clock's. Every new file in
// markDir is logged with the sample it appeared at ("MARK name sample"): the tests write one
// (dsl touch) on the frame their clip starts. It stops when stopFile exists.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using System.Threading;

namespace Loopback
{
    [ComImport, Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")]
    class MMDeviceEnumeratorCo { }

    [Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IMMDeviceEnumerator
    {
        int EnumAudioEndpoints(int dataFlow, int mask, out IntPtr devices);
        int GetDefaultAudioEndpoint(int dataFlow, int role, out IMMDevice device);
    }

    [Guid("D666063F-1587-4E43-81F1-B948E807363F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IMMDevice
    {
        int Activate(ref Guid iid, int clsCtx, IntPtr activationParams, [MarshalAs(UnmanagedType.IUnknown)] out object o);
    }

    [Guid("1CB9AD4C-DBFA-4c32-B178-C2F568A703B2"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IAudioClient
    {
        int Initialize(int shareMode, int flags, long bufferDuration, long periodicity, IntPtr format, IntPtr session);
        int GetBufferSize(out uint frames);
        int GetStreamLatency(out long latency);
        int GetCurrentPadding(out uint padding);
        int IsFormatSupported(int shareMode, IntPtr format, out IntPtr closest);
        int GetMixFormat(out IntPtr format);
        int GetDevicePeriod(out long def, out long min);
        int Start();
        int Stop();
        int Reset();
        int SetEventHandle(IntPtr h);
        int GetService(ref Guid iid, [MarshalAs(UnmanagedType.IUnknown)] out object o);
    }

    [Guid("C8ADBD64-E71E-48a0-A4DE-185C395CD317"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IAudioCaptureClient
    {
        int GetBuffer(out IntPtr data, out uint frames, out uint flags, out ulong devicePosition, out ulong qpcPosition);
        int ReleaseBuffer(uint frames);
        int GetNextPacketSize(out uint frames);
    }

    [ComImport, Guid("72A22D78-CDE4-431D-B8CC-843A71199B6D"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    public interface IActivateAudioInterfaceAsyncOperation
    {
        void GetActivateResult(out int hr, [MarshalAs(UnmanagedType.IUnknown)] out object iface);
    }

    [ComImport, Guid("41D949AB-9862-444A-80F6-C261334DA5EB"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    public interface IActivateAudioInterfaceCompletionHandler
    {
        void ActivateCompleted(IActivateAudioInterfaceAsyncOperation op);
    }

    [ComImport, Guid("94ea2b94-e9cc-49e0-c0ff-ee64ca8f5b90"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    public interface IAgileObject { }

    class Done : IActivateAudioInterfaceCompletionHandler, IAgileObject
    {
        public ManualResetEvent Ev = new ManualResetEvent(false);
        public object Client;
        public int Hr;
        public void ActivateCompleted(IActivateAudioInterfaceAsyncOperation op)
        {
            op.GetActivateResult(out Hr, out Client);
            Ev.Set();
        }
    }

    public static class Recorder
    {
        [DllImport("Mmdevapi.dll", ExactSpelling = true, PreserveSig = false)]
        static extern void ActivateAudioInterfaceAsync([MarshalAs(UnmanagedType.LPWStr)] string path,
            [MarshalAs(UnmanagedType.LPStruct)] Guid riid, IntPtr activationParams,
            IActivateAudioInterfaceCompletionHandler handler, out IActivateAudioInterfaceAsyncOperation op);

        const int LOOPBACK = 0x00020000, AUTOCONVERT = unchecked((int)0x80000000) | 0x08000000, SILENT = 0x2;

        static void Check(int hr, string what)
        {
            if (hr < 0) throw new Exception(what + " failed: 0x" + hr.ToString("X8"));
        }

        static long Now100ns()
        {
            return (long)(Stopwatch.GetTimestamp() * (10000000.0 / Stopwatch.Frequency));
        }

        static IAudioClient ProcessClient(int pid)
        {
            // AUDIOCLIENT_ACTIVATION_PARAMS {PROCESS_LOOPBACK, pid, INCLUDE_TARGET_PROCESS_TREE}
            IntPtr ap = Marshal.AllocHGlobal(12);
            Marshal.WriteInt32(ap, 0, 1); Marshal.WriteInt32(ap, 4, pid); Marshal.WriteInt32(ap, 8, 0);
            // PROPVARIANT VT_BLOB {cbSize, pBlobData}
            IntPtr pv = Marshal.AllocHGlobal(24);
            for (int i = 0; i < 24; i += 4) Marshal.WriteInt32(pv, i, 0);
            Marshal.WriteInt16(pv, 0, 65);
            Marshal.WriteInt32(pv, 8, 12);
            Marshal.WriteIntPtr(pv, 16, ap);
            var done = new Done();
            IActivateAudioInterfaceAsyncOperation op;
            ActivateAudioInterfaceAsync("VAD\\Process_Loopback", typeof(IAudioClient).GUID, pv, done, out op);
            if (!done.Ev.WaitOne(10000)) throw new Exception("ActivateAudioInterfaceAsync timed out");
            Check(done.Hr, "process loopback activation");
            return (IAudioClient)done.Client;
        }

        public static void Run(string wav, string markDir, string log, string stopFile, int pid)
        {
            IAudioClient client;
            IntPtr fmt;
            int channels, rate, blockAlign, bits;
            bool isFloat;
            if (pid != 0)
            {
                client = ProcessClient(pid);
                // process loopback has no mix format: ask for 16-bit stereo at 48 kHz, converted for us
                channels = 2; rate = 48000; bits = 16; blockAlign = 4; isFloat = false;
                fmt = Marshal.AllocHGlobal(18);
                Marshal.WriteInt16(fmt, 0, 1); Marshal.WriteInt16(fmt, 2, (short)channels);
                Marshal.WriteInt32(fmt, 4, rate); Marshal.WriteInt32(fmt, 8, rate * blockAlign);
                Marshal.WriteInt16(fmt, 12, (short)blockAlign); Marshal.WriteInt16(fmt, 14, (short)bits);
                Marshal.WriteInt16(fmt, 16, 0);
                Check(client.Initialize(0, LOOPBACK | AUTOCONVERT, 2000000, 0, fmt, IntPtr.Zero), "Initialize");
            }
            else
            {
                var en = (IMMDeviceEnumerator)new MMDeviceEnumeratorCo();
                IMMDevice dev;
                Check(en.GetDefaultAudioEndpoint(0, 0, out dev), "GetDefaultAudioEndpoint");
                Guid iidClient = typeof(IAudioClient).GUID;
                object ao;
                Check(dev.Activate(ref iidClient, 23, IntPtr.Zero, out ao), "Activate");
                client = (IAudioClient)ao;
                Check(client.GetMixFormat(out fmt), "GetMixFormat");
                channels = Marshal.ReadInt16(fmt, 2);
                rate = Marshal.ReadInt32(fmt, 4);
                blockAlign = Marshal.ReadInt16(fmt, 12);
                bits = Marshal.ReadInt16(fmt, 14);
                int tag = Marshal.ReadInt16(fmt, 0) & 0xFFFF;
                isFloat = tag == 3 || (tag == 0xFFFE && bits == 32);
                Check(client.Initialize(0, LOOPBACK, 10000000, 0, fmt, IntPtr.Zero), "Initialize");
            }
            object o;
            Guid iidCap = typeof(IAudioCaptureClient).GUID;
            Check(client.GetService(ref iidCap, out o), "GetService");
            var cap = (IAudioCaptureClient)o;

            var seen = new HashSet<string>();
            if (Directory.Exists(markDir))
                foreach (var f in Directory.GetFiles(markDir)) seen.Add(Path.GetFileName(f));
            using (var logw = new StreamWriter(log, false))
            using (var fs = new FileStream(wav, FileMode.Create))
            using (var bw = new BinaryWriter(fs))
            {
                logw.AutoFlush = true;
                logw.WriteLine("FORMAT " + rate + " " + channels + " " + bits + " " + (isFloat ? "float" : "int"));
                // WAV header, sizes filled in at the end
                bw.Write(new char[] { 'R', 'I', 'F', 'F' }); bw.Write(0);
                bw.Write(new char[] { 'W', 'A', 'V', 'E', 'f', 'm', 't', ' ' }); bw.Write(16);
                bw.Write((short)(isFloat ? 3 : 1)); bw.Write((short)channels); bw.Write(rate);
                bw.Write(rate * blockAlign); bw.Write((short)blockAlign); bw.Write((short)bits);
                bw.Write(new char[] { 'd', 'a', 't', 'a' }); bw.Write(0);

                long t0 = Now100ns();          // sample 0 is this moment
                long written = 0;
                byte[] buf = new byte[0];
                Check(client.Start(), "Start");
                logw.WriteLine("START " + t0);
                while (!File.Exists(stopFile))
                {
                    uint n;
                    Check(cap.GetNextPacketSize(out n), "GetNextPacketSize");
                    while (n > 0)
                    {
                        IntPtr data; uint frames, flags; ulong pos, qpc;
                        Check(cap.GetBuffer(out data, out frames, out flags, out pos, out qpc), "GetBuffer");
                        // the packet's place on the clock: pad the time nothing was sent as silence
                        long at = (long)(((long)qpc - t0) * (double)rate / 10000000.0);
                        if (at > written + rate / 50)
                        {
                            var zero = new byte[(at - written) * blockAlign];
                            bw.Write(zero);
                            written = at;
                        }
                        int bytes = (int)frames * blockAlign;
                        if (buf.Length < bytes) buf = new byte[bytes];
                        if ((flags & SILENT) != 0) Array.Clear(buf, 0, bytes);
                        else Marshal.Copy(data, buf, 0, bytes);
                        bw.Write(buf, 0, bytes);
                        written += frames;
                        Check(cap.ReleaseBuffer(frames), "ReleaseBuffer");
                        Check(cap.GetNextPacketSize(out n), "GetNextPacketSize");
                    }
                    if (Directory.Exists(markDir))
                        foreach (var f in Directory.GetFiles(markDir))
                        {
                            string name = Path.GetFileName(f);
                            if (seen.Add(name))
                            {
                                long s = (long)((Now100ns() - t0) * (double)rate / 10000000.0);
                                logw.WriteLine("MARK " + name + " " + s);
                            }
                        }
                    Thread.Sleep(2);
                }
                client.Stop();
                logw.WriteLine("END " + written);
                long dataBytes = written * blockAlign;
                bw.Seek(4, SeekOrigin.Begin); bw.Write((int)(36 + dataBytes));
                bw.Seek(40, SeekOrigin.Begin); bw.Write((int)dataBytes);
            }
        }
    }
}
