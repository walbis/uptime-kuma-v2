# OpenShift Cluster Monitor Creator

Bu proje, CSV dosyasından OpenShift cluster bilgilerini okuyarak Uptime Kuma'ya otomatik monitor ekleyen bir Python uygulamasıdır.

## 🎯 Özellikler

Her OpenShift cluster için **4 adet monitor** oluşturur:

1. **API-LB**: `https://api.<clusterName>.<domain>:22623/healthz`
2. **API-vIP**: `https://api.<apiVip>.<domain>:22623/healthz`
3. **APPS-LB**: `https://console-openshift-console.apps.<clusterName>.<domain>:1936/healthz/ready`
4. **APPS-vIP**: `https://<appsVip>.<domain>:1936/healthz/ready`

## 📁 Proje Yapısı

```
project-01/
├── csv/
│   └── ocp.csv              # OpenShift cluster bilgileri
├── config.py                # Konfigürasyon ayarları
├── ocp_monitor_creator.py   # Ana uygulama
├── requirements.txt         # Python dependencies
├── README.md               # Bu dosya
└── ocp_monitor.log         # Log dosyası (otomatik oluşur)
```

## 🔧 Kurulum

### 1. Dependencies Kurulumu
```bash
pip install -r requirements.txt
```

### 2. Konfigürasyon
`config.py` dosyasını düzenleyin:

```python
# Uptime Kuma Bağlantı Ayarları
UPTIME_KUMA_URL = "https://your-uptime-kuma.com"  # Kendi URL'inizi yazın
USERNAME = "admin"         # Kullanıcı adınız
PASSWORD = "password"      # Şifreniz
```

### 3. CSV Dosyası
`csv/ocp.csv` dosyasının formatı:
```csv
clusterName;domain;appsVip;apiVip;tag:env;group;bastionIp;odfMax
berkay;hometest.office.local;10.10.1.10;10.10.1.11;test;Test Openshift Clusters;10.10.1.12;75
sevda;homeprod.ofprod.local;10.11.1.1;10.11.1.2;prod;Prod Openshift Clusters;10.11.1.3;none
```

## 🚀 Kullanım

### Tüm Monitörleri Oluştur
```bash
python ocp_monitor_creator.py
```

### Çıktı Örneği
```
============================================================
🚀 OpenShift Cluster Monitor Creator
============================================================
2024-01-15 10:30:15 - INFO - Connecting to Uptime Kuma: https://your-kuma.com
2024-01-15 10:30:16 - INFO - ✅ Successfully connected to Uptime Kuma
2024-01-15 10:30:16 - INFO - ✅ Successfully read 2 clusters from CSV
2024-01-15 10:30:16 - INFO - 🔄 Processing cluster 1/2: berkay
2024-01-15 10:30:17 - INFO - 📁 Created new group: berkay (ID: 15)
2024-01-15 10:30:18 - INFO - ✅ Created monitor: berkay API-LB (ID: 16)
2024-01-15 10:30:19 - INFO - ✅ Created monitor: berkay API-vIP (ID: 17)
2024-01-15 10:30:20 - INFO - ✅ Created monitor: berkay APPS-LB (ID: 18)
2024-01-15 10:30:21 - INFO - ✅ Created monitor: berkay APPS-vIP (ID: 19)
2024-01-15 10:30:21 - INFO - ✅ Cluster berkay: All monitors created successfully
...
============================================================
📊 FINAL REPORT
============================================================
Total clusters processed: 2
Successful clusters: 2
Failed clusters: 0
Total monitors created: 8/8
Success rate: 100.0%
🎉 All monitors created successfully!
```

## ⚙️ Monitor Özellikleri

Tüm monitörler şu özelliklerle oluşturulur:

| Özellik | Değer |
|----------|-------|
| **Monitor Type** | HTTP(s) |
| **Heartbeat Interval** | 60 saniye |
| **Retries** | 2 |
| **Heartbeat Retry Interval** | 60 saniye |
| **Request Timeout** | 48 saniye |
| **Resend Notification** | 0 (disabled) |
| **Certificate Expiry Notification** | ✅ Yes |
| **Ignore TLS/SSL errors** | ✅ Yes |
| **Add cachebuster parameter** | ❌ No |
| **Upside Down Mode** | ❌ No |
| **Max Redirects** | 10 |
| **Accepted Status Codes** | 200 |
| **IP Family** | Auto Select |
| **Monitor Group** | `<clusterName>` |

## 📊 CSV Formatı Detayları

| Sütun | Açıklama | Örnek |
|-------|----------|-------|
| `clusterName` | OpenShift cluster adı | `berkay` |
| `domain` | Cluster domain'i | `hometest.office.local` |
| `appsVip` | Apps VIP adresi | `10.10.1.10` |
| `apiVip` | API VIP adresi | `10.10.1.11` |
| `tag:env` | Environment tag'i | `test` |
| `group` | Grup açıklaması | `Test Openshift Clusters` |
| `bastionIp` | Bastion IP adresi | `10.10.1.12` |
| `odfMax` | ODF maksimum değeri | `75` |

## 🔧 Konfigürasyon Seçenekleri

### Monitor Varsayılan Ayarları
`config.py` dosyasında tüm monitor ayarlarını değiştirebilirsiniz:

```python
MONITOR_DEFAULTS = {
    "interval": 60,                    # Heartbeat interval
    "maxretries": 2,                   # Retry sayısı
    "timeout": 48,                     # Timeout süresi
    "expiryNotification": True,        # SSL sertifika uyarısı
    "ignoreTls": True,                 # SSL hatalarını yoksay
    "accepted_statuscodes": ["200"]    # Kabul edilen status kodları
}
```

### Log Ayarları
```python
ENABLE_LOGGING = True     # Log'ları etkinleştir
LOG_LEVEL = "INFO"       # Log seviyesi: DEBUG, INFO, WARNING, ERROR
```

## 📝 Log Dosyası

Uygulama `ocp_monitor.log` dosyasına detaylı loglar yazar:

```
2024-01-15 10:30:15 - INFO - 🚀 Starting OpenShift Monitor Creation Process
2024-01-15 10:30:15 - INFO - Connecting to Uptime Kuma: https://your-kuma.com
2024-01-15 10:30:16 - INFO - ✅ Successfully connected to Uptime Kuma
2024-01-15 10:30:16 - INFO - CSV headers: ['clusterName', 'domain', 'appsVip', 'apiVip', 'tag:env', 'group', 'bastionIp', 'odfMax']
2024-01-15 10:30:16 - DEBUG - Parsed cluster: berkay
2024-01-15 10:30:16 - DEBUG - Parsed cluster: sevda
2024-01-15 10:30:16 - INFO - ✅ Successfully read 2 clusters from CSV
```

## 🚨 Hata Durumları

### Yaygın Hatalar ve Çözümleri

1. **Bağlantı Hatası**
   ```
   ❌ Failed to connect to Uptime Kuma: Connection refused
   ```
   **Çözüm**: `config.py`'de URL, kullanıcı adı ve şifre kontrol edin.

2. **CSV Format Hatası**
   ```
   ❌ CSV file not found: csv/ocp.csv
   ```
   **Çözüm**: CSV dosyasının doğru yerde olduğunu kontrol edin.

3. **Grup Oluşturma Hatası**
   ```
   ❌ Failed to create group for berkay: Monitor name already exists
   ```
   **Çözüm**: Aynı isimde grup zaten mevcut, script otomatik olarak mevcut grubu kullanır.

## 🔄 Tekrar Çalıştırma

Script güvenle tekrar çalıştırılabilir:
- Mevcut grupları tekrar oluşturmaz
- Aynı isimde monitor varsa hata verir (bu normal davranış)

## 🎯 Gelişmiş Özellikler

### Sadece Belirli Cluster'ı İşle
```python
# ocp_monitor_creator.py'yi değiştirerek
clusters = [cluster for cluster in clusters if cluster['clusterName'] == 'berkay']
```

### Farklı CSV Formatı
`config.py`'de CSV ayıracısını değiştirin:
```python
CSV_SEPARATOR = ","  # Virgül kullanmak için
```

## 📞 Destek

- Log dosyalarını kontrol edin: `ocp_monitor.log`
- Debug mode için: `LOG_LEVEL = "DEBUG"`
- Script'i adım adım çalıştırmak için kod içerisinde breakpoint'ler ekleyin

## 🏆 Başarı Kriterleri

✅ **Başarılı çalışma göstergeleri:**
- CSV'den tüm cluster'lar okundu
- Her cluster için grup oluşturuldu
- Her cluster için 4 monitor oluşturuldu
- Success rate %100

Script tamamlandığında Uptime Kuma arayüzünde cluster gruplarını ve monitörlerini görebileceksiniz!