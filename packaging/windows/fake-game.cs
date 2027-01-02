// Test stand-in for the game: a maximized window, compiled as PathOfExile_x64.exe
// into a folder named "Path of Exile 2" by the Windows workflow.
//   PathOfExile_x64.exe                    a label on a plain ground
//   PathOfExile_x64.exe SHOW EVENTS        shows the picture whose path is in the file SHOW (looked at
//                                          twice a second) and writes to the file EVENTS every click it
//                                          gets and every time it loses or gets the keyboard
using System;
using System.IO;
using System.Windows.Forms;
using System.Drawing;

class FakeGame : Form {
    string shown = "";
    Image picture;

    FakeGame(string[] a) {
        Text = "Path of Exile 2";
        BackColor = Color.FromArgb(40, 30, 20);
        WindowState = FormWindowState.Maximized;
        if (a.Length < 2) {
            var l = new Label { Text = "FAKE GAME WINDOW", ForeColor = Color.Orange, AutoSize = true,
                                Font = new Font("Segoe UI", 28), Location = new Point(40, 40) };
            Controls.Add(l);
            return;
        }
        DoubleBuffered = true;
        MouseDown += (s, e) => Note(a[1], "click " + e.X + " " + e.Y);
        Activated += (s, e) => Note(a[1], "keyboard");
        Deactivate += (s, e) => Note(a[1], "no keyboard");
        var t = new Timer { Interval = 500, Enabled = true };
        t.Tick += (s, e) => {
            string p;
            try { p = File.ReadAllText(a[0]).Trim(); } catch (IOException) { return; }
            if (p == shown) return;
            shown = p;
            if (picture != null) picture.Dispose();
            picture = File.Exists(p) ? Image.FromFile(p) : null;
            Invalidate();
        };
    }
    static void Note(string file, string what) { try { File.AppendAllText(file, what + "\n"); } catch (IOException) { } }
    protected override void OnPaint(PaintEventArgs e) {
        base.OnPaint(e);
        if (picture != null) e.Graphics.DrawImage(picture, new Rectangle(0, 0, picture.Width, picture.Height));
    }
    [System.Runtime.InteropServices.DllImport("user32.dll")]
    static extern bool SetProcessDPIAware();
    [STAThread]
    static void Main(string[] a) { SetProcessDPIAware(); Application.Run(new FakeGame(a)); }
}
