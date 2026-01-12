using System.Diagnostics;
using System.Text.RegularExpressions;
using RightClickConvertApp.Models;

namespace RightClickConvertApp.Services;

public class ConversionService
{
    private readonly string _ffmpegPath;

    public ConversionService(string ffmpegPath)
    {
        _ffmpegPath = ffmpegPath;
    }

    public async Task ConvertAsync(string inputFile, string outputFile, ConversionProfile profile, IProgress<double> progress)
    {
        if (!File.Exists(_ffmpegPath))
        {
            throw new FileNotFoundException("ffmpeg.exe not found.", _ffmpegPath);
        }

        // 1. Get Duration
        TimeSpan totalDuration = await GetVideoDurationAsync(inputFile);

        // 2. Start Conversion
        var arguments = $"-i \"{inputFile}\" {profile.Arguments} \"{outputFile}\" -y"; // -y to overwrite

        var startInfo = new ProcessStartInfo
        {
            FileName = _ffmpegPath,
            Arguments = arguments,
            UseShellExecute = false,
            RedirectStandardOutput = true,
            RedirectStandardError = true, // FFmpeg writes stats to stderr
            CreateNoWindow = true
        };

        using var process = new Process { StartInfo = startInfo };
        
        process.ErrorDataReceived += (sender, e) =>
        {
            if (e.Data == null) return;
            
            // Parse time from log: "time=00:00:05.40"
            // Regex to match time=HH:mm:ss.ff
            var match = Regex.Match(e.Data, @"time=(\d\d:\d\d:\d\d\.\d\d)");
            if (match.Success && totalDuration.TotalSeconds > 0)
            {
                if (TimeSpan.TryParse(match.Groups[1].Value, out TimeSpan currentTime))
                {
                    double percentage = (currentTime.TotalSeconds / totalDuration.TotalSeconds) * 100;
                    progress?.Report(percentage);
                }
            }
        };

        process.Start();
        process.BeginErrorReadLine();
        
        await process.WaitForExitAsync();

        if (process.ExitCode != 0)
        {
            // It's hard to capture stderr here because we are reading it asynchronously.
            // But usually exit code != 0 is enough to throw.
            throw new Exception($"FFmpeg exited with code {process.ExitCode}");
        }
        
        progress?.Report(100.0); // Ensure we hit 100% at the end
    }

    private async Task<TimeSpan> GetVideoDurationAsync(string inputFile)
    {
        var startInfo = new ProcessStartInfo
        {
            FileName = _ffmpegPath,
            Arguments = $"-i \"{inputFile}\"", // Just input to get metadata
            UseShellExecute = false,
            RedirectStandardError = true,
            CreateNoWindow = true
        };

        using var process = new Process { StartInfo = startInfo };
        process.Start();
        
        // Read all output (metadata is in stderr)
        string output = await process.StandardError.ReadToEndAsync();
        await process.WaitForExitAsync();

        // Parse Duration: 00:00:10.5
        var match = Regex.Match(output, @"Duration: (\d\d:\d\d:\d\d\.\d\d)");
        if (match.Success)
        {
            if (TimeSpan.TryParse(match.Groups[1].Value, out TimeSpan duration))
            {
                return duration;
            }
        }
        
        return TimeSpan.Zero;
    }
}
