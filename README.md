# Kumaş Kusur Tespit Sistemi

Bu proje, staj çalışmam kapsamında kumaş üzerindeki leke, yırtık ve yüzey
kabarıklıklarını kamera görüntüsüyle tespit etmek için geliştirdiğim bir
prototiptir.

Sistem ilk olarak Raspberry Pi, kamera ve çizgi lazer ile çalışacak şekilde
tasarlandı. Raspberry Pi arızalandığı için geliştirme ve denemeler şimdilik
bilgisayarda, OpenCV'nin gördüğü bir kamera üzerinden devam ediyor. Son hedef;
kamera, aydınlatma ve lazerin sabit olduğu düzeneği tekrar Raspberry Pi üzerine
taşımaktır.

## Sistem nasıl çalışıyor?

Program iki ayrı kontrol yapıyor:

1. **RGB kontrolü:** Lazer kapalıyken leke ve yırtık modelleri çalışır.
2. **Lazer kontrolü:** Lazer kapalı ve açık iki görüntü karşılaştırılarak yüzeyde
   kabarıklık olup olmadığı hesaplanır.

Yırtık kontrolünde önce YOLO modeli şüpheli bölgeyi bulur. Bulunan bölge gerektiğinde
ikinci bir sınıflandırma modeliyle kontrol edilir. Yırtık bölgesi leke hesabından
çıkarıldığı için aynı yırtığın ayrıca leke sayılması azaltılır. Bir kumaşta birden
fazla kusur bulunursa sonuçlar `LEKE + YIRTIK + KABARIKLIK` biçiminde birlikte
gösterilebilir.

## Güncel durum

- Leke ve yırtık tespiti canlı kamerada birlikte çalışıyor.
- Açık renkli kumaşlardaki silik lekeler için ek görüntü kontrolü bulunuyor.
- Kabarıklık ölçümü arayüzdeki iki fotoğraflı lazer adımıyla yapılıyor.
- Yeni bir kusur bulunduğunda bilgisayardan kısa sesli uyarı verilebiliyor.
- Model ve lazer hesapları arka planda, kamera önizlemesi arayüz döngüsünde çalışır.
- Kabarıklık bölümü prototip aşamasında. Lazer parlaklığı, kumaş gölgesi ve kamera
  açısı sonucu doğrudan etkileyebiliyor.

## Kullanılması planlanan donanımlar

- Raspberry Pi
- Raspberry Pi kamera modülü veya USB kamera
- Çizgi lazer
- Sabit ve dağınık aydınlatma
- Kumaşı düz tutan bir yüzey veya taşıma düzeneği

## Kurulum

Python 3.11 veya 3.12 ile sanal ortam oluşturun:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Model ağırlıkları boyutları nedeniyle Git deposuna eklenmez. Uygulama için gereken
dosya adları [models/README.md](models/README.md) içinde listelenmiştir.

## Çalıştırma

```powershell
.\.venv\Scripts\Activate.ps1
python app.py
```

### RGB testi

1. Lazeri kapatın.
2. **Canlı Testi Başlat** düğmesine basın.
3. Leke ve yırtık sonuçlarının birkaç kontrol sonunda sabitlenmesini bekleyin.

Program kamera girişlerini sırayla dener. Seçilen kamera kaynağı ve görüntü boyutu
ekranın üst bölümünde gösterilir.

Üst bölümdeki **Ses Açık / Ses Kapalı** düğmesiyle kusur uyarısı kontrol edilebilir.
Aynı kusur ekranda kaldığı sürece ses sürekli tekrarlanmaz.

### Kabarıklık testi

1. Kumaş ve kamera sabitken, lazer kapalı durumda **Lazer Kapalı Fotoğrafı Al**
   düğmesine basın.
2. Kumaşı oynatmadan lazeri açın ve kameranın ışığa uyum sağlaması için yaklaşık
   bir saniye bekleyin.
3. **Lazer Açık Fotoğrafı Al** düğmesine basın.
4. Sonucu gördükten sonra lazeri kapatın ve **RGB Testine Dön** düğmesine basın.

Düğmeye basıldığı anda son üç kamera karesinin ortanca görüntüsü kullanılır. Bu
yöntem küçük titreşimlerin ve anlık pozlama değişimlerinin etkisini azaltır. Lazerin
ortası beyaza dönecek kadar parlaksa kamera kırmızı renk bilgisini kaybeder. Program
bu bölgeyi parlaklık artışıyla tamamlar; yine de lazer gücünü veya pozlamayı
azaltmak daha temiz sonuç verir.

### Düz kumaş referansı (önerilir)

Kumaşın kendi kavisi veya telefon lensinin bükmesi düz kumaşta da sapma
oluşturabilir. Bunu ölçümden çıkarmak için:

1. Kamera ve lazer sabitken düz bir kumaşta yukarıdaki iki fotoğraflı ölçümü yapın.
2. Sonuç çıkınca **Düz Referans Yap** düğmesine basın.
3. Sonraki ölçümlerde bu çizgi çıkarılır ve sonuç kartında "düz referansla" yazar.

Kamera veya lazer oynarsa **Referansı Sil** ile referansı silip yeniden alın.
Kamera yeniden başlatıldığında referans otomatik olarak silinir. Referanslı
ölçümde kullanılan 5 px sınırı yapay görüntülerle seçilmiştir; gerçek düzenekte
düz ve kabarık kumaşla denenip `src/config.py` içinde ayarlanmalıdır.

## Proje yapısı

```text
app.py                    Canlı test akışı, RGB/lazer geçişleri ve ses uyarısı
src/ui.py                 Ekran yerleşimi, düğmeler, kartlar ve önizleme
src/camera.py             Kamera kaynağı seçimi ve kare geçerlilik kontrolü
src/config.py             Kamera, model ve karar ayarları
src/defect_detection.py   Leke ve yırtık tespiti
src/laser_detection.py    Lazer çizgisi ve kabarıklık hesabı
tests/                    Temel davranış kontrolleri
tools/                    Veri toplama, eğitim ve inceleme araçları
staj1_deneyleri/           Bağımsız Staj-1 kamera ve lazer deney araçları
staj2_deneyleri/           Staj-2 eşik, Random Forest ve SVM karşılaştırması
  wp8_raspberry_pi/        Raspberry Pi canlı tahmin, yeniden eğitim, optik doğrulama, R3
  wp9_birlesik_arayuz/     Raspberry Pi dokunmatik birleşik arayüz ve R4 kabarıklık modülü
  rgb_leke_yirtik/         RGB leke canlı testi, parçalı yırtık tarama ve eğitim betikleri
KOD_REHBERI.md            Staj günü → dosya → satır aralığı eşlemesi
models/                   Uygulamada kullanılan model ağırlıkları
data/                     Toplanan ve etiketlenen görüntüler
archive/                  Eski deneyler, eğitim çıktıları ve staj belgeleri
```

`data/`, `archive/`, model ağırlıkları, eğitim çıktıları ve sanal ortam `.gitignore`
ile GitHub deposunun dışında tutulur. Böylece depoda yalnızca projeyi anlamak ve
çalıştırmak için gereken kodlar bulunur.

Yerel staj raporları ve görselleri `archive/staj_belgeleri/docs/`, hazırlanmış
tablo çıktıları `archive/staj_belgeleri/outputs/` altında korunur. Bu belgeler
uygulamanın çalışması için gerekli değildir ve yerel arşiv GitHub'a gönderilmez.
Geçici `tmp/`, `outputs/` ve rapor çıktılarının bulunduğu `output/` klasörleri de
Git dışında tutulur. Güncel düzenlenmiş rapor `output/documents/` altındadır.

26.09.2026 temizliği öncesindeki kodlar ve artık kullanılmayan eski araçlar
`archive/temizlik_oncesi_20260926.zip` içinde saklanır. Eski `tools_legacy/`
klasörü kaldırılmıştır; veri kümeleri, eğitim geçmişi ve staj belgeleri korunur.

Ekran tasarımını değiştirmek için `src/ui.py`, analiz eşiklerini değiştirmek için
`src/config.py` dosyasına bakabilirsiniz. Program yine `python app.py` ile açılır.
Değişkenler basit İngilizce adlar kullanır (`camera`, `last_frame`, `stain_score`
gibi); arayüz yazıları ve kod açıklamaları Türkçedir.

## Yardımcı araçlar

Staj-1 kamera kalibrasyonu, pozlama taraması ve yerel yükselti deneyleri
[staj1_deneyleri/README.md](staj1_deneyleri/README.md) içinde açıklanır.
Bu araçlar arşiv kaynaklarından uyarlanmıştır; canlı uygulama bunları çağırmaz.
Staj-2'deki eşik yöntemi, Random Forest ve SVM karşılaştırması
[staj2_deneyleri/README.md](staj2_deneyleri/README.md) içinde açıklanır.
Raspberry Pi'de çalışan canlı sistem ve birleşik arayüz betikleri
`staj2_deneyleri/wp8_raspberry_pi/` ve `staj2_deneyleri/wp9_birlesik_arayuz/`
altında arşivlenmiştir. Defterdeki her günün hangi dosyanın hangi satırlarında
olduğu [KOD_REHBERI.md](KOD_REHBERI.md) içinde listelenir.

| Komut | Amaç |
| --- | --- |
| `python tools/collect_data.py` | Kameradan yeni veri toplar. |
| `python tools/show_labels.py` | YOLO etiket kutularını görüntüler. |
| `python tools/test_images.py` | Kayıtlı görüntülerde leke ve yırtık sonucunu kontrol eder. |
| `python tools/test_tear_model.py` | Yırtık modelini etiketli veriyle değerlendirir. |
| `python tools/train_tear_model.py` | Yeni bir yırtık model adayı eğitir. |

Eğitim aracı yeni modeli doğrudan uygulamaya bağlamaz. Sonuçlar kontrol edildikten
sonra kullanılacak model elle seçilir.

## Kontrolleri çalıştırma

```powershell
python tests/test_defects.py
python tests/test_laser.py
python tests/test_app.py
python -m unittest discover -s tests -v
```

Bu testler kamera açmadan temel leke, yırtık ve iki fotoğraflı lazer hesabını kontrol eder.
Uygulama testi sahte ekran bileşenleriyle RGB/lazer geçişlerini, eski sonuçların
yok sayılmasını, önizleme dönüşünü ve ses tekrarını denetler. Gerçek kamera ve
ekran görünümü için ayrıca kısa bir canlı test yapılmalıdır.

## Bilinen sınırlamalar

- Sonuçlar kamera yüksekliği, ışık, kumaşın duruşu ve çekim açısına bağlıdır.
- Parlak ve çok kırışık kumaşlar hem RGB hem lazer kontrolünü zorlaştırabilir.
- Lazer ölçümünde kapalı ve açık fotoğraf arasında kumaşın oynatılmaması gerekir.
- Raspberry Pi üzerinde ses kullanılacaksa ayrıca hoparlör veya buzzer bağlanmalıdır.
- Endüstriyel kullanım öncesinde daha fazla kumaşla uzun süreli test yapılmalıdır.

Bu çalışma eğitim amaçlı bir staj projesidir; henüz endüstriyel ölçüm cihazı olarak
değerlendirilmemelidir.
