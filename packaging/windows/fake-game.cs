// Test stand-in for the game: a maximized window, compiled as PathOfExile_x64.exe
// into a folder named "Path of Exile 2" by the Windows workflow.
using System;
using System.Windows.Forms;
using System.Drawing;

class FakeGame : Form {
    FakeGame() {
        Text = "Path of Exile 2";
        BackColor = Color.FromArgb(40, 30, 20);
        WindowState = FormWindowState.Maximized;
        var l = new Label { Text = "FAKE GAME WINDOW", ForeColor = Color.Orange, AutoSize = true,
                            Font = new Font("Segoe UI", 28), Location = new Point(40, 40) };
        Controls.Add(l);
    }
    [STAThread]
    static void Main() { Application.Run(new FakeGame()); }
}
