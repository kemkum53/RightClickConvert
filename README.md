# RightClickConvert

**Türkçe** · [English](#english)

Windows Gezgini'nde bir video ya da ses dosyasına sağ tıklayın, tek tıkla dönüştürün,
sıkıştırın, sesini çıkarın veya kırpın. Arka planda [ffmpeg](https://ffmpeg.org) çalışır.

![RightClickConvert](docs/screenshot-tr.png)

## Kurulum

1. [Releases](https://github.com/kemkum53/RightClickConvert/releases) sayfasından
   `RightClickConvert-Setup-<sürüm>.exe` dosyasını indirip çalıştırın.
   Yönetici izni gerekmez; uygulama yalnızca sizin kullanıcınız için kurulur.
2. Kurulumda **“Dönüştür” sağ tık menüsünü** ekleyin (varsayılan olarak seçili).
3. İlk açılışta ffmpeg bulunamazsa uygulama, resmi Windows derlemesini (gyan.dev) indirip
   SHA-256 ile doğrulayarak kurmayı önerir. Bilgisayarınızda ffmpeg zaten varsa onu kullanır.

Kaldırmak için *Ayarlar → Uygulamalar* bölümünü kullanın; sağ tık menüsü ve indirilen
ffmpeg de silinir.

> Eski 1.x sürümü kuruluysa uygulama bunu fark eder ve kaldırmayı önerir
> (menüdeki “Convert with RightClickConvert” girdisi).

## Kullanım

### Hızlı: sağ tık menüsü
Dosyaya sağ tıklayın → **Dönüştür (RightClickConvert)** → bir hazır ayar seçin. Dönüştürme
hemen başlar. Birden fazla dosya seçerseniz hepsi aynı pencerede sıraya girer.

> Windows 11'de menü, *Daha fazla seçenek göster* (Shift+F10) altında yer alır.

| Video dosyalarında | Ses dosyalarında |
|---|---|
| MP4 (H.264), MP4 (H.265), WebM, MKV, GIF | MP3, M4A, WAV, FLAC, OGG, Opus |
| Sıkıştır ≤ 25 MB, ≤ 10 MB, 720p | Gelişmiş… |
| MP3, WAV, sesi kayıpsız çıkar, sesi kaldır | |
| Gelişmiş… | |

### Ayrıntılı: “Gelişmiş…” veya sürükle-bırak
Dosyaları pencereye sürükleyin (klasör de olur). Alt paneldeki her satırda solda dosyanın
**şu anki** değeri, sağda **çıktının** değeri yer alır. Değişecek satırların oku renklidir.

- **Listeden bir dosya seçin**: Panel yalnızca o dosyayı düzenler; her dosyanın kendi ayarı vardır.
- **Birden fazla dosya seçin**: Yalnızca değiştirdiğiniz alanlar hepsine uygulanır.
- **Hiçbir dosya seçili değilse**: Bekleyen tüm dosyalar düzenlenir.
- **Kırpma** her zaman dosyaya özeldir; yeni eklenen dosyalara taşınmaz.

Panel, dönüştürmeden önce tahmini boyutu ve olası sorunları gösterir. Örneğin:
- Ses dosyası video biçimine dönüştürülemez (bu biçimler soluk görünür).
- Hedef boyut bu uzunluk için çok küçük.
- Kalite belirgin şekilde düşecek ya da çözünürlük otomatik düşürülecek.
- GIF çok uzun.
- MP3'ü FLAC'a çevirmek kaliteyi artırmaz.

## Özellikler

- **Video:** MP4, MKV, WebM, MOV, AVI, GIF; H.264, H.265, VP9, AV1, MPEG-4 ya da kodlamadan aktarma.
- **Ses:** MP3, M4A (AAC), WAV, FLAC, OGG, Opus. Ayrıca videodan ses çıkarma, sesi kayıpsız ayıklama
  ve sesi kaldırma.
- **Sıkıştırma:** Hedef boyut (iki geçişli kodlama, sınırın altında kalır; gerekirse çözünürlüğü
  kendisi düşürür) veya kalite seviyesi.
- **Düzenleme:** Kırpma, çözünürlük, kare hızı, ses bit hızı, ses seviyesini dengeleme (EBU R128).
- **Donanım hızlandırma:** NVIDIA NVENC, Intel QSV ve AMD AMF otomatik algılanır.
- Gerçek ilerleme çubuğu, hız ve kalan süre; iptal; okunabilir hata mesajları.
- Var olan dosyaların üzerine asla yazılmaz (`video_converted.mp4`, `video_converted (2).mp4` …).
- **Türkçe / English** arayüz (Ayarlar → Dil). Sağ tık menüsünün dili de birlikte değişir.

## Komut satırı

```
RightClickConvert.exe --preset compress-25 video.mp4
RightClickConvert.exe --advanced a.mov b.mkv
RightClickConvert.exe --install-shell | --uninstall-shell
RightClickConvert.exe --set-language tr | en | auto
```

Hazır ayarlar: `mp4`, `mp4-h265`, `webm`, `mkv`, `mov`, `avi`, `remux-mp4`, `gif`,
`compress-25`, `compress-10`, `compress-720p`, `mp3`, `m4a`, `wav`, `flac`, `ogg`, `opus`,
`audio-copy`, `mute`.

## Geliştirme

Gereksinimler: Python 3.10+, kurulum dosyası için [Inno Setup 6](https://jrsoftware.org/isdl.php)
(`winget install JRSoftware.InnoSetup`).

```
python -m venv .venv
.venv\Scripts\pip install -e .[dev]
.venv\Scripts\python -m rightclickconvert        # kaynaktan çalıştır
.venv\Scripts\python -m pytest                   # testler (ffmpeg varsa uçtan uca testler de çalışır)
.venv\Scripts\python scripts\build.py            # dist\RightClickConvert.exe (taşınabilir tek dosya)
.venv\Scripts\python scripts\build.py --installer  # dist\RightClickConvert-Setup-<sürüm>.exe
```

Kaynaktan çalışırken kurulan sağ tık menüsü `.venv` içindeki `pythonw.exe`'yi çağırır.

### Çeviri
Kaynak metinler Türkçedir ve `_("…")` ile işaretlenir. İngilizceleri
`src/rightclickconvert/i18n_en.py` dosyasında bulunur. `tests/test_i18n.py`, işaretli her metnin
çevirisi olduğunu ve `{yer tutucu}`ların eşleştiğini denetler. Yeni metin eklediğinizde test
eksik çeviriyi söyler.

### Yapı

| Modül | Görevi |
|---|---|
| `options.py` | Biçimler, `ConversionOptions` ve hazır ayarlar |
| `command.py` | Seçenekler ve dosya bilgisinden ffmpeg komutları üretir (saf Python) |
| `advice.py` | Kaynak bilgisi, tahmini boyut, uyarılar ve hatalar |
| `ffmpeg.py` | ffmpeg'i bulma, ffprobe ile analiz, kodlayıcı ve donanım tespiti |
| `runner.py` | ffmpeg'i çalıştırma, ilerleme, iptal |
| `jobs.py` | Qt iş kuyruğu, arka planda analiz ve dönüştürme |
| `shell.py` | Sağ tık menüsü (HKCU) ve eski 1.x sürümünü kaldırma |
| `single_instance.py` | Çoklu seçimde tüm dosyaları tek pencerede toplar |
| `i18n.py`, `i18n_en.py` | Dil desteği |
| `ui/` | PySide6 arayüzü |
| `installer/` | Inno Setup kurulum betiği |

Eski C# (WinForms) sürümü ve v1.1 kurulum betiği `legacy/` klasöründedir.

## Sürüm geçmişi / Changelog

### v2.0.0 (2026-12-01)
- Python + PySide6 ile baştan yazıldı / complete rewrite in Python + PySide6.
- Kullanıcı bazlı sağ tık alt menüsü ve hazır ayarlar; çoklu seçim tek pencerede /
  per-user right-click submenu with presets; multi-select in one window.
- Video/ses dönüştürme, hedef boyuta sıkıştırma, kırpma, çözünürlük/FPS, ses dengeleme /
  video/audio conversion, target-size compression, trim, resolution/FPS, loudness.
- Dosya başına “şu an → yeni” seçenekleri, uyarılar ve boyut tahmini /
  per-file “current → new” options, warnings and size estimates.
- Donanım hızlandırma, ffmpeg otomatik indirme, Türkçe/English arayüz, yeni kurulum programı /
  hardware encoding, ffmpeg auto-download, Turkish/English UI, new installer.

### v1.1 (2026-01-12)
- C# kodu yenilendi, ilerleme çubuğu, kapatırken uyarı, Inno Setup kurulumu, .mp4 ilişkilendirme
  düzeltmesi / C# refactor, progress bar, close warning, Inno Setup installer, .mp4 association fix.

### 2024-04-23
- .avi → .mp4 dönüştürme ayarları / .avi to .mp4 convert settings.

## Bağlantılar / Links
[![linkedin](https://img.shields.io/badge/linkedin-0A66C2?style=for-the-badge&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/kemal-kondak%C3%A7%C4%B1-b62173157/)

---

<a id="english"></a>
## English

Right-click a video or audio file in File Explorer to convert, compress, extract audio or
trim it in one click. Powered by [ffmpeg](https://ffmpeg.org).

![RightClickConvert](docs/screenshot-en.png)

### Install
Download and run `RightClickConvert-Setup-<version>.exe` from
[Releases](https://github.com/kemkum53/RightClickConvert/releases). No administrator rights
are needed (per-user install). Keep **“Add Convert to the right-click menu”** checked. If ffmpeg
is missing, the app offers to download the official Windows build (gyan.dev, SHA-256 verified).
Uninstalling removes the menu and the downloaded ffmpeg. If the old 1.x version is installed,
the app detects it and offers to remove it.

### Use
- **Quick:** right-click a file → **Convert (RightClickConvert)** → pick a preset. Several
  selected files are queued in one window. On Windows 11 the menu is under *Show more options*.
- **Detailed:** choose *Advanced…* or drag files into the window. Each row of the options panel
  shows the file's **current** value on the left and the **output** value on the right.
  - Select a file in the list to edit only that file.
  - Select several files to change just the fields you touch on all of them.
  - Select nothing to edit all waiting files.
  - Trim points always belong to one file.
  - Before converting, the panel shows the estimated size and any problems (impossible
    conversions, too-small target size, very long GIFs, …).
- **Language:** Settings → Language (Turkish / English / system). The right-click menu
  follows it.

### Features
- Video formats: MP4, MKV, WebM, MOV, AVI and GIF, with H.264, H.265, VP9, AV1 or MPEG-4, or
  remux without re-encoding.
- Audio formats: MP3, M4A, WAV, FLAC, OGG and Opus. You can also extract or remove audio.
- Target-size compression uses two-pass encoding and lowers the resolution automatically when
  needed.
- Editing: trim, resolution, frame rate, audio bitrate and loudness normalization.
- NVENC/QSV/AMF hardware encoding is detected automatically.
- Real progress, speed and time left are shown. Existing files are never overwritten.

### Command line and development
See the [Turkish sections above](#komut-satırı); commands and file names are the same.
Translations live in `src/rightclickconvert/i18n_en.py`; `tests/test_i18n.py` fails when a
marked string has no translation.
