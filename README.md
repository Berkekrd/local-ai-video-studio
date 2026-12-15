# Yerel AI kısa video stüdyosu

Windows + Docker Desktop WSL 2 için Türkçe senaryo, incelenebilir sahneler, ComfyUI çizimleri, Piper anlatımı, SRT ve dikey MP4 hattı. Varsayılan üretim yereldir. İsteğe bağlı Hugging Face video bağlantısı yalnızca bulut yöntemi ve açık gönderim onayıyla kullanılır; sınırlı ücretsiz kredi ve API anahtarı gerektirir. Sosyal paylaşım yapılmaz. Kurulum/model indirme internet ister.

**Mevcut durum (3 Kasım 2026):** WSL 2 ve Docker Linux motoru çalışıyor. GPU geçişi, gerçek CUDA hesabı, ComfyUI görseli, Türkçe Piper sesi ve 1080×1920 MP4 üretimi doğrulandı. Varsayılanlar: CPU'da Qwen3 4B Q4_K_M, GPU'da çizim odaklı DreamShaper 8 (SD 1.5 tabanlı), Türkçe Ilkiz Piper. Ayrıntı ve gerçek test çıktıları: `VERIFICATION.md`.

## Donanım ve disk

Windows 11 Home 25H2, build 26200; 32 GB RAM; RTX 4050 Laptop 6141 MiB, Windows NVIDIA sürücüsü 617.42. İlk denetimde D: yaklaşık 474.6 GiB, C: 583.3 GiB boştu. Windows ürün kayıt anahtarı tarihsel olarak “Windows 10 Home” yazsa da build 26200 Windows 11'dir.

Aktif modeller yaklaşık 4.7 GB: DreamShaper 8 2.13 GB, Qwen3 4B Q4 2.5 GB, Türkçe Ilkiz Piper 63.5 MB. İlk denenen temel SD 1.5 (4.3 GB) ve Qwen 1.5B (1 GB) bu bilgisayarda korunmuştur; yeni kurulumda indirilmez. Konteyner katmanları, kurulum paketleri ve önbelleklerle **en az 50 GiB**, rahat çalışma için 80 GiB boşluk ayırın. Her bölüm ve ara sahne videoları ayrıca yer kaplar. İndirme betiği önce gerçek boş alanı denetler. Docker'ın Linux sanal diski ayrıca varsayılan olarak C: altında büyür; C: üzerinde de yeterli alan bulunmalı. Gerekirse Docker Settings → Resources → Advanced bölümünden disk konumunu D: olarak seçin.

## Kurulum ve ilk çalıştırma

1. Windows'u normal şekilde yeniden başlatın. Docker Desktop'ı açın; varsa sözleşme ekranını kendiniz değerlendirin. Hesapla giriş gerekmez. WSL 2/Linux containers kullanın. `wsl --version` ve `docker version` çalışmalı; ikinci komut Server bilgisini de göstermeli.
2. PowerShell'de proje klasörünü açın:

```powershell
cd D:\local-ai-video-studio
if (!(Test-Path .env)) { Copy-Item .env.example .env }
docker compose config --quiet
docker compose build
docker compose up -d
python scripts/download_models.py
```

Model indirme açık bir kurulum adımıdır; arayüz eksik model için internetten otomatik dosya indirmez. Görsel modeli daha önce indirildiyse SHA256 kaydıyla doğrulanır ve yeniden indirilmez. Ollama içerik adresli katmanları önbelleğe alır. Ağırlıklar model yayıncısının kendi deposundan gelir. Bir model kimlik doğrulaması istemeden indirilemiyorsa betik hata verir; hesap veya anahtar istemez.

3. İndirme betiği, [yayıncısı MIT lisansı bildiren Türkçe Ilkiz Piper modelini](https://huggingface.co/ilkeraktuna/piper-tts-tr-ilkiz-medium) indirir. Yerel dosya adı `tr_TR-commercial.onnx` olan bu ses, kaynak revision ve SHA256 kaydıyla tutulur. Yayıncı eğitim verisini ve temel modeli belgelemiyor; yayımlanan model lisansı esas alınmıştır. Başka bir izinli model kullanacaksanız `models/voices/` içine şunları koyun:

```text
tr_TR-commercial.onnx
tr_TR-commercial.onnx.json
MODEL_CARD.md
LICENSE_APPROVED.txt
```

Son dosyada kaynak, modelin SHA256 değeri ve ticari izin belgesinin yerini kaydedin. Bu işaret dosyası hukuki izin sağlamaz; yayımlanan lisansın denetlendiğini kaydeder. Başka dosya adı için `.env` içindeki `VOICE` alanını değiştirin. DFKI, Fettah veya Fahrettin otomatik indirilmez. Nedeni `SOURCES_AND_LICENSES.md` içinde.

4. İndirmeler tamamlanınca internet çıkışını üretim ağı için kapatın ve gerçek testleri çalıştırın:

```powershell
docker compose -f compose.yaml -f compose.offline.yaml up -d --no-build --pull never
powershell -File scripts/verify.ps1
```

Offline override Compose 2.24.4+ gerektirir. `verify.ps1`, önce konteynerde `nvidia-smi`, ardından gerçek CUDA tensor hesabı çalıştırır; sonra 256×448 tek AI görseli, kısa Türkçe ses ve 1080×1920 MP4 üretir. Ses yoksa bu test başarılı sayılmaz. Sonuçlar `outputs/smoke-*/` altında, GPU çıktısı `data/gpu-container.txt` içindedir. WSL içine NVIDIA Linux sürücüsü kurmayın; Windows sürücüsü GPU'yu WSL'ye sunar.

Studio, ComfyUI ve Ollama üretim sırasında internete çıkışı olmayan iç ağda tutulur. Küçük Nginx web geçidi yalnızca `127.0.0.1:7860` portunu açar; model ve çıktı klasörleri bu geçide bağlanmaz. Bu geçit Docker Desktop'ta iç ağ servisinin Windows localhost üzerinden erişilebilmesini sağlar. Ollama'nın indirme ağı kurulumdan sonra offline override ile kaldırılır.

## Kullanım

[Yerel arayüz](http://127.0.0.1:7860) üzerinden kendi serinizi ekleyin veya bağımsız video oluşturun. Fikrinizi, isteğe bağlı başlığı, görsel tarzı, izleyiciyi ve hedef süreyi girin. Eski hazır seriler yeni oluşturma ekranından kaldırıldı; mevcut bölümler korunur.

Senaryo CPU'daki Qwen tarafından üretilir ve ikinci bir yerel model denetiminden geçer. Ardından sahne kartlarında anlatım ve **İngilizce görsel istemlerini de** inceleyin; yaş uygunluğu onayı olmadan medya üretimi başlamaz. Otomatik denetim kusursuz değildir; yayımlamadan önce görüntüleri, sesi ve altyazıları izleyin. Gerilim serisi küçük çocuk yaş seçimlerini API seviyesinde reddeder.

Çocuk serisindeki `learning_fact`, `prompts/facts.json` içindeki kısa doğa bilgilerinden seçilir; bilgi ve ona bağlı öğrenme sorusu son sahneye eklenir. Bu alanın son anlatımdan çıkarılması üretimi durdurur. Çiçek tadımı gibi taklit edilebilecek davranışlar için ayrıca bir ön kontrol vardır; bu kontrol ve yerel model denetimi insan incelemesinin yerini tutmaz. Şablonları veya bilgi listesini değiştirdikten sonra `docker compose -f compose.yaml -f compose.offline.yaml up -d --build studio` çalıştırın; bunu aktif iş yokken yapın.

Her bölüm `outputs/<benzersiz-kimlik>/` altında `final.mp4`, `script.md`, `scenes.json`, `prompts.md`, `captions.srt`, `voice.wav`, `settings.json`, `verification.json`, sahne PNG/WAV/MP4 ve ComfyUI graph dosyalarını tutar. Ekrandan eski bölümlere dönülebilir. Yeniden başlatma sırasında yarım kalan işler hata durumuna alınır; mevcut dosyalar silinmez. Yeni iş oluşturup tekrar deneyin. Kuyruk tek süreç/tek worker içindir; birden fazla studio replikası çalıştırmayın.

## VRAM ve kalite

Ollama'ya GPU verilmez; `num_gpu: 0`, 8 CPU thread ve kapalı düşünme modu kullanılır. Senaryo ve denetim çağrıları arasında model en çok 30 saniye tutulur, denetim sonunda `keep_alive: 0` ile boşaltılır. ComfyUI `--lowvram`, batch 1, 432×768 DreamShaper 8 (SD 1.5 tabanlı), 20 Euler adımı kullanır. Yalnızca tek worker sahneleri sırayla üretir; ComfyUI/Ollama dış portları yayımlanmaz. Başka uygulamalar VRAM tüketiyorsa kapatın. Doğrudan metinden uzun video yoktur; FFmpeg CPU ile pan/zoom yapar ve 1080×1920 H.264/AAC çıktı üretir. Bu çıktı yükseltilmiş çözünürlüktür; 1080p yerel AI detayına eşdeğer değildir.

Karakter rehberi her isteme eklenir ve sabit seed kullanılır; görsel kimlik tutarlılığı garanti edilmez. Küçük Qwen modelinin Türkçe anlatımı ve İngilizce istemleri düzenleme gerektirebilir. Hedef süre yaklaşık kelime bütçesidir; gerçek ses süresi ayarlara yazılır. Altyazı zamanları sahne WAV süresi üzerinden kelime sayısıyla dağıtılır; zorlanmış hizalama yapılmaz.

## Başlatma, durdurma ve günlükler

```powershell
# Kurulum sonrası çevrimdışı üretim
docker compose -f compose.yaml -f compose.offline.yaml up -d --no-build --pull never
docker compose logs --tail 100 studio comfyui ollama
docker compose stop
# Konteynerleri kaldırır; bind mount içindeki modeller/çıktılar korunur
docker compose down
```

Modeller: `models/comfyui`, `models/ollama`, `models/voices`. İş akışları: `data/workflows`. Büyük dosyalar, `.env`, kurulum paketleri, cache ve çıktılar Git'e dahil edilmez. `.dockerignore` bunların build bağlamına da girmesini önler. Mevcut MIT LICENSE korunmuştur; bağımlılık/model lisansları ayrıdır. GitHub'a push yapılmadı. Kod deposu olarak paylaşılabilir; doğrulama engelleri giderilmeden “çalışır teslim” diye işaretlemeyin.

## Docker henüz çalışmıyorsa arayüz önizlemesi

Bu oturumda `.venv` içine arayüz bağımlılıkları kuruldu. Yeniden başlatma sonrasında yalnızca arayüzü açmak için:

```powershell
powershell -File scripts/start-local-ui.ps1
```

Bu mod Ollama veya ComfyUI'yi çalıştırmaz; AI üretim yerine geçmez. Docker'ı başlatmadan önce bu sunucuyu Ctrl+C ile kapatın; ikisi aynı 7860 portunu kullanır.

Arka plandaki host önizlemesini kapatmak için `powershell -File scripts/stop-local-ui.ps1` kullanın. Yeniden başlatma sonrası toplu kurulum/indirme için `powershell -File scripts/start.ps1 -DownloadModels`, sonraki çevrimdışı başlangıçlar için `powershell -File scripts/start.ps1` kullanılabilir. Betikler sözleşme kabul etmez ve Windows'u yeniden başlatmaz.

## Sorun giderme ve geliştirme

- `Virtual Machine Platform is not enabled`: Windows özelliği etkinleştirildikten sonra bilgisayarı yeniden başlatın. BIOS sanallaştırmasını yalnızca hâlâ gerekiyorsa kontrol edin.
- Docker Server yok: Desktop'ın motoru çalışmıyor. WSL durumunu ve Docker ekranını kontrol edin; sözleşmeleri otomatik kabul etmeyin.
- `CUDA out of memory`: uygulama ComfyUI belleğini boşaltıp yalnızca başarısız sahneyi 360×640 ile bir kez tekrar dener; durumu arayüzde bildirir ve `settings.json` içine yazar. Hâlâ hata varsa başka GPU işlerini kapatın. Sessiz CPU/bulut geçişi yapılmaz. Bu geri dönüş yolu gerçek bir OOM yaratılarak zorlanmadı; normal CUDA ve görsel üretim testi geçti.
- `checkpoint not found`: model dosyasının `models/comfyui/checkpoints/` altında ve `CHECKPOINT` adıyla eşleştiğini kontrol edin.
- Ollama model bulunamadı: kurulum ağında `python scripts/download_models.py` çalıştırın; ardından offline override ile yeniden başlatın.
- Ses engeli: yukarıdaki lisanslı model/config/izin kaydı olmadan üretim başlamaz. NC sesler kullanılmaz.
- Senaryo JSON veya güvenlik denetimi hatası: günlükte nedenini inceleyin, daha sade konu ile yeni iş oluşturun. Başarısız AI üretimi sahte örnek çıktıyla başarılı gösterilmez.
- Python testleri: `.venv\Scripts\python -m unittest discover -s tests -v`. Sentetik FFmpeg kodlama testi: `.venv\Scripts\python scripts/ffmpeg_smoke.py`; bunun için `imageio-ffmpeg==0.6.0` gerekir. Bu sentetik test AI veya Türkçe TTS testi değildir.

## Resmî belgeler

[Docker Windows kurulumu](https://docs.docker.com/desktop/setup/install/windows-install/), [Docker GPU desteği](https://docs.docker.com/desktop/features/gpu/), [Microsoft WSL](https://learn.microsoft.com/windows/wsl/install), [ComfyUI](https://github.com/comfyanonymous/ComfyUI), [Ollama](https://github.com/ollama/ollama), [Piper](https://github.com/OHF-Voice/piper1-gpl), [FFmpeg](https://ffmpeg.org/).

## Yeni video atölyesi (7 Kasım 2026)

Arayüz artık hazır seri seçmeye zorlamaz. Bağımsız video oluşturabilir; kendi serinizi adı, açıklaması ve görsel tarzıyla ekleyip düzenleyebilirsiniz. Seriler `outputs/series.json` içinde kalıcıdır. İş oluşturulurken seri ayarlarının kopyası alınır; sonraki seri değişiklikleri eski işleri değiştirmez. Başlık isteğe bağlıdır ve girildiğinde korunur. Sahne kartlarından anlatımı ve görsel istemini değiştirebilir, sahne ekleyip kaldırabilirsiniz. Üretim günlüğü ve tamamlanan sahnelerin görselleri üretim sırasında görünür; sayfa yenilendiğinde son iş açılır.

Yerel yöntem RTX 4050 6 GB üzerinde ComfyUI ile görsel üretir, ardından Piper ve FFmpeg ile sesli kamera hareketli video hazırlar. Bu yöntem nesnelerin hareket ettiği video diffusion değildir. Senaryo CPU üzerinde çalışır; GPU belleği görseller için ayrılır.

### İsteğe bağlı hareketli bulut videosu

Hugging Face Inference Providers üzerinden fal.ai / Wan video bağlantısı eklendi. Ücretsiz aylık kredi sınırlıdır ve bir video için yeterli olmayabilir. Sınırsız ücretsiz video API'si vaat edilmez; sağlayıcı kullanılabilirliği değişebilir. API anahtarı olmadan çalışmaz. Gemini/Veo API'nin ücretsiz video katmanı yoktur.

1. Hugging Face hesabından Inference Providers yetkili token alın; `.env` içinde `HF_TOKEN` alanına yazın. Tokenı Git'e eklemeyin.
2. Bulut bağlantısı için açıkça internet erişimi olan sürümü başlatın:

```powershell
docker compose -f compose.yaml -f compose.offline.yaml -f compose.cloud.yaml up -d --build studio
```

3. Arayüzde Bulut yöntemini seçin ve istem gönderimi kutusunu işaretleyin. Yerel üretim kendi başına buluta geçmez. Token arayüze veya iş dosyalarına yazılmaz. Süre, çözünürlük ve ses bulut modeline bağlıdır; yerel süre seçimi buluta uygulanmaz. Kredi yetersizliğinde otomatik tekrar veya kredi satın alma yapılmaz. Hesapta ücretli bakiye varsa sağlayıcı bunu kullanabilir.

Kaynaklar: https://huggingface.co/docs/inference-providers/tasks/text-to-video ve https://huggingface.co/docs/inference-providers/pricing

## ComfyUI bekleme ve günlük düzeltmesi

ComfyUI için 15 dakikalık toplam bekleme sınırı kaldırıldı. HTTP bağlantı istekleri kısa süre aşımıyla yeniden denenir; bu, GPU işini durdurmaz. Canlı WebSocket olayları işlem adı ve örnekleme adımlarını; HTTP takibi kuyruk konumunu ve VRAM kullanımını bildirir. WebSocket kesilirse HTTP takibi devam eder. Gerçek ComfyUI hataları ve kaybolmuş işler açık hata verir.

Her işin `production.log` dosyası tüm yeni günlük kayıtlarını saklar; arayüz son 200 kaydı gösterir ve dosyayı indirme bağlantısı sağlar. Eski işlerin geçmişinde bulunmayan ayrıntılar geriye dönük oluşturulmaz. Hatalı yerel işler “Bu üretimi yeniden dene” düğmesiyle kayıtlı ayarlarla yeniden başlatılabilir.

SaveImage çıktı adı her gönderimde benzersizdir; hesaplama önbelleği korunur ama tamamlanmış işin boş çıktı kaydıyla sonsuza kadar beklemesi önlenir. Tamamlanmış boş çıktı bir kez yeniden kaydedilir, yine boşsa gerçek hata gösterilir.

## 8 Kasım 2026 — Reel ve ses seçenekleri

Reel indirmede 60 MB / 120 saniye filtreleri ve toplam 180 saniyelik kesme kaldırıldı. Video ve ses ayrı sunulursa yt-dlp bunları FFmpeg ile MP4'e birleştirir. İndirici hatası artık kısa gerçek hata metniyle görünür; teknik stderr ilgili referans klasöründeki download.log dosyasında tutulur. Instagram erişim koşulları değişebilir; yerel çalışmak karşı servisin giriş gereksinimini kaldırmaz.

Anlatıcı listesi: yerel Ilkiz; çevrimiçi Emel, Ahmet, Andrew, Brian, Ava ve Emma. Son dört seçenek çok dillidir; Türkçe telaffuz tercihi için kullanıcının kendi metniyle önizleme önerilir. Her biri ayrı ses modelidir, eski sesin hız varyantı değildir. Çevrimiçi seçeneklerde metin Microsoft Edge TTS hizmetine gönderilir ve kullanıcı onayı gerekir. Referanstaki ses klonlanmaz.

## 100% Ücretsiz ve Açık Kaynak Üretim Güncellemesi

- **Yerel Açık Kaynak AI Hareketli Video (`local_video`):** ComfyUI çekirdek düğümleriyle çalışan yerel **LTX-Video 2B Distilled FP8 + T5-XXL FP8** Image-to-Video hattı doğrudan uygulamaya bağlandı (`workflows/ltxv-i2v-lowvram-api.json`). Ücretli bulut API'si veya kredi gerekmeden gerçek sahne hareketi, Piper Türkçe seslendirme ve 1080×1920 altyazılı MP4 üretilir.
- **Tutarlı Model Kurulumu (`.env` eşleştirme):** `scripts/download_models.py` artık `.env` içindeki `OLLAMA_MODEL`, `VISION_MODEL` ve `SUMMARY_MODEL` ayarlarını okur; `--vision`, `--whisper`, `--video` veya tek komutla `--all` bayraklarıyla tüm ücretsiz açık kaynak bileşenleri (LLM + Görsel + Piper + Vision + Çevrimdışı Whisper + LTX-Video) SHA256 doğrulamasıyla indirir.
- **macOS / Linux ve CPU Desteği:** NVIDIA GPU olmayan bilgisayarlar için `compose.cpu.yaml` eklendi; macOS/Linux için `scripts/start.sh` ve `scripts/verify.sh`, Windows için `-Cpu` ve `-DownloadAll` bayraklı `scripts/start.ps1` hazır.
- **Çevrimdışı Referans MP4 Yükleme ve Tam Profil Aktarımı:** Arayüze 60 MB'a kadar çevrimdışı MP4 sürükle-bırak yükleme eklendi; 4 karenin tamamı ve Qwen2.5-VL görsel profili (`character_prompt`, `style_prompt`, `avoid_prompt`) senaryo ve üretime eksiksiz aktarılır.
- **Varsayılan 0 € Odaklı Arayüz:** Bulut (`huggingface`) motoru varsayılan olarak gizlidir (`ENABLE_CLOUD_ENGINE=0`); yalnızca `compose.cloud.yaml` açıkça etkinleştirildiğinde açılır. Koyu/açık tema, canlı eksik model kontrol paneli, sahne bazlı `motion_prompt` düzenleyici, dinamik yerel `.onnx` ses tarama ve seri/iş silme eklendi.
