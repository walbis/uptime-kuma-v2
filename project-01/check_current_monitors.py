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
        alarms_top_id = None
        for monitor in monitors:
            if monitor.get('type') == 'group' and monitor.get('name') == 'Openshift Clusters':
                openshift_top_id = monitor['id']
            elif monitor.get('type') == 'group' and monitor.get('name') == 'Openshift Alarms':
                alarms_top_id = monitor['id']
        
        # Hierarchy göster fonksiyonu
        def show_hierarchy(parent_id, level=1):
            indent = "  " * level
            children = [m for m in monitors if m.get('parent') == parent_id]
            
            for child in children:
                name = child.get('name', 'Unknown')
                child_id = child.get('id')
                child_type = child.get('type', 'unknown')
                
                if 'GROUP' in str(child_type):
                    print(f"{indent}📁 {name} (ID: {child_id})")
                    show_hierarchy(child_id, level + 1)
                else:
                    if 'JSON_QUERY' in str(child_type):
                        print(f"{indent}🚨 {name} (ID: {child_id}) - Type: {child_type}")
                    else:
                        print(f"{indent}🔗 {name} (ID: {child_id}) - Type: {child_type}")
        
        # Monitor toplama fonksiyonu
        def collect_monitors(parent_id):
            result = []
            children = [m for m in monitors if m.get('parent') == parent_id]
            for child in children:
                result.append(child)
                if child.get('type') == 'group':
                    result.extend(collect_monitors(child['id']))
            return result
        
        # Duplicate kontrol fonksiyonu
        def check_duplicates(monitor_list, section_name):
            monitor_names = {}
            for monitor in monitor_list:
                if monitor.get('type') != 'group':  # Sadece monitörleri kontrol et
                    name = monitor.get('name', '')
                    if name in monitor_names:
                        monitor_names[name].append(monitor['id'])
                    else:
                        monitor_names[name] = [monitor['id']]
            
            duplicates = {name: ids for name, ids in monitor_names.items() if len(ids) > 1}
            
            if duplicates:
                print(f"\n⚠️ DUPLICATE MONITORS FOUND IN {section_name}:")
                for name, ids in duplicates.items():
                    print(f"  '{name}': {len(ids)} copies (IDs: {ids})")
                return len(duplicates)
            else:
                print(f"\n✅ No duplicate monitors found in {section_name}")
                return 0
        
        # Openshift Clusters kontrol et
        if openshift_top_id:
            print(f"📁 Openshift Clusters (ID: {openshift_top_id})")
            show_hierarchy(openshift_top_id)
            
            openshift_monitors = collect_monitors(openshift_top_id)
            groups = [m for m in openshift_monitors if m.get('type') == 'group']
            regular_monitors = [m for m in openshift_monitors if m.get('type') != 'group']
            
            print("\n" + "=" * 60)
            print("📊 OPENSHIFT CLUSTERS SUMMARY")
            print("=" * 60)
            print(f"Total items under Openshift Clusters: {len(openshift_monitors)}")
            print(f"Groups: {len(groups)}")
            print(f"Monitors: {len(regular_monitors)}")
            
            duplicates_clusters = check_duplicates(openshift_monitors, "OPENSHIFT CLUSTERS")
        else:
            print("❌ 'Openshift Clusters' group not found")
            duplicates_clusters = 0
        
        # Openshift Alarms kontrol et
        if alarms_top_id:
            print(f"\n📁 Openshift Alarms (ID: {alarms_top_id})")
            show_hierarchy(alarms_top_id)
            
            alarm_monitors = collect_monitors(alarms_top_id)
            alarm_groups = [m for m in alarm_monitors if m.get('type') == 'group']
            alarm_items = [m for m in alarm_monitors if m.get('type') != 'group']
            
            print("\n" + "=" * 60)
            print("📊 OPENSHIFT ALARMS SUMMARY")
            print("=" * 60)
            print(f"Total items under Openshift Alarms: {len(alarm_monitors)}")
            print(f"Groups: {len(alarm_groups)}")
            print(f"Alarm Monitors: {len(alarm_items)}")
            
            duplicates_alarms = check_duplicates(alarm_monitors, "OPENSHIFT ALARMS")
        else:
            print("\n❌ 'Openshift Alarms' group not found")
            duplicates_alarms = 0
        
        # Genel özet
        total_duplicates = duplicates_clusters + duplicates_alarms
        if total_duplicates == 0:
            print(f"\n🎉 NO DUPLICATES FOUND IN ENTIRE SYSTEM!")
        else:
            print(f"\n⚠️ TOTAL DUPLICATE GROUPS FOUND: {total_duplicates}")
        
        api.disconnect()
        
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    check_monitors()