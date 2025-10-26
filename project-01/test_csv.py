#!/usr/bin/env python3
"""
Test script to verify CSV file reading
Bu script CSV dosyasını okumayı test eder
"""

import csv
from config import CSV_FILE, CSV_SEPARATOR

def test_csv_reading():
    """CSV dosyası okumayı test et"""
    print("📄 Testing CSV file reading...")
    print(f"File: {CSV_FILE}")
    print(f"Separator: '{CSV_SEPARATOR}'")
    
    try:
        with open(CSV_FILE, 'r', encoding='utf-8') as file:
            # BOM karakterini temizle
            content = file.read()
            if content.startswith('\ufeff'):
                content = content[1:]
                print("🔧 Removed BOM character")
            
            # CSV'yi parse et
            lines = content.strip().split('\n')
            header = lines[0].split(CSV_SEPARATOR)
            
            print(f"📋 Headers: {header}")
            print(f"📊 Total lines: {len(lines)}")
            
            clusters = []
            for line_num, line in enumerate(lines[1:], 2):
                if not line.strip():  # Boş satırları atla
                    continue
                    
                values = line.split(CSV_SEPARATOR)
                
                if len(values) >= 4:  # En az 4 sütun olmalı
                    cluster = {
                        'clusterName': values[0].strip(),
                        'domain': values[1].strip(),
                        'appsVip': values[2].strip(),
                        'apiVip': values[3].strip(),
                        'tag_env': values[4].strip() if len(values) > 4 else '',
                        'group': values[5].strip() if len(values) > 5 else '',
                        'bastionIp': values[6].strip() if len(values) > 6 else '',
                        'odfMax': values[7].strip() if len(values) > 7 else ''
                    }
                    clusters.append(cluster)
                    print(f"✅ Line {line_num}: {cluster['clusterName']}")
                else:
                    print(f"⚠️ Line {line_num}: Invalid data format: {line}")
            
            print(f"\n📊 Successfully parsed {len(clusters)} clusters:")
            
            for i, cluster in enumerate(clusters, 1):
                print(f"\n🖥️ Cluster {i}: {cluster['clusterName']}")
                print(f"   Domain: {cluster['domain']}")
                print(f"   Apps VIP: {cluster['appsVip']}")
                print(f"   API VIP: {cluster['apiVip']}")
                print(f"   Environment: {cluster['tag_env']}")
                print(f"   Group: {cluster['group']}")
                
                # URL'leri göster
                print(f"   🔗 URLs to be created:")
                print(f"      API-LB:  https://api.{cluster['clusterName']}.{cluster['domain']}:22623/healthz")
                print(f"      API-vIP: https://{cluster['apiVip']}:22623/healthz")
                print(f"      APPS-LB: https://console-openshift-console.apps.{cluster['clusterName']}.{cluster['domain']}:1936/healthz/ready")
                print(f"      APPS-vIP: https://{cluster['appsVip']}:1936/healthz/ready")
            
            return True
            
    except FileNotFoundError:
        print(f"❌ CSV file not found: {CSV_FILE}")
        print("\n🔧 Please check:")
        print("1. CSV file exists in the correct location")
        print("2. File path is correct in config.py")
        return False
    except Exception as e:
        print(f"❌ Error reading CSV file: {e}")
        return False

if __name__ == "__main__":
    test_csv_reading()