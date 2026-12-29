using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Threading;
using System.Windows.Forms;

// Keep the local server and its private launch URL inside one desktop session.
internal sealed class Launcher : Form
{
    private const string InstanceName = "ZeroDoc-Desktop-54CC6F94";
    private readonly Label status = new Label();
    private readonly Button open = new Button();
    private readonly Button exit = new Button();
    private readonly Process host = new Process();
    private readonly System.Windows.Forms.Timer activate = new System.Windows.Forms.Timer();
    private readonly bool autoOpen;
    private bool running, stopping;
    private Uri workspace;

    [STAThread]
    private static void Main(string[] args)
    {
        bool first;
        bool autoOpen = Array.IndexOf(args, "--no-browser") < 0;
        using (var reopen = new EventWaitHandle(false, EventResetMode.AutoReset, InstanceName + "-Open"))
        using (var instance = new Mutex(false, InstanceName, out first))
        {
            if (!first) { if (autoOpen) reopen.Set(); return; }
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new Launcher(reopen, autoOpen));
        }
    }

    private Launcher(EventWaitHandle reopen, bool autoOpen)
    {
        this.autoOpen = autoOpen;
        Text = "zero-doc";
        Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        Font = new Font("Malgun Gothic", 10);
        ForeColor = Color.FromArgb(23, 46, 68);
        BackColor = Color.White;
        StartPosition = FormStartPosition.CenterScreen;
        FormBorderStyle = FormBorderStyle.FixedSingle;
        MaximizeBox = false;
        AutoScaleDimensions = new SizeF(96, 96);
        AutoScaleMode = AutoScaleMode.Dpi;
        ClientSize = new Size(444, 201);
        var heading = new Label { Text = "zero-doc", AutoSize = true,
            Font = new Font("Segoe UI", 18, FontStyle.Bold), Location = new Point(22, 16) };
        status.SetBounds(24, 65, 400, 62);
        status.Text = "문서 작성 화면을 준비하고 있습니다.";
        open.SetBounds(26, 138, 240, 40);
        open.Text = "브라우저에서 열기";
        open.Enabled = false;
        open.FlatStyle = FlatStyle.Flat;
        open.FlatAppearance.BorderSize = 0;
        open.BackColor = Color.FromArgb(22, 92, 204);
        open.ForeColor = Color.White;
        open.Click += delegate { OpenWorkspace(); };
        exit.SetBounds(278, 138, 140, 40);
        exit.Text = "종료";
        exit.Click += delegate { Close(); };
        Controls.AddRange(new Control[] { heading, status, open, exit });
        AcceptButton = open;
        activate.Interval = 350;
        activate.Tick += delegate {
            if (!reopen.WaitOne(0)) return;
            WindowState = FormWindowState.Normal;
            Activate();
            if (workspace != null) OpenWorkspace();
        };
        Shown += delegate { StartHost(); };
    }

    private void StartHost()
    {
        string folder = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "runtime");
        host.StartInfo = new ProcessStartInfo {
            FileName = Path.Combine(folder, "python.exe"),
            Arguments = "-I -B -X utf8 -m zero_doc.webapp --desktop",
            WorkingDirectory = folder, CreateNoWindow = true, UseShellExecute = false,
            RedirectStandardInput = true, RedirectStandardOutput = true
        };
        host.SynchronizingObject = this;
        host.EnableRaisingEvents = true;
        host.OutputDataReceived += delegate(object sender, DataReceivedEventArgs e) {
            if (e.Data == null || stopping || !running || workspace != null) return;
            Uri address;
            if (!Uri.TryCreate(e.Data, UriKind.Absolute, out address) ||
                address.Scheme != "http" || address.Host != "127.0.0.1" ||
                address.UserInfo != "" || !address.Fragment.StartsWith("#")) return;
            workspace = address;
            status.Text = "문서 작업 중에는 이 창을 열어 두세요.\n브라우저를 닫아도 여기서 다시 열 수 있습니다.";
            open.Enabled = true;
            if (autoOpen) OpenWorkspace();
        };
        host.Exited += delegate {
            running = false;
            if (stopping) Close(); else ShowFailure();
        };
        try
        {
            running = host.Start();
            host.BeginOutputReadLine();
            activate.Start();
        }
        catch (System.ComponentModel.Win32Exception) { ShowFailure(); }
    }

    private void ShowFailure()
    {
        open.Enabled = false;
        workspace = null;
        status.Text = "실행에 실패했습니다. 창을 닫고 다시 시도하세요.\n문제가 계속되면 설치 파일로 다시 설치하세요.";
    }

    private void OpenWorkspace()
    {
        try { Process.Start(new ProcessStartInfo(workspace.AbsoluteUri) { UseShellExecute = true }); }
        catch (System.ComponentModel.Win32Exception)
        {
            status.Text = "기본 브라우저를 열지 못했습니다.\nWindows에서 기본 브라우저를 설정한 뒤 다시 열어 주세요.";
        }
    }

    protected override void OnFormClosing(FormClosingEventArgs e)
    {
        if (running)
        {
            e.Cancel = true;
            if (stopping) return;
            stopping = true;
            activate.Stop();
            open.Enabled = exit.Enabled = false;
            status.Text = "진행 중인 작업을 마치고 종료합니다.";
            host.StandardInput.Close();
            return;
        }
        activate.Dispose();
        host.Dispose();
        base.OnFormClosing(e);
    }
}
