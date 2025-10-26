#!/usr/bin/env python3
"""
Simple debug - show all monitors
"""

from uptime_kuma_api import UptimeKumaApi
from config import UPTIME_KUMA_URL, USERNAME, PASSWORD

def debug_all():
    try:
        api = UptimeKumaApi(UPTIME_KUMA_URL)
        api.login(USERNAME, PASSWORD)
        
        monitors = api.get_monitors()
        
        print(f"🔍 TOTAL MONITORS: {len(monitors)}")
        print("=" * 80)
        
        for monitor in monitors:
            monitor_id = monitor.get('id')
            monitor_type = monitor.get('type')
            monitor_name = monitor.get('name', 'Unknown')
            parent = monitor.get('parent', 'None')
            
            print(f"ID: {monitor_id:>3} | Type: {str(monitor_type):>15} | Parent: {str(parent):>3} | Name: {monitor_name}")
        
        # JSON Query monitörlerini say
        json_monitors = [m for m in monitors if 'JSON_QUERY' in str(m.get('type', ''))]
        groups = [m for m in monitors if 'GROUP' in str(m.get('type', ''))]
        http_monitors = [m for m in monitors if 'HTTP' in str(m.get('type', '')) and 'JSON' not in str(m.get('type', ''))]
        
        print(f"\n📊 SUMMARY:")
        print(f"Total monitors: {len(monitors)}")
        print(f"Groups: {len(groups)}")
        print(f"HTTP monitors: {len(http_monitors)}")
        print(f"JSON_QUERY monitors: {len(json_monitors)}")
        
        if json_monitors:
            print(f"\n🚨 JSON QUERY MONITORS DETAIL:")
            for jm in json_monitors:
                print(f"  ID: {jm.get('id')} | Name: {jm.get('name')} | Parent: {jm.get('parent')}")
        
        api.disconnect()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    debug_all()