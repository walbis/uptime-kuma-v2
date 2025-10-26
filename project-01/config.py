"""
OpenShift Cluster Monitor Configuration
Bu dosya Uptime Kuma API bağlantı bilgilerini içerir
"""

# Uptime Kuma Bağlantı Ayarları
UPTIME_KUMA_URL = "http://localhost:3001"  # Buraya kendi Uptime Kuma URL'inizi yazın
USERNAME = "admin"  # Uptime Kuma kullanıcı adınız
PASSWORD = "SASAasas"  # Uptime Kuma şifreniz

# Monitor Varsayılan Ayarları
MONITOR_DEFAULTS = {
    "interval": 60,           # Heartbeat Interval (saniye)
    "maxretries": 2,          # Retries
    "retryInterval": 60,      # Heartbeat Retry Interval (saniye)
    "timeout": 48,            # Request Timeout (saniye)
    "resendInterval": 0,      # Resend Notification if Down X times (0 = disabled)
    "expiryNotification": True,   # Certificate Expiry Notification
    "ignoreTls": True,        # Ignore TLS/SSL errors
    "upsideDown": False,      # Upside Down Mode
    "maxredirects": 10,       # Max Redirects
    "accepted_statuscodes": ["200"],  # Accepted Status Codes
}

# CSV Dosya Ayarları
CSV_FILE = "csv/ocp.csv"
JSON_QUERY_CSV_FILE = "csv/jsonQuery.csv"
CSV_SEPARATOR = ";"  # CSV ayıracı

# Log Ayarları
ENABLE_LOGGING = True
LOG_LEVEL = "INFO"