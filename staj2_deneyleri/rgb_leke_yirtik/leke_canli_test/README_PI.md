# Raspberry Pi canli leke dogrulamasi

Bu paket, egitimde kullanilmamis yeni RGB goruntulerinde `NORMAL/LEKE`
tahmini yapar. Her cekimin gercek etiketi, model tahmini, olasiligi ve dogru
olup olmadigi CSV dosyasina kaydedilir. Lazer kullanilmaz.

Onerilen asgari test:

- sari/acik mat: 3 normal + 3 leke
- siyah/koyu mat: 3 normal + 3 leke
- desenli: 3 normal + 3 leke
- parlak/saten: 3 normal + 3 leke

Toplam 24 yeni goruntu, ilk saha dogrulamasi icin yeterlidir. Lekeyi ayni
noktada tutmayin; her cekimde bir miktar kaydirin veya dondurun. Eğitimde
kullanilan fotograflari yeniden test etmeyin.
