#!/usr/bin/env python3
"""
Simple Uptime Kuma connection test
"""

import sys
import time
from uptime_kuma_api import UptimeKumaApi

def test_connection():
    try:
        print("Testing connection to Uptime Kuma...")
        
        # Bağlantı timeout'unu azaltalım
        api = UptimeKumaApi("http://localhost:3001")
        
        print("Attempting login...")
        api.login("admin", "SASAasas")
        
        print("✅ Connection successful!")
        
        # Mevcut monitörleri listele
        monitors = api.get_monitors()
        print(f"Found {len(monitors)} monitors")
        
        # Bağlantıyı kapat
        api.disconnect()
        print("Disconnected")
        
        return True
        
    except Exception as e:
        print(f"❌ Connection failed: {e}")
        return False

if __name__ == "__main__":
    success = test_connection()
    sys.exit(0 if success else 1)