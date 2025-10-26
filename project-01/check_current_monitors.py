#!/usr/bin/env python3
"""
Check current monitors in Uptime Kuma
Mevcut monitörleri listele
"""

from uptime_kuma_api import UptimeKumaApi
from config import UPTIME_KUMA_URL, USERNAME, PASSWORD

def check_monitors():
    """Mevcut monitörleri listele"""
    try:
        # API bağlantısı
        api = UptimeKumaApi(UPTIME_KUMA_URL)
        api.login(USERNAME, PASSWORD)
        
        print("🔍 Current monitors in Uptime Kuma:")
        print("=" * 60)
        
        # Tüm monitörleri al
        monitors = api.get_monitors()
        
        # Openshift Clusters grubu bul
        openshift_top_id = None
        for monitor in monitors:
            if monitor.get('type') == 'group' and monitor.get('name') == 'Openshift Clusters':
                openshift_top_id = monitor['id']
                break
        
        if not openshift_top_id:
            print("❌ 'Openshift Clusters' group not found")
            return
        
        print(f"📁 Openshift Clusters (ID: {openshift_top_id})")
        
        # Hierarchy göster
        def show_hierarchy(parent_id, level=1):
            indent = "  " * level
            children = [m for m in monitors if m.get('parent') == parent_id]
            
            for child in children:
                name = child.get('name', 'Unknown')
                child_id = child.get('id')
                child_type = child.get('type', 'unknown')
                
                if child_type == 'group':
                    print(f"{indent}📁 {name} (ID: {child_id})")
                    show_hierarchy(child_id, level + 1)
                else:
                    print(f"{indent}🔗 {name} (ID: {child_id}) - Type: {child_type}")
        
        show_hierarchy(openshift_top_id)
        
        # Özet
        openshift_monitors = []
        def collect_monitors(parent_id):
            children = [m for m in monitors if m.get('parent') == parent_id]
            for child in children:
                openshift_monitors.append(child)
                if child.get('type') == 'group':
                    collect_monitors(child['id'])
        
        collect_monitors(openshift_top_id)
        
        groups = [m for m in openshift_monitors if m.get('type') == 'group']
        regular_monitors = [m for m in openshift_monitors if m.get('type') != 'group']
        
        print("\n" + "=" * 60)
        print("📊 SUMMARY")
        print("=" * 60)
        print(f"Total items under Openshift Clusters: {len(openshift_monitors)}")
        print(f"Groups: {len(groups)}")
        print(f"Monitors: {len(regular_monitors)}")
        
        # Duplicate check
        monitor_names = {}
        for monitor in regular_monitors:
            name = monitor.get('name', '')
            if name in monitor_names:
                monitor_names[name].append(monitor['id'])
            else:
                monitor_names[name] = [monitor['id']]
        
        duplicates = {name: ids for name, ids in monitor_names.items() if len(ids) > 1}
        
        if duplicates:
            print("\n⚠️ DUPLICATE MONITORS FOUND:")
            for name, ids in duplicates.items():
                print(f"  '{name}': {len(ids)} copies (IDs: {ids})")
        else:
            print("\n✅ No duplicate monitors found")
        
        api.disconnect()
        
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    check_monitors()