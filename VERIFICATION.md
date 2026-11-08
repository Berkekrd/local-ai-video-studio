# Gerçek doğrulama durumu — 3 Kasım 2026

Bu belge çalıştırılmış kontrolleri, henüz çalıştırılamayanlardan ayırır.

## Güncel teslim sonucu

**Çalışıyor:** WSL 2, Docker Desktop Linux motoru ve dört Compose servisi (`web`, `studio`, `ollama`, `comfyui`). Yerel arayüz: http://127.0.0.1:7860. Windows yeniden başlatma ve ses modeli engelleri giderildi.

| Kontrol | Gerçek sonuç |
|---|---|
| GPU geçişi | Resmî NVIDIA konteynerinde RTX 4050 Laptop / 6141 MiB; çıkış 0. |
| CUDA hesabı | PyTorch 2.5.1+cu124 CUDA tensor toplamı 64.0; LOW_VRAM etkin. |
| Senaryo modeli | Qwen3 4B Q4_K_M, 2.5 GB; Ollama `100% CPU`, GPU DeviceRequests null. Düşünme kapalı; tek worker. |
| Görsel modeli | DreamShaper 8, 2,132,625,894 bayt; yayıncı SHA256 doğrulandı. Varsayılan 432×768, batch 1, 20 Euler adımı. |
| Türkçe ses | Ilkiz Piper, yayıncı MIT kartı ve SHA256 doğrulandı. Gerçek WAV üretildi; sessiz değil. |
| İçerik kontrolü | İki ayrı şablon; çocuk için onaylı doğa bilgisi ve öğrenme sorusu; riskli tadım taslağı gerçek API çağrısında HTTP 422 ile engellendi. Yerel model denetimi ve kullanıcı incelemesi birlikte kullanılır. |
| Çocuk tam bölüm | `outputs/65f28f7295c54918b2ebbbbe38a96c44/final.mp4` — 14.880 s, 2,861,593 bayt, 1080×1920, H.264/AAC, 5 SRT dilimi. |
| Gizem tam bölüm | `outputs/72d1b59d47734ea098cde4f0449fc0d9/final.mp4` — 15.726 s, 2,989,565 bayt, 1080×1920, H.264/AAC, 5 SRT dilimi. |
| Medya bütünlüğü | İki son MP4'ün tamamı FFmpeg ile yeniden decode edildi, ikisi de çıkış 0. FFprobe JSON kayıtları bölüm klasörlerinde. |
| Dikey altyazı | Türkçe karakterler görüntüden kontrol edildi; DejaVu Sans, ASS font boyutu 14, alt boşluk 35. Video karesi `preview.png` içinde. |
| Zorunlu dosyalar | Her son bölümde `final.mp4`, `script.md`, `scenes.json`, `prompts.md`, `captions.srt`, `voice.wav`, `settings.json` mevcut ve boş değil. Görseller ve iş akışı JSON'ları da saklandı. |
| Tarayıcı/video erişimi | Arayüz HTTP 200; MP4 Range isteği HTTP 206 ve video/mp4. Yalnızca 127.0.0.1:7860 yayımlanır. |
| Oynatıcı | Durum sorgusunun video elementini her 2.5 saniyede yeniden oluşturması düzeltildi. Gerçek tarayıcıda aynı video elementi korunuyor; readyState 4, süre 14.88, video boyutu 1080×1920. Çalışan önizleme ekranı `.setup/studio-preview.jpg` içinde. |
| Yeniden başlatma betiği | `scripts/start.ps1` indirme bayrağı olmadan gerçek ortamda çalıştırıldı ve çıkış 0 verdi. Normal başlangıç `--no-build --pull never` kullanır; imaj kurma/model indirme yalnızca açık kurulum adımıdır. |
| Kaynak kontrolleri | 6 çekirdek/API testi geçti; Python derleme ve offline Compose config kontrolü geçti. Modeller, medya, `.env`, kurulum günlükleri Git dışında. |
| Disk | Son ölçüm: C: 591,275,712,512 bayt, D: 498,520,301,568 bayt boş. Temiz kurulum için model+imaj+önbellek bütçesi en az 50 GiB olarak güncellendi. |

Görsel kimlik/benek sayısı tam garanti edilmez; Türkçe taslaklar düzenleme isteyebilir. Bu nedenle senaryo ve görüntü incelemesi gereklidir. OOM geri dönüşünü zorlamak için belleği kasıtlı olarak tüketmedik; normal üretimde çözünürlük düşürme gerekmemiştir. Eski başarısız ve ara kurulum denemeleri silinmedi; aşağıdaki kayıtlar geçmiş durumu anlatır.

## Kurulum geçmişi

### İkinci yeniden başlatma sonrasındaki ara kayıtlar

- Windows 22:12:52'de yeniden başladı. `hns`, `vmcompute`, `WslService` çalışıyor; WSL 2 `docker-desktop` dağıtımı ve Docker Linux motoru 29.9.2 çalışıyor.
- Stüdyo konteyneri ve Nginx yerel geçidi çalıştırıldı. Windows üzerinden `http://127.0.0.1:7860/` HTTP 200 döndürdü. Studio üretim servisi iç ağda kalıyor; yalnızca web geçidi localhost portu açıyor.
- İlker Aktuna'nın yayımladığı Türkçe Ilkiz Piper modeli, yayıncı kartındaki MIT lisansı kontrol edilerek indirildi. 63,516,174 bayt ONNX dosyasının SHA256 değeri yayıncı kaydıyla eşleşti. Kaynak ve kart `models/voices/` içinde. Eğitim verisi/temel model kartta belirtilmiyor.
- Gerçek Piper TTS testi Docker'ın internet çıkışı olmayan iç ağında geçti: `outputs/tts-smoke/voice.wav`, 22050 Hz, 6.3739 saniye, RMS 5422.21, sessiz değil.
- GPU geçişi gerçek Docker konteynerinde doğrulandı: `docker run --rm --gpus all --network none nvidia/cuda:12.4.1-base-ubuntu22.04 nvidia-smi` çıkışı 0, RTX 4050 Laptop / 6141 MiB. Kayıt: `data/gpu-nvidia-smoke.txt`.
- PyTorch/ComfyUI imajı ve Ollama kurulumu sürüyor. CUDA tensor hesabı ve gerçek AI görsel/MP4 henüz bu bölümde başarılı sayılmıyor.

### Tamamlanan gerçek GPU/medya doğrulamaları

ComfyUI kuruldu: PyTorch 2.5.1+cu124, cihaz RTX 4050, LOW_VRAM, Docker belleği yaklaşık 15.8 GB. CUDA üzerinde 64 elemanlı ones tensorü oluşturuldu; toplam 64.0 çıktı. Teslim edilen `scripts/verify.ps1` gerçek ortamda çıkış kodu 0 ile tamamlandı.

`outputs/smoke-831cb93eb3/` altında gerçek ComfyUI görseli (256×448, 8 adım), Türkçe Piper WAV ve final.mp4 üretildi. MP4 H.264/AAC, 1080×1920, 25 fps, 5.72 saniye; 253,670 bayt. FFprobe doğrulamasına ek olarak MP4'ün tamamı FFmpeg ile tekrar decode edildi, çıkış 0. Bu **sentetik test kalıbı değil**, yerel AI görsel + yerel Türkçe TTS akışıdır.

İlk Qwen2.5 1.5B senaryo testinde yarım JSON; şema eklendikten sonra Türkçe metin/denetim kalitesi sorunu görüldü. Hatalı işler `outputs/` içinde korundu. Senaryo üretimine sahne/adet/metin sınırı olan JSON şeması eklendi; denetim ayrı system/user mesajlarına taşındı. Varsayılan model, yayıncısı Apache-2.0 lisansı bildiren Qwen3 4B Q4_K_M olarak değiştirildi; GPU verilmez ve düşünme modu kapalıdır. Yeni modelin indirmesi ve tam bölüm testi sürüyor.

Aşağıdaki önceki incelemeler geçmiş durumu kaydeder; yeniden başlatma ve ses engeli yukarıdaki adımlarla giderildi.

## Yeniden başlatma sonrası inceleme (22:03–22:10)

Windows LastBootUpTime 22:03:27 olarak doğrulandı. Yönetici sorgusunda VirtualMachinePlatform ve Microsoft-Windows-Subsystem-Linux `Enabled`; buna karşın WSL sanallaştırma önkoşul hatası veriyor. `vmcompute` ve `hns` servis sorguları 1060 (servis kurulu değil) döndürüyor. HypervisorPresent True olduğundan yalnızca WMI CPU bayraklarından BIOS'un kapalı olduğu sonucu çıkarılmadı.

Her iki özellik resmî Enable-WindowsOptionalFeature aracıyla `-All -NoRestart` kullanılarak yeniden etkinleştirildi; **ikisi de RestartNeeded: True** döndürdü. Docker Desktop'ın veri silmeden yeniden başlatılması 40 saniye sınırında zaman aşımına uğradı. Windows bileşen deposu ScanHealth taraması başlatıldı. Ayrıntılar `.setup/feature-repair.txt`, `.setup/component-scan-result.txt`, `.setup/component-scan.log` içinde. Bilgisayar otomatik yeniden başlatılmadı. Konteyner GPU testi hâlâ geçmedi.

ScanHealth taraması tamamlandı: bileşen deposu bozulması bulunmadı, işlem başarıyla bitti. Bu nedenle RestoreHealth veya Windows yeniden kurulumu uygulanmadı. Bir sonraki gerekli adım, özellik etkinleştirme işlemlerinin istediği Windows yeniden başlatmasıdır.

| Kontrol | Sonuç |
|---|---|
| Klasör talimatları | Başlangıçta yalnızca `.git` ve mevcut MIT `LICENSE` vardı; mevcut kullanıcı dosyası değiştirilmedi. |
| Windows | 25H2 build 26200, Home; 32 GB RAM. |
| Windows GPU | `nvidia-smi`: RTX 4050 Laptop, 6141 MiB, sürücü 617.42. Bu **konteyner GPU testi değildir**. |
| Disk | Başlangıç: D: 509,640,220,672 bayt; C: 626,310,049,792 bayt boş. İndirmeden önce yeniden denetlendi. |
| WSL kurulum | Resmî 3.0.3 x64 MSI Microsoft Authenticode imzası Valid. İlk kurulum 1603/1925 (yönetici yetkisi) ile durdu. UAC sonrası kurulum çıkışı 0. `wsl --version` 3.0.3.0 doğrulandı. |
| Windows VM bileşeni | DISM günlüğü `VirtualMachinePlatform` installed ve `Reboot required=yes` diyor. Otomatik yeniden başlatma yapılmadı. |
| Docker Desktop | Resmî Docker imzası Valid yükleyici kuruldu; UI 4.98.0, CLI 29.9.2. Motor “Virtual Machine Platform is not enabled” ekranında; Windows yeniden başlatma gerekli. Sözleşme kabul bayrağı kullanılmadı; hesaba giriş yapılmadı. |
| Compose | `docker compose config --quiet` ve offline override ile config kontrolü geçti. İmaj build/runtime doğrulaması henüz yapılmadı. |
| Görsel modeli | SD 1.5 EMA-only safetensors, 4,265,146,304 bayt yerel diske indirildi ve dosyanın SHA256 değeri resmî yayıncı değeriyle karşılaştırılarak doğrulandı: `6ce0161689b3853acaa03779ec93eafe75a02f4ced659bee03f50797806fa2fa`. İndirme kaydı modelin yanında. |
| Python | Mevcut Python 3.14.3 korundu; proje `.venv` içine UI/test bağımlılıkları kuruldu. Konteyner Python sürümü 3.11. |
| Çekirdek/API testleri | 6 test geçti: altyazı ses süresi kapsamı, JSON doğrulama, düşük VRAM graph, yaş/indirme yolu sınırı, inceleme zorunluluğu/çift üretim engeli, yarım işin yeniden başlatma durumu. |
| Arayüz | Uvicorn 127.0.0.1:7860 üzerinde başlatıldı; gerçek tarayıcıda başlık, iki seri, yaş, süre ve iş listesi görüldü. Bu yalnızca host arayüz önizlemesidir. |
| İşlemci | CIM: Intel Core i7-14700HX; hypervisor present. |
| FFmpeg | `outputs/ffmpeg-smoke/test-pattern.mp4`: sentetik 3 saniye 1080×1920 H.264/AAC; tamamı tekrar decode edildi, çıkış kodu 0. **AI görseli veya Türkçe TTS değildir.** |
| Türkçe Piper | Ticari izinli güncel resmî model doğrulanamadı; DFKI NC, diğer iki resmî ses katkı sahiplerince kaldırılmış. Ses indirilmedi, sahte TTS testi yapılmadı. |
| Konteyner CUDA | **Engelli: yeniden başlatma sonrası Docker motoru gerekli.** |
| Gerçek AI görsel + ses + MP4 | **Henüz geçmedi:** Docker motoru ve ticari izinli Türkçe Piper modeli gerekli. |

Kurulum günlükleri `.setup/wsl-install.log`, `.setup/wsl-admin.log`, `.setup/virtualization.log` içinde; bunlar Git'e girmez. Model indirme sonucu yerel `.download.json` kaydına yazılır. İndirme tamamlanmadan `.part` dosyası kullanılmaz.

Yeniden başlatma sonrası `README.md` içindeki ilk çalıştırma adımlarını ve `scripts/verify.ps1` gerçek testini tamamlayın. Ticari izinli ses olmadan bu depo uçtan uca hazır değildir.

## 7 Kasım 2026 — Atölye güncellemesi

- Hazır seriler yeni iş ekranından kaldırıldı. Kalıcı kullanıcı serileri, seri düzenleme ve iş başına seri ayarı kopyası eklendi.
- JSON editörü yerine başlık, görsel tarz ve sahne kartları; sahne ekleme/kaldırma eklendi.
- Bağımsız videolarda eski hook/kapanış sorusu zorunluluğu kaldırıldı; kullanıcı başlığı korunuyor.
- Üretim günlüğü, geçen süre, sahne önizlemeleri ve son işi sayfa yenilemede geri açma doğrulandı.
- 11 unittest geçti. Seri kalıcılığı, ayar kopyası, başlık koruma, önizleme erişimi, bulut onayı ve anahtar gizliliği kapsandı.
- Gerçek UI → Ollama → ComfyUI GPU → Piper → FFmpeg üretimi tamamlandı. İş: `8045f60d0b6d406b860a4281cb194ac1`, başlık: Doğum Günü Kutlaması. İki sahne, Türkçe ses ve altyazılı MP4. Hedef 15 saniye; anlatım uzunluğu nedeniyle yaklaşık 9 saniye çıktı. Video ve sahneler tarayıcıda görüldü.
- Ekran kartı RTX 4050 Laptop, 6141 MiB. Üretim sırasında 3057 MiB kullanımı gözlendi.
- Hugging Face/fal.ai video adaptörü eklendi; HF_TOKEN bulunmadığından gerçek bulut üretimi denenmedi. Adaptör mock testleri gerçek sağlayıcı doğrulaması değildir.
- Yerel yöntem hâlâ AI görsellerine kamera hareketi uygular; yerel video diffusion modeli kurulmadı. Bulut yöntemi isteğe bağlıdır; varsayılan Docker ağı çevrimdışı kalır.

### ComfyUI süre aşımı düzeltmesi

16 otomatik test geçti: 900 saniyeden uzun bekleme simülasyonu, boş önbellek çıktısının yeniden kaydı, gerçek hata, tekrar boş çıktı, iş tekrarının tekilleştirilmesi ve günlük indirme dahil.
Gerçek süre aşımı yaşayan `43665ae3b53844959c61e47656216d9a` işi aynı onaylı planla yeniden çalıştırıldı. Üç sahne önbellekten güvenle kaydedildi; Piper/FFmpeg tamamlandı ve iş `done` oldu. Gerçek WebSocket SaveImage ve execution_cached/execution_success olayları production.log içinde doğrulandı. 15 dakikadan uzun gerçek yük testi yapılmadı; uzun süre davranışı sanal saatle test edildi.

## 8 Kasım 2026 doğrulaması

26 test geçti. Yeni testler: dört çok dilli anlatıcının API tarafından kabulü; Reel indirmede dosya boyutu/süre/toplam işlem süresi filtresi bulunmaması ve ayrı video/ses seçimi; 300 saniyelik referansın mock analizden geçmesi.
Andrew, Ava, Brian ve Emma ile gerçek Türkçe MP3 dosyaları üretildi (outputs/voice-auditions). Ava ayrıca /api/voice-preview üzerinden başarıyla WAV üretti (25e9d8e4d97f4213b373fc2f4dac8284). Bu kontroller sentezin çalışmasını doğrular, öznel ses kalitesini garanti etmez.
Kullanıcının Debaytloga1 Reel'i gerçek Instagram indirmesiyle 6.246.145 bayt MP4 olarak alındı. İndirilen referans: outputs/assistant/253ea3d6a0a2425aa353a57e3c78b75f/source.mp4. URL için hesap çerezleri kullanılmadı.
Referans analizi 3/3 kare ve Türkçe özetle tamamlandı. Özet için kurulu qwen2.5:1.5b kullanıldı (SUMMARY_MODEL ile değiştirilebilir). Görsel yorumlar küçük modelin tahminleridir; videonun sesini veya hareketini analiz ettiği anlamına gelmez.
