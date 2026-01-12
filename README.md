# Right Click Convert

A simple, lightweight Windows application to convert video files directly from the right-click context menu. 
Supports **MP4** and **AVI** source files, converting them to various formats including MP3, WAV, and different MP4 codecs.

## Features
- **Context Menu Integration:** Right-click on any `.mp4` or `.avi` file and select **Convert Video**.
- **Progress Tracking:** Real-time progress bar showing conversion status.
- **Safety:** Warning prompt if you try to close the app during an active conversion.
- **Formats:** 
    - MP4 (H.264, H.265, MPEG4)
    - AVI
    - MP3 (Audio Extraction)
    - WAV

## Installation
1. Download the latest installer from [GitHub Releases](https://github.com/kemkum53/RightClickConvert/releases/tag/v1.1).
2. Run `RightClickConvert_Setup.exe`.
3. Follow the on-screen instructions.

## Usage
1. Right click any `.mp4` or `.avi` file.
2. Select **Convert Video**.
   ![image](https://github.com/kemkum53/RightClickConvert/blob/master/readme_files/ss_2.png?raw=false)
3. Choose your target format and click **Convert**.
   ![image](https://github.com/kemkum53/RightClickConvert/blob/master/readme_files/ss_3.png?raw=false)
4. Wait for the process to complete.
   ![image](https://github.com/kemkum53/RightClickConvert/blob/master/readme_files/ss_4.png?raw=false)

## Contributing
Pull requests are welcome. For major changes, please open an issue first to discuss what you would like to change.

### Build from Source & Create Installer
If you want to modify the code and build the installer yourself:

1. **Prerequisites:**
   - [Inno Setup Compiler](https://jrsoftware.org/isdl.php) (v6.0 or later)
   - .NET 8 SDK

2. **Clone & Build:**
   ```bash
   git clone https://github.com/kemkum53/RightClickConvert.git
   cd RightClickConvert
   dotnet build -c Release
   ```

3. **Create Installer:**
   - Open `setup.iss` with Inno Setup Compiler.
   - Click **Build > Compile** (or press Ctrl+F9).
   - The output file `RightClickConvert_Setup.exe` will be generated in the `Output` folder (or root, depending on config).


## Roadmap / TODO
- [x] Add more convert types (MP3, WAV, H.265 added)
- [x] Make the 'convert' option applicable only to video files (Restricted to .mp4/.avi)
- [x] Add Progress Bar

## Change Log
### 2026-01-12 (v1.1)
- **Refactor:** Complete code rewrite using modern C# practices.
- **New Feature:** Added Progress Bar for conversions.
- **New Feature:** "Warning on Close" to prevent accidental exits.
- **Installer:** Switched to Inno Setup (replacing the old manual installer).
- **Fix:** Resolved .mp4 file association issues.

###  2024-04-23
- **Added** - .avi to .mp4 convert settings.

## 🔗 Links
[![linkedin](https://img.shields.io/badge/linkedin-0A66C2?style=for-the-badge&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/kemal-kondak%C3%A7%C4%B1-b62173157/)
