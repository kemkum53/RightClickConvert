using RightClickConvertApp.Models;
using RightClickConvertApp.Services;

namespace RightClickConvertApp;

public partial class Form1 : Form
{
    private readonly bool _isDetach; 
    private readonly string _inputFile;
    private readonly ConversionService _conversionService;
    private readonly List<ConversionProfile> _profiles;

    public Form1(bool isDetach, string inputFile, string ffmpegPath)
    {
        InitializeComponent();
        _isDetach = isDetach;
        _inputFile = inputFile;
        _conversionService = new ConversionService(ffmpegPath);

        // Define profiles
        _profiles = new List<ConversionProfile>
        {
            new ConversionProfile("MP4 (Default)", ".mp4", "-c:v libx264 -c:a aac"), 
            new ConversionProfile("MP4 (H.264)", ".mp4", "-c:v libx264 -c:a mp3"),
            new ConversionProfile("MP4 (H.265)", ".mp4", "-c:v libx265 -c:a mp3"),
            new ConversionProfile("MP4 (H.265 10bit)", ".mp4", "-c:v libx265 -pix_fmt yuv420p10le -c:a mp3"), // Extra
            new ConversionProfile("MP4 (MPEG4)", ".mp4", "-c:v mpeg4 -c:a mp3"),
            new ConversionProfile("AVI", ".avi", "-c:v copy -c:a copy"),
            new ConversionProfile("MP3", ".mp3", "-vn -acodec libmp3lame"), 
            new ConversionProfile("WAV", ".wav", "-vn -ac 2 -f wav")
        };
    }

    private void Form1_Load(object sender, EventArgs e)
    {
        cmb_type.DataSource = _profiles;
        cmb_type.DisplayMember = "Name";
        if (cmb_type.Items.Count > 0) cmb_type.SelectedIndex = 0;

        this.Text = "RightClickConvert";
        if (!string.IsNullOrEmpty(_inputFile))
            this.Text += " - " + Path.GetFileName(_inputFile);
        
        // Reset progress bar
        prg_proccess.Value = 0; 
    }

    private bool _isConverting = false;

    private async void btn_convert_Click(object sender, EventArgs e)
    {
        var profile = cmb_type.SelectedItem as ConversionProfile;
        if (profile == null) return;

        _isConverting = true; // Flag on
        
        btn_convert.Enabled = false;
        cmb_type.Enabled = false;
        prg_proccess.Value = 0;

        string directory = Path.GetDirectoryName(_inputFile);
        string filenameWithoutExt = Path.GetFileNameWithoutExtension(_inputFile);
        string outputFile = Path.Combine(directory, $"{filenameWithoutExt}_converted{profile.Extension}");

        // Create Progress<double> handler
        var progressHandler = new Progress<double>(percent =>
        {
             // Update UI code
             int val = (int)percent;
             if (val < 0) val = 0;
             if (val > 100) val = 100;
             prg_proccess.Value = val;
             
             // Optional: Show percentage in text override if needed, or in title
             this.Text = $"Converting... {val}%";
        });

        try
        {
            await _conversionService.ConvertAsync(_inputFile, outputFile, profile, progressHandler);
            
            prg_proccess.Value = 100;
            this.Text = "RightClickConvert - Done";
            MessageBox.Show("Conversion successful!\nFile saved to: " + outputFile, "Success", MessageBoxButtons.OK, MessageBoxIcon.Information);
            Application.Exit();
        }
        catch (Exception ex)
        {
            this.Text = "RightClickConvert - Error";
            MessageBox.Show($"Conversion failed: {ex.Message}", "Error", MessageBoxButtons.OK, MessageBoxIcon.Error);
            
            btn_convert.Enabled = true;
            cmb_type.Enabled = true;
            prg_proccess.Value = 0;
        }
        finally
        {
            _isConverting = false; // Flag off
        }
    }

    protected override void OnFormClosing(FormClosingEventArgs e)
    {
        if (e.CloseReason == CloseReason.UserClosing && _isConverting)
        {
            var result = MessageBox.Show("Conversion is in progress. Are you sure you want to exit?", "Warning", MessageBoxButtons.YesNo, MessageBoxIcon.Warning);
            if (result == DialogResult.No)
            {
                e.Cancel = true;
                return;
            }
        }
        base.OnFormClosing(e);
    }
}
