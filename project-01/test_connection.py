#!/usr/bin/env python3
"""
Test script to verify Uptime Kuma API connection
Bu script Uptime Kuma bağlantısını test eder
"""

from uptime_kuma_api import UptimeKumaApi
from config import UPTIME_KUMA_URL, USERNAME, PASSWORD

def test_connection():
    """Uptime Kuma bağlantısını test et"""
    print("🔗 Testing Uptime Kuma connection...")
    print(f"URL: {UPTIME_KUMA_URL}")
    print(f"Username: {USERNAME}")
    
    try:
        # API bağlantısı
        api = UptimeKumaApi(UPTIME_KUMA_URL)
        api.login(USERNAME, PASSWORD)
        
        print("✅ Connection successful!")
        
        # Mevcut monitörleri listele
        monitors = api.get_monitors()
        print(f"📊 Found {len(monitors)} existing monitors")
        
        # Mevcut grupları say
        groups = [m for m in monitors if m.get('type') == 'group']
        print(f"📁 Found {len(groups)} existing groups")
        
        # Bağlantıyı kapat
        api.disconnect()
        print("🔌 Disconnected from Uptime Kuma")
        
        return True
        
    except Exception as e:
        print(f"❌ Connection failed: {e}")
        print("\n🔧 Please check:")
        print("1. UPTIME_KUMA_URL is correct in config.py")
        print("2. USERNAME and PASSWORD are correct")
        print("3. Uptime Kuma server is running and accessible")
        return False

if __name__ == "__main__":
    test_connection()