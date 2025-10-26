# OpenShift Monitor Creator - Kullanım Rehberi

## 🚀 Hızlı Başlangıç

### 1. Dependencies Kurulumu
```bash
cd /home/tkkaray/uptime-kuma/project-01
pip3 install -r requirements.txt
```

### 2. Konfigürasyon
`config.py` dosyasını düzenleyin - sadece bu 3 satırı değiştirin:

```python
UPTIME_KUMA_URL = "https://your-uptime-kuma.com"  # Kendi Uptime Kuma URL'inizi yazın
USERNAME = "admin"                                # Kullanıcı adınız  
PASSWORD = "password"                             # Şifreniz
```

### 3. Test Çalıştırma
```bash
# CSV dosyasını test et
python3 test_csv.py

# Uptime Kuma bağlantısını test et (config.py düzenledikten sonra)
python3 test_connection.py

# Tüm testleri çalıştır
python3 run_tests.py
```

### 4. Monitörleri Oluştur
```bash
# Ana uygulamayı çalıştır
python3 ocp_monitor_creator.py
```

## 📊 Oluşturulacak Monitörler

Mevcut CSV verilerinize göre şu monitörler oluşturulacak:

### 🖥️ Cluster: berkay
**Group**: `berkay`
1. **berkay API-LB**: `https://api.berkay.hometest.office.local:22623/healthz`
2. **berkay API-vIP**: `https://10.10.1.11:22623/healthz`
3. **berkay APPS-LB**: `https://console-openshift-console.apps.berkay.hometest.office.local:1936/healthz/ready`
4. **berkay APPS-vIP**: `https://10.10.1.10:1936/healthz/ready`

### 🖥️ Cluster: sevda  
**Group**: `sevda`
1. **sevda API-LB**: `https://api.sevda.homeprod.ofprod.local:22623/healthz`
2. **sevda API-vIP**: `https://10.11.1.2:22623/healthz`
3. **sevda APPS-LB**: `https://console-openshift-console.apps.sevda.homeprod.ofprod.local:1936/healthz/ready`
4. **sevda APPS-vIP**: `https://10.11.1.1:1936/healthz/ready`

**Toplam**: 2 grup + 8 monitor

## ⚙️ Monitor Ayarları

Tüm monitörler şu ayarlarla oluşturulacak:

| Ayar | Değer |
|------|-------|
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

## 📝 Beklenen Çıktı

```
============================================================
🚀 OpenShift Cluster Monitor Creator
============================================================
2024-01-15 10:30:15 - INFO - 🎯 Starting OpenShift Monitor Creation Process
2024-01-15 10:30:15 - INFO - Connecting to Uptime Kuma: https://your-kuma.com
2024-01-15 10:30:16 - INFO - ✅ Successfully connected to Uptime Kuma
2024-01-15 10:30:16 - INFO - ✅ Successfully read 2 clusters from CSV
2024-01-15 10:30:16 - INFO - 🔄 Processing cluster 1/2: berkay
2024-01-15 10:30:17 - INFO - 📁 Created new group: berkay (ID: 15)
2024-01-15 10:30:18 - INFO - ✅ Created monitor: berkay API-LB (ID: 16) -> https://api.berkay.hometest.office.local:22623/healthz
2024-01-15 10:30:19 - INFO - ✅ Created monitor: berkay API-vIP (ID: 17) -> https://api.10.10.1.11.hometest.office.local:22623/healthz
2024-01-15 10:30:20 - INFO - ✅ Created monitor: berkay APPS-LB (ID: 18) -> https://console-openshift-console.apps.berkay.hometest.office.local:1936/healthz/ready
2024-01-15 10:30:21 - INFO - ✅ Created monitor: berkay APPS-vIP (ID: 19) -> https://10.10.1.10.hometest.office.local:1936/healthz/ready
2024-01-15 10:30:21 - INFO - ✅ Cluster berkay: All monitors created successfully
2024-01-15 10:30:21 - INFO - 🔄 Processing cluster 2/2: sevda
2024-01-15 10:30:22 - INFO - 📁 Created new group: sevda (ID: 20)
2024-01-15 10:30:23 - INFO - ✅ Created monitor: sevda API-LB (ID: 21) -> https://api.sevda.homeprod.ofprod.local:22623/healthz
2024-01-15 10:30:24 - INFO - ✅ Created monitor: sevda API-vIP (ID: 22) -> https://api.10.11.1.2.homeprod.ofprod.local:22623/healthz
2024-01-15 10:30:25 - INFO - ✅ Created monitor: sevda APPS-LB (ID: 23) -> https://console-openshift-console.apps.sevda.homeprod.ofprod.local:1936/healthz/ready
2024-01-15 10:30:26 - INFO - ✅ Created monitor: sevda APPS-vIP (ID: 24) -> https://10.11.1.1.homeprod.ofprod.local:1936/healthz/ready
2024-01-15 10:30:26 - INFO - ✅ Cluster sevda: All monitors created successfully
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

## 🔍 Doğrulama

İşlem tamamlandıktan sonra Uptime Kuma web arayüzünde şunları göreceksiniz:

### Dashboard'da:
- **berkay** grubu altında 4 monitor
- **sevda** grubu altında 4 monitor

### Her monitörün durumu:
- İlk çalıştırmada muhtemelen **DOWN** olacak (endpoint'ler test ortamında olmayabilir)
- Bu normal bir durumdur
- Gerçek OpenShift cluster'larınızda **UP** olacaktır

## 🛠️ Sorun Giderme

### Yaygın Hatalar:

1. **"Connection refused"**
   ```
   ❌ Failed to connect to Uptime Kuma: Connection refused
   ```
   **Çözüm**: `config.py`'de URL'yi kontrol edin

2. **"Authentication failed"**
   ```
   ❌ Failed to connect to Uptime Kuma: Wrong username or password
   ```
   **Çözüm**: Kullanıcı adı ve şifre kontrol edin

3. **"Monitor name already exists"**
   ```
   ❌ Failed to create monitor berkay API-LB: Monitor name already exists
   ```
   **Çözüm**: Bu normal, aynı isimde monitor zaten var

### Debug Mode:
`config.py`'de debug'ı açın:
```python
LOG_LEVEL = "DEBUG"
```

### Log Dosyası:
Detaylı loglar `ocp_monitor.log` dosyasında saklanır.

## 🔄 Tekrar Çalıştırma

Script güvenle tekrar çalıştırılabilir:
- Mevcut grupları algılar ve tekrar oluşturmaz
- Aynı isimde monitor varsa uyarı verir ama devam eder

## 📞 Destek

Sorun yaşarsanız:
1. `python3 run_tests.py` çalıştırın
2. Log dosyasını kontrol edin
3. Debug mode açın
4. Test connection script'ini çalıştırın

## 🎯 Sonuç

Bu script başarıyla çalıştığında:
- ✅ 2 OpenShift cluster grubu oluşturulacak
- ✅ 8 monitor oluşturulacak  
- ✅ Tüm monitörler doğru ayarlarla yapılandırılacak
- ✅ Uptime Kuma'da görüntülenebilir olacak

**Başarılar!** 🚀