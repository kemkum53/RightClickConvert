"""English translations. Keys are the Turkish source strings used with _() / N_()."""

EN: dict[str, str] = {
    # ---- formats, codecs, presets, statuses
    "GIF (animasyon)": "GIF (animation)",
    "FLAC (kayıpsız)": "FLAC (lossless)",
    "H.264 (en uyumlu)": "H.264 (most compatible)",
    "H.265 / HEVC (daha küçük)": "H.265 / HEVC (smaller)",
    "AV1 (en küçük, yavaş)": "AV1 (smallest, slow)",
    "MPEG-4 Part 2 (eski cihazlar)": "MPEG-4 Part 2 (old devices)",
    "Kopyala (yeniden kodlama yok)": "Copy (no re-encoding)",
    "Yüksek": "High",
    "Dengeli": "Balanced",
    "Küçük dosya": "Small file",
    "MP4 (H.265, daha küçük)": "MP4 (H.265, smaller)",
    "MP4'e aktar (hızlı, görüntü korunur)": "Remux to MP4 (fast, video untouched)",
    "Sıkıştır (≤ 25 MB)": "Compress (≤ 25 MB)",
    "Sıkıştır (≤ 10 MB)": "Compress (≤ 10 MB)",
    "Sıkıştır (720p, küçük)": "Compress (720p, small)",
    "Sesi kayıpsız çıkar": "Extract audio (lossless)",
    "Sesi kaldır": "Remove audio",
    "Bekliyor": "Waiting",
    "Sırada": "Queued",
    "Dönüştürülüyor": "Converting",
    "Tamamlandı": "Done",
    "Hata": "Error",
    "İptal edildi": "Cancelled",
    "Otomatik (sistem dili)": "Automatic (system language)",

    # ---- option validation
    "Aynı biçimde kaydetmek yalnızca görüntü kopyalanırken desteklenir.":
        "Keeping the same format is only supported when copying the video.",
    "Bilinmeyen biçim: {name}": "Unknown format: {name}",
    "{container} biçimi {codec} desteklemiyor.": "{container} does not support {codec}.",
    "Görüntü kopyalanırken çözünürlük, FPS veya hedef boyut değiştirilemez.":
        "Resolution, FPS or target size cannot be changed while copying the video.",
    "Ses kopyalanırken normalleştirme veya hedef boyut kullanılamaz.":
        "Normalization or target size cannot be used while copying the audio.",
    "Kırpma bitişi başlangıçtan sonra olmalı.": "The trim end must be after the start.",
    "Hedef boyut sıfırdan büyük olmalı.": "The target size must be greater than zero.",
    "Geçersiz zaman: {text}": "Invalid time: {text}",

    # ---- command building
    "Kullanılan ffmpeg sürümünde '{encoder}' kodlayıcısı yok.":
        "The ffmpeg build in use has no '{encoder}' encoder.",
    "{size} MB bu uzunluktaki bir video için çok küçük (en az ~{minimum} MB gerekli). "
    "Kırpmayı veya daha büyük bir hedef deneyin.":
        "{size} MB is too small for a video this long (at least ~{minimum} MB needed). "
        "Try trimming it or a bigger target.",
    "Kırpma başlangıcı dosyanın süresinden sonra.": "The trim start is past the end of the file.",
    "Bu dosyada ses yok.": "This file has no audio.",
    "Süresi bilinmeyen dosyada hedef boyut kullanılamaz.":
        "A target size cannot be used for a file of unknown duration.",
    "Bu dosyada görüntü yok; bir ses biçimi seçin ({formats}).":
        "This file has no video; choose an audio format ({formats}).",
    "Kaynaktaki görüntü kodeği ({codec}) {container} içine kopyalanamaz. "
    "Yeniden kodlayan bir seçenek (ör. H.264) kullanın.":
        "The source video codec ({codec}) cannot be copied into {container}. "
        "Use an option that re-encodes (e.g. H.264).",

    # ---- advice
    "Yok": "None",
    "PCM (sıkıştırmasız)": "PCM (uncompressed)",
    "Görüntü yok": "No video",
    "Ses (orijinal)": "Audio (original)",
    "Aynı biçim": "Same format",
    "kopyala": "copy",
    "kırpılmış": "trimmed",
    "sessiz": "muted",
    "en fazla {size} MB": "at most {size} MB",
    " (kaynağa yakın)": " (close to the source)",
    " (içeriğe bağlı)": " (depends on content)",
    "GIF için {duration} çok uzun: dosya onlarca MB olabilir ve dönüştürme yavaşlar. "
    "5-15 saniyeye kırpmanız önerilir.":
        "{duration} is very long for a GIF: the file may be tens of MB and converting "
        "is slow. Trimming to 5-15 seconds is recommended.",
    "GIF'ler uzadıkça hızla büyür; kısa tutmak iyi olur.":
        "GIFs grow quickly with length; keeping them short is better.",
    "480p üstü GIF'ler çok büyük olur.": "GIFs above 480p get very large.",
    "Kaynak zaten {size}, hedeften küçük. Yine de yeniden kodlanır; dosya büyüyebilir.":
        "The source is already {size}, below the target. It will still be re-encoded; "
        "the file may get bigger.",
    "Bu boyuta sığdırmak için çözünürlük otomatik olarak {height}p'ye düşürülecek.":
        "To fit this size the resolution will be lowered to {height}p automatically.",
    "Görüntü için yalnızca ~{kbps} kbps kalıyor; kalite belirgin şekilde düşecek. "
    "Videoyu kırpmak veya hedefi büyütmek daha iyi sonuç verir.":
        "Only ~{kbps} kbps is left for the video; quality will drop noticeably. "
        "Trimming the video or raising the target gives better results.",
    "Hedef boyut iki geçişli kodlanır (yaklaşık iki kat süre).":
        "Target size uses two-pass encoding (about twice as long).",
    "Kaynak ses zaten kayıplı ({codec}); {format} kaliteyi artırmaz, sadece dosyayı büyütür.":
        "The source audio is already lossy ({codec}); {format} won't improve quality, "
        "it only makes the file bigger.",
    "Kaynak ses {kbps} kbps; daha yüksek bit hızı kaliteyi artırmaz.":
        "The source audio is {kbps} kbps; a higher bitrate won't improve quality.",
    "AV1 en küçük dosyayı verir ama kodlaması yavaştır.":
        "AV1 gives the smallest file but encodes slowly.",
    "Kaynak zaten bu çözünürlükte veya daha küçük; büyütme yapılmaz.":
        "The source is already this resolution or smaller; it won't be upscaled.",
    "Yalnızca ses kaydedilir, görüntü atılır.": "Only the audio is saved; the video is dropped.",
    "dosyaya göre değişir": "varies per file",

    # ---- runner / ffmpeg / download
    "Diskte yeterli alan yok.": "Not enough disk space.",
    "Dosyaya yazma izni yok (dosya başka bir programda açık olabilir).":
        "No permission to write the file (it may be open in another program).",
    "Dosya bozuk ya da desteklenmeyen bir biçimde.": "The file is corrupt or in an unsupported format.",
    "Seçilen biçim bu kodek ile uyumlu değil.": "The chosen format is not compatible with this codec.",
    "NVIDIA donanım kodlaması kullanılamıyor.": "NVIDIA hardware encoding is not available.",
    "ffmpeg bilinmeyen bir hatayla durdu.": "ffmpeg stopped with an unknown error.",
    "Dosya okunamadı.": "The file could not be read.",
    "Dosyada görüntü veya ses bulunamadı.": "No video or audio was found in the file.",
    "İndirilen dosyanın doğrulaması başarısız oldu (SHA-256 uyuşmuyor).":
        "Verifying the download failed (SHA-256 mismatch).",
    "Arşivde ffmpeg / ffprobe bulunamadı.": "ffmpeg / ffprobe not found in the archive.",
    "Bu sistem için uygun ffmpeg derlemesi bulunamadı.":
        "No suitable ffmpeg build was found for this system.",
    "ffmpeg kuruldu ancak bulunamadı.": "ffmpeg was installed but could not be found.",

    # ---- explorer menu / command line
    "Gelişmiş…": "Advanced…",
    "Dönüştür (RightClickConvert)": "Convert (RightClickConvert)",
    "ffmpeg tabanlı video/ses dönüştürücü.": "ffmpeg-based video/audio converter.",
    "Hazır ayarlar: ": "Presets: ",
    "Dönüştürülecek dosyalar": "Files to convert",
    "Dosyaları bu hazır ayarla hemen dönüştür": "Convert the files right away with this preset",
    "Dosyaları ekle ve seçenekleri göster": "Add the files and show the options",
    "Sağ tık menüsünü kur": "Install the right-click menu",
    "Sağ tık menüsünü kaldır": "Remove the right-click menu",

    # ---- ffmpeg setup
    "ffmpeg gerekli": "ffmpeg required",
    "Dönüştürme için ffmpeg gerekiyor ancak bilgisayarınızda bulunamadı.":
        "ffmpeg is needed for converting but was not found on your computer.",
    "Hazır bir ffmpeg derlemesi ({source}) indirilip doğrulanarak yalnızca bu uygulama için "
    "kurulabilir.":
        "A ready-made ffmpeg build ({source}) can be downloaded, verified and installed for "
        "this app only.",
    "İndir ve kur": "Download and install",
    "Klasör seç…": "Choose folder…",
    "Şimdi değil": "Not now",
    "ffmpeg ve ffprobe'un bulunduğu klasörü seçin":
        "Choose the folder containing ffmpeg and ffprobe",
    "Seçilen klasörde ffmpeg ve ffprobe bulunamadı.":
        "ffmpeg and ffprobe were not found in the chosen folder.",
    "ffmpeg indiriliyor…": "Downloading ffmpeg…",
    "İptal": "Cancel",
    "İptal ediliyor…": "Cancelling…",
    "ffmpeg indirilemedi": "Could not download ffmpeg",
    "İnternet bağlantınızı kontrol edin veya ffmpeg'i elle kurup Ayarlar'dan konumunu seçin.":
        "Check your internet connection, or install ffmpeg yourself and choose its folder "
        "in Settings.",

    # ---- main window
    "Dosya ekle…": "Add files…",
    "Bitenleri temizle": "Clear finished",
    "Ayarlar": "Settings",
    "Seçenekler": "Options",
    "Dosya": "File",
    "Hedef / çıktı": "Target / output",
    "Durum": "Status",
    "İlerleme": "Progress",
    "Dönüştürmek istediğiniz dosyaları buraya sürükleyin\nya da dosya yöneticisinde dosyaya "
    "sağ tıklayıp\n“Dönüştür” menüsünü kullanın.":
        "Drag the files you want to convert here\nor right-click a file in your file manager\n"
        "and use the “Convert” menu.",
    "Tümünü iptal et": "Cancel all",
    "Dönüştür": "Convert",
    "Dönüştür ({count})": "Convert ({count})",
    "Seçileni dönüştür": "Convert selected",
    "Seçilenleri dönüştür ({count})": "Convert selected ({count})",
    "Dosya seç": "Choose files",
    "Medya dosyaları ({patterns});;Tüm dosyalar (*.*)": "Media files ({patterns});;All files (*.*)",
    "Geçersiz seçenek": "Invalid option",
    "Bazı dosyalar başlatılamadı": "Some files could not be started",
    "Aşağıdaki dosyaların ayarlarını düzeltin:": "Fix the settings of these files:",
    "Eski sürüm bulundu": "Old version found",
    "Bilgisayarda RightClickConvert 1.x kurulu; sağ tık menüsünde eski “Convert with "
    "RightClickConvert” girdisi görünüyor.\n\nEski sürüm kaldırılsın mı? (Yönetici izni istenecek.)":
        "RightClickConvert 1.x is installed; the old “Convert with RightClickConvert” entry "
        "shows up in the right-click menu.\n\nUninstall the old version? (Administrator "
        "permission will be requested.)",
    "Sağ tık menüsü": "Right-click menu",
    "Video ve ses dosyalarına sağ tıklayınca “Dönüştür” menüsü eklensin mi?\n\nYönetici izni "
    "gerekmez; Ayarlar'dan istediğiniz zaman kaldırabilirsiniz.":
        "Add a “Convert” menu when right-clicking video and audio files?\n\nNo administrator "
        "permission needed; you can remove it any time in Settings.",
    "Menü eklenemedi:": "Could not add the menu:",
    "Dosya okunamadı: {error}": "Could not read the file: {error}",
    "Seçenekler — yeni eklenecek dosyalar için varsayılan": "Options — defaults for new files",
    "Buradaki ayarlar bundan sonra eklediğiniz dosyalara uygulanır.":
        "These settings apply to files you add from now on.",
    "Seçenekler — {name}": "Options — {name}",
    "Seçenekler — {count} seçili dosya": "Options — {count} selected files",
    "Seçenekler — bekleyen {count} dosyanın tümü": "Options — all {count} waiting files",
    "Yalnızca değiştirdiğiniz alanlar hepsine uygulanır.":
        "Only the fields you change are applied to all of them.",
    "Tek dosya için listeden seçin.": "Select one in the list to set it alone.",
    "Bu dosya işleme alındı; ayarları salt okunur. Değiştirmek için iptal edip sağ tık → "
    "“Yeniden dene” kullanın.":
        "This file has been processed; its settings are read-only. To change them, cancel "
        "and use right-click → “Retry”.",
    "Seçenekleri değiştirmek için satırı seçin.": "Select the row to change its options.",
    "Okunamadı": "Unreadable",
    "Ayrıntı için çift tıklayın.": "Double-click for details.",
    "çalışıyor…": "working…",
    "İlerleme · hız (gerçek zamanın katı) · tahmini kalan süre":
        "Progress · speed (times real time) · estimated time left",
    "çift tıklayın": "double-click",
    "Dönüştürme başarısız": "Conversion failed",
    "{name} dönüştürülemedi.": "{name} could not be converted.",
    "Klasörde göster": "Show in folder",
    "Dosyayı aç": "Open file",
    "Hata ayrıntısı": "Error details",
    "Yeniden dene": "Retry",
    "İptal et": "Cancel",
    "Listeden kaldır": "Remove from list",
    "ffmpeg bulunamadı. Ayarlar'dan indirebilir veya konumunu seçebilirsiniz.":
        "ffmpeg not found. You can download it or choose its folder in Settings.",
    "{running} dönüştürülüyor, {queued} sırada": "{running} converting, {queued} queued",
    "{count} tamamlandı": "{count} done",
    "{count} başarısız": "{count} failed",
    "{count} bekliyor": "{count} waiting",
    "Dönüştürme sürüyor": "Conversion in progress",
    "Devam eden dönüştürmeler iptal edilecek. Çıkılsın mı?":
        "Running conversions will be cancelled. Quit?",
    "Devam eden dönüştürmeler bitince uygulamayı yeniden açın.":
        "Reopen the app once the running conversions have finished.",

    # ---- options panel
    "okunuyor…": "reading…",
    "karışık": "mixed",
    "Özel": "Custom",
    "Hazır ayar seçmek aşağıdaki tüm alanları doldurur.": "Choosing a preset fills in all fields below.",
    "{name} — yalnızca ses": "{name} — audio only",
    "Sesi kayıpsız çıkar (orijinal kodek)": "Extract audio losslessly (original codec)",
    "Kaynakla aynı biçim (kopyala)": "Same format as source (copy)",
    "Kalite: {level}": "Quality: {level}",
    "En fazla {height}p": "Up to {height}p",
    "Çözünürlük aynı": "Same resolution",
    "FPS aynı": "Same FPS",
    "Bit hızı: otomatik": "Bitrate: automatic",
    "Kaldır": "Remove",
    "Seviyeyi dengele": "Normalize level",
    "EBU R128 (loudnorm) ile ses yüksekliğini standart seviyeye getirir.":
        "Brings loudness to a standard level with EBU R128 (loudnorm).",
    "baştan": "from start",
    "sona kadar": "to end",
    "Saniye (90), dk:sn (1:30) veya sa:dk:sn (0:01:30) biçiminde.":
        "As seconds (90), min:sec (1:30) or h:min:sec (0:01:30).",
    "Sınırla:": "Limit:",
    "Çıktı bu boyutun altında kalacak şekilde bit hızı hesaplanır (iki geçişli kodlama).":
        "The bitrate is calculated so the output stays below this size (two-pass encoding).",
    "Destekleniyorsa ekran kartıyla (NVENC/QSV/AMF/VideoToolbox) kodlar. Algılanıyor…":
        "Encodes on the graphics card (NVENC/QSV/AMF/VideoToolbox) when supported. Detecting…",
    "Şu an (kaynak)": "Now (source)",
    "Yeni (çıktı)": "New (output)",
    "Hazır ayar:": "Preset:",
    "Biçim:": "Format:",
    "Video:": "Video:",
    "Görüntü:": "Picture:",
    "Ses:": "Audio:",
    "Süre / kırp:": "Length / trim:",
    "Boyut:": "Size:",
    "Tahmini: {estimate}": "Estimated: {estimate}",
    "Algılanan donanım kodlayıcıları: {names}.\nHedef boyut seçildiğinde doğruluk için yazılım "
    "kodlayıcı kullanılır.":
        "Detected hardware encoders: {names}.\nWith a target size the software encoder is used "
        "for accuracy.",
    "Bu bilgisayarda kullanılabilir donanım kodlayıcı bulunamadı; yazılım kodlayıcı kullanılacak.":
        "No usable hardware encoder was found on this computer; the software encoder will be used.",
    "— (görüntü yok)": "— (no video)",
    "Kaynak dosyada bu biçim için gereken akış yok.":
        "The source file lacks the stream this format needs.",

    # ---- settings dialog
    "Dil / Language": "Dil / Language",
    "Dönüştür: {label}": "Convert: {label}",
    "Windows 11'de menü “Diğer seçenekleri göster” altındadır (Shift+F10).":
        "On Windows 11 the menu is under “Show more options” (Shift+F10).",
    "Finder'da dosyaya sağ tıklayıp “Hızlı Eylemler” altında bulunur. Görünmüyorsa Sistem "
    "Ayarları → Klavye → Klavye Kısayolları → Servisler'den açın.":
        "In Finder, right-click a file and look under “Quick Actions”. If they are missing, "
        "turn them on in System Settings → Keyboard → Keyboard Shortcuts → Services.",
    "Dolphin'de sağ tık menüsünde; Nautilus/Nemo/Caja'da “Betikler” alt menüsünde; diğer "
    "dosya yöneticilerinde “Birlikte aç” altında görünür.":
        "In Dolphin it is in the right-click menu; in Nautilus/Nemo/Caja under “Scripts”; in "
        "other file managers under “Open With”.",
    "Eski RightClickConvert 1.x kurulu; menüde ayrıca “Convert with RightClickConvert” görünür.":
        "The old RightClickConvert 1.x is installed; “Convert with RightClickConvert” also "
        "shows up in the menu.",
    "Eski sürümü kaldır": "Uninstall old version",
    "Eski sürüm": "Old version",
    "Kaldırma başlatılamadı veya iptal edildi.": "Uninstall could not start or was cancelled.",
    "İndir / güncelle": "Download / update",
    "Kaynak dosyanın yanına": "Next to the source file",
    "Şu klasöre:": "Into this folder:",
    "Çıktı klasörü": "Output folder",
    "Çıktı dosya adının sonuna eklenir: video.mp4 → video_converted.mp4":
        "Appended to the output file name: video.mp4 → video_converted.mp4",
    "Aynı anda kaç dosyanın dönüştürüleceği. ffmpeg zaten tüm çekirdekleri kullandığı için "
    "1-2 önerilir.":
        "How many files to convert at once. ffmpeg already uses all cores, so 1-2 is recommended.",
    "Sağ tık menüsünden başlatılan dönüştürme bitince pencereyi kapat":
        "Close the window when a conversion started from the right-click menu finishes",
    "Çıktı": "Output",
    "Dosya adı eki:": "File name suffix:",
    "Eşzamanlı iş:": "Parallel jobs:",
    "Kaydet": "Save",
    "Dil değişikliği uygulama yeniden başlatılınca geçerli olur. Şimdi yeniden başlatılsın mı?":
        "The language change takes effect after a restart. Restart now?",
    "Menü kurulu: medya dosyalarına sağ tıklayıp “Dönüştür” menüsünü kullanabilirsiniz.":
        "Menu installed: right-click media files and use the “Convert” menu.",
    "Menü kurulu değil.": "Menu not installed.",
    "Kur": "Install",
    "ffmpeg bulunamadı.": "ffmpeg not found.",
    "Kullanılan: {path}": "In use: {path}",
    "Lütfen bir çıktı klasörü seçin.": "Please choose an output folder.",
}
