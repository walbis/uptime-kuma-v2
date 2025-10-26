#!/usr/bin/env python3
"""
OpenShift Cluster Monitor Creator
CSV dosyasından OpenShift cluster bilgilerini okuyarak Uptime Kuma'ya monitor ekler.

Her cluster için 4 adet monitor oluşturur:
1. API-LB: https://api.<clusterName>.<domain>:22623/healthz
2. API-vIP: https://api.<apiVip>.<domain>:22623/healthz  
3. APPS-LB: https://console-openshift-console.apps.<clusterName>.<domain>:1936/healthz/ready
4. APPS-vIP: https://<appsVip>.<domain>:1936/healthz/ready
"""

import csv
import sys
import logging
from typing import Dict, List, Optional
from uptime_kuma_api import UptimeKumaApi, MonitorType
from config import (
    UPTIME_KUMA_URL, USERNAME, PASSWORD, 
    MONITOR_DEFAULTS, CSV_FILE, CSV_SEPARATOR,
    ENABLE_LOGGING, LOG_LEVEL
)

# Logging setup
if ENABLE_LOGGING:
    logging.basicConfig(
        level=getattr(logging, LOG_LEVEL),
        format='%(asctime)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler('ocp_monitor.log'),
            logging.StreamHandler(sys.stdout)
        ]
    )
    logger = logging.getLogger(__name__)
else:
    logger = logging.getLogger(__name__)
    logger.addHandler(logging.NullHandler())


class OCPMonitorCreator:
    """OpenShift Cluster Monitor Creator"""
    
    def __init__(self):
        self.api = None
        self.created_groups = {}  # cluster_name -> group_id mapping
        self.created_parent_groups = {}  # env_name -> parent_group_id mapping
        self.created_top_level_group = None  # top-level "Openshift Clusters" group
        
    def connect_to_uptime_kuma(self) -> bool:
        """Uptime Kuma'ya bağlan"""
        try:
            logger.info(f"Connecting to Uptime Kuma: {UPTIME_KUMA_URL}")
            self.api = UptimeKumaApi(UPTIME_KUMA_URL)
            logger.info("API instance created, attempting login...")
            self.api.login(USERNAME, PASSWORD)
            logger.info("✅ Successfully connected to Uptime Kuma")
            return True
        except Exception as e:
            logger.error(f"❌ Failed to connect to Uptime Kuma: {e}")
            logger.error(f"Exception type: {type(e).__name__}")
            import traceback
            logger.error(f"Full traceback: {traceback.format_exc()}")
            return False
    
    def clean_slate_sync(self) -> None:
        """Clean Slate: Openshift Clusters altındaki her şeyi sil (top-level grup hariç)"""
        try:
            # Mevcut tüm monitörleri al
            all_monitors = self.api.get_monitors()
            
            # Openshift Clusters top-level group'unu bul
            openshift_top_group_id = None
            for monitor in all_monitors:
                if monitor.get('type') == 'group' and monitor.get('name') == 'Openshift Clusters':
                    openshift_top_group_id = monitor['id']
                    logger.info(f"📁 Found 'Openshift Clusters' group (ID: {openshift_top_group_id})")
                    break
            
            if not openshift_top_group_id:
                logger.warning("⚠️ 'Openshift Clusters' group not found - no cleanup needed")
                return
            
            # Openshift Clusters altındaki tüm öğeleri topla (recursive)
            items_to_delete = self._get_all_children_recursive(all_monitors, openshift_top_group_id)
            
            if not items_to_delete:
                logger.info("✅ No items to clean under 'Openshift Clusters'")
                return
            
            logger.info(f"🧹 Found {len(items_to_delete)} items to clean under 'Openshift Clusters'")
            
            # Önce monitörleri sil, sonra grupları (bottom-up approach)
            self._delete_items_bottom_up(items_to_delete)
            
            # Cache'i tamamen temizle
            self.created_groups.clear()
            self.created_parent_groups.clear()
            self.created_top_level_group = None  # Bunu da temizle
            
            logger.info("✅ Clean slate completed - ready for fresh creation")
                
        except Exception as e:
            logger.error(f"❌ Error during clean slate: {e}")
    
    def _get_all_children_recursive(self, all_monitors: List[Dict], parent_id: int) -> List[Dict]:
        """Bir grup altındaki tüm öğeleri recursive olarak topla"""
        result = []
        
        # Direct children
        direct_children = [m for m in all_monitors if m.get('parent') == parent_id]
        
        for child in direct_children:
            result.append(child)
            
            # Eğer bu da bir grupsa, onun altındakileri de topla
            if child.get('type') == 'group':
                result.extend(self._get_all_children_recursive(all_monitors, child['id']))
        
        return result
    
    def _delete_items_bottom_up(self, items: List[Dict]) -> None:
        """Bottom-up silme: önce leaf monitörler, sonra gruplar"""
        # Grupları depth'e göre sırala (derindekileri önce sil)
        groups = [item for item in items if item.get('type') == 'group']
        monitors = [item for item in items if item.get('type') != 'group']
        
        # Grup depth'i hesapla
        def calculate_depth(group_id, items):
            children = [item for item in items if item.get('parent') == group_id]
            if not children:
                return 0
            return 1 + max(calculate_depth(child['id'], items) if child.get('type') == 'group' else 0 for child in children)
        
        # Grupları depth'e göre ters sırala (en derin önce)
        groups_with_depth = [(group, calculate_depth(group['id'], items)) for group in groups]
        groups_sorted = sorted(groups_with_depth, key=lambda x: x[1], reverse=True)
        
        # Önce tüm monitörleri sil
        logger.info(f"🗑️ Deleting {len(monitors)} monitors...")
        for monitor in monitors:
            try:
                self.api.delete_monitor(monitor['id'])
                logger.info(f"🗑️ Deleted monitor: {monitor['name']} (ID: {monitor['id']})")
            except Exception as e:
                logger.error(f"❌ Failed to delete monitor {monitor['name']}: {e}")
        
        # Sonra grupları depth sırasıyla sil
        logger.info(f"🗑️ Deleting {len(groups)} groups...")
        for group, depth in groups_sorted:
            try:
                self.api.delete_monitor(group['id'])
                logger.info(f"🗑️ Deleted group: {group['name']} (ID: {group['id']}, depth: {depth})")
            except Exception as e:
                logger.error(f"❌ Failed to delete group {group['name']}: {e}")
        
        logger.info(f"✅ Clean slate deletion completed: {len(monitors)} monitors + {len(groups)} groups")
    
    def disconnect(self):
        """Uptime Kuma bağlantısını kapat"""
        if self.api:
            self.api.disconnect()
            logger.info("Disconnected from Uptime Kuma")
    
    def read_csv_data(self) -> List[Dict]:
        """CSV dosyasını oku ve cluster verilerini döndür"""
        clusters = []
        try:
            with open(CSV_FILE, 'r', encoding='utf-8') as file:
                # BOM karakterini temizle
                content = file.read()
                if content.startswith('\ufeff'):
                    content = content[1:]
                
                # CSV'yi parse et
                lines = content.strip().split('\n')
                header = lines[0].split(CSV_SEPARATOR)
                
                logger.info(f"CSV headers: {header}")
                
                for line_num, line in enumerate(lines[1:], 2):
                    if not line.strip():  # Boş satırları atla
                        continue
                        
                    values = line.split(CSV_SEPARATOR)
                    
                    if len(values) >= 5:  # 5 sütun gerekli: clusterName, domain, appsVip, apiVip, group
                        cluster = {
                            'clusterName': values[0].strip(),
                            'domain': values[1].strip(),
                            'appsVip': values[2].strip(),
                            'apiVip': values[3].strip(),
                            'group': values[4].strip()
                        }
                        clusters.append(cluster)
                        logger.debug(f"Parsed cluster: {cluster['clusterName']}")
                    else:
                        logger.warning(f"Line {line_num}: Invalid data format: {line}")
                        
            logger.info(f"✅ Successfully read {len(clusters)} clusters from CSV")
            return clusters
            
        except FileNotFoundError:
            logger.error(f"❌ CSV file not found: {CSV_FILE}")
            return []
        except Exception as e:
            logger.error(f"❌ Error reading CSV file: {e}")
            return []
    
    def create_or_get_top_level_group(self) -> Optional[int]:
        """Top-level 'Openshift Clusters' group oluştur veya mevcut olanını al"""
        top_level_group_name = "Openshift Clusters"
        
        if self.created_top_level_group:
            return self.created_top_level_group
        
        try:
            # Önce mevcut top-level grubu kontrol et
            existing_groups = self.api.get_monitors()
            for monitor in existing_groups:
                if monitor.get('type') == 'group' and monitor.get('name') == top_level_group_name:
                    self.created_top_level_group = monitor['id']
                    logger.info(f"📁 Found existing top-level group: {top_level_group_name} (ID: {monitor['id']})")
                    return monitor['id']
            
            # Top-level grup yoksa oluştur
            top_level_group_result = self.api.add_monitor(
                type=MonitorType.GROUP,
                name=top_level_group_name,
                description="All OpenShift Clusters"
            )
            
            # Debug: API sonucunu log'la
            logger.debug(f"Top-level group creation result: {top_level_group_result}")
            
            # API sonucunu kontrol et
            if isinstance(top_level_group_result, dict):
                top_level_group_id = top_level_group_result.get('monitorID') or top_level_group_result.get('monitorId') or top_level_group_result.get('id') or top_level_group_result.get('monitor_id')
                if not top_level_group_id:
                    logger.error(f"❌ Top-level group creation returned unexpected format: {top_level_group_result}")
                    return None
            else:
                top_level_group_id = top_level_group_result
            
            self.created_top_level_group = top_level_group_id
            logger.info(f"📁 Created new top-level group: {top_level_group_name} (ID: {top_level_group_id})")
            return top_level_group_id
            
        except Exception as e:
            logger.error(f"❌ Failed to create top-level group: {e}")
            return None
    
    def create_or_get_parent_group(self, group_name: str, top_level_group_id: Optional[int] = None) -> Optional[int]:
        """Parent group oluştur veya mevcut olanını al (CSV'deki group sütunundan)"""
        parent_group_name = group_name
        
        if group_name in self.created_parent_groups:
            return self.created_parent_groups[group_name]
        
        try:
            # CLEAN SLATE modunda mevcut grup kontrolü yapma - her zaman yeni oluştur
            if False:  # Mevcut grup kontrolü devre dışı
                existing_groups = self.api.get_monitors()
                for monitor in existing_groups:
                    if monitor.get('type') == 'group' and monitor.get('name') == parent_group_name:
                        self.created_parent_groups[group_name] = monitor['id']
                        logger.info(f"📁 Found existing parent group: {parent_group_name} (ID: {monitor['id']})")
                        return monitor['id']
            
            # Parent grup yoksa oluştur
            parent_group_config = {
                'type': MonitorType.GROUP,
                'name': parent_group_name,
                'description': f"OpenShift Clusters Group: {group_name}"
            }
            
            # Top-level group varsa ekle
            if top_level_group_id:
                parent_group_config['parent'] = top_level_group_id
                
            parent_group_result = self.api.add_monitor(**parent_group_config)
            
            # Debug: API sonucunu log'la
            logger.debug(f"Parent group creation result: {parent_group_result}")
            
            # API sonucunu kontrol et
            if isinstance(parent_group_result, dict):
                parent_group_id = parent_group_result.get('monitorID') or parent_group_result.get('monitorId') or parent_group_result.get('id') or parent_group_result.get('monitor_id')
                if not parent_group_id:
                    logger.error(f"❌ Parent group creation returned unexpected format: {parent_group_result}")
                    return None
            else:
                parent_group_id = parent_group_result
            
            self.created_parent_groups[group_name] = parent_group_id
            logger.info(f"📁 Created new parent group: {parent_group_name} (ID: {parent_group_id})")
            return parent_group_id
            
        except Exception as e:
            logger.error(f"❌ Failed to create parent group for {group_name}: {e}")
            return None
    
    def create_or_get_group(self, cluster_name: str, parent_group_id: Optional[int] = None) -> Optional[int]:
        """Monitor grubu oluştur veya mevcut olanını al"""
        if cluster_name in self.created_groups:
            return self.created_groups[cluster_name]
        
        try:
            # CLEAN SLATE modunda mevcut grup kontrolü yapma - her zaman yeni oluştur
            if False:  # Mevcut grup kontrolü devre dışı
                existing_groups = self.api.get_monitors()
                for monitor in existing_groups:
                    if monitor.get('type') == 'group' and monitor.get('name') == cluster_name:
                        self.created_groups[cluster_name] = monitor['id']
                        logger.info(f"📁 Found existing group: {cluster_name} (ID: {monitor['id']})")
                        return monitor['id']
            
            # Grup yoksa oluştur
            group_config = {
                'type': MonitorType.GROUP,
                'name': cluster_name,
                'description': f"OpenShift Cluster: {cluster_name}"
            }
            
            # Parent group varsa ekle
            if parent_group_id:
                group_config['parent'] = parent_group_id
                
            group_result = self.api.add_monitor(**group_config)
            
            # Debug: API sonucunu log'la
            logger.debug(f"Group creation result: {group_result}")
            
            # API sonucunu kontrol et
            if isinstance(group_result, dict):
                # Olası anahtar isimlerini dene
                group_id = group_result.get('monitorID') or group_result.get('monitorId') or group_result.get('id') or group_result.get('monitor_id')
                if not group_id:
                    logger.error(f"❌ Group creation returned unexpected format: {group_result}")
                    return None
            else:
                # Sonuç direkt ID olabilir
                group_id = group_result
            
            self.created_groups[cluster_name] = group_id
            logger.info(f"📁 Created new group: {cluster_name} (ID: {group_id})")
            return group_id
            
        except Exception as e:
            logger.error(f"❌ Failed to create group for {cluster_name}: {e}")
            return None
    
    def create_monitor(self, name: str, url: str, group_id: int) -> bool:
        """Tek bir monitor oluştur"""
        try:
            monitor_config = {
                'type': MonitorType.HTTP,
                'name': name,
                'url': url,
                'parent': group_id,
                **MONITOR_DEFAULTS
            }
            
            result = self.api.add_monitor(**monitor_config)
            
            # Debug: API sonucunu log'la
            logger.debug(f"Monitor creation result: {result}")
            
            # API sonucunu kontrol et
            if isinstance(result, dict):
                monitor_id = result.get('monitorID') or result.get('monitorId') or result.get('id') or result.get('monitor_id')
                if not monitor_id:
                    logger.error(f"❌ Monitor creation returned unexpected format: {result}")
                    return False
            else:
                monitor_id = result
            
            logger.info(f"✅ Created monitor: {name} (ID: {monitor_id}) -> {url}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to create monitor {name}: {e}")
            return False
    
    def create_monitors_for_cluster(self, cluster: Dict) -> Dict[str, bool]:
        """Bir cluster için tüm monitörleri oluştur"""
        cluster_name = cluster['clusterName']
        domain = cluster['domain']
        apps_vip = cluster['appsVip']
        api_vip = cluster['apiVip']
        group_name = cluster['group']  # CSV'deki group sütunundan al
        
        logger.info(f"🚀 Creating monitors for cluster: {cluster_name}")
        
        # Önce top-level group oluştur
        top_level_group_id = self.create_or_get_top_level_group()
        if not top_level_group_id:
            logger.error(f"❌ Cannot create top-level group")
            return {}
        
        # Parent group oluştur (CSV'deki group sütunundan)
        parent_group_id = self.create_or_get_parent_group(group_name, top_level_group_id)
        if not parent_group_id:
            logger.error(f"❌ Cannot create parent group: {group_name}")
            return {}
        
        # Cluster grubu oluştur (parent group'un altında)
        group_id = self.create_or_get_group(cluster_name, parent_group_id)
        if not group_id:
            logger.error(f"❌ Cannot create monitors for {cluster_name}: Group creation failed")
            return {}
        
        # 4 farklı monitor tanımla
        monitors = {
            'API-LB': {
                'name': f"{cluster_name} API-LB",
                'url': f"https://api.{cluster_name}.{domain}:22623/healthz"
            },
            'API-vIP': {
                'name': f"{cluster_name} API-vIP", 
                'url': f"https://{api_vip}:22623/healthz"  # IP için domain yok
            },
            'APPS-LB': {
                'name': f"{cluster_name} APPS-LB",
                'url': f"https://console-openshift-console.apps.{cluster_name}.{domain}:1936/healthz/ready"
            },
            'APPS-vIP': {
                'name': f"{cluster_name} APPS-vIP",
                'url': f"https://{apps_vip}:1936/healthz/ready"  # IP için domain yok
            }
        }
        
        # Her monitörü oluştur
        results = {}
        for monitor_type, monitor_info in monitors.items():
            success = self.create_monitor(
                name=monitor_info['name'],
                url=monitor_info['url'],
                group_id=group_id
            )
            results[monitor_type] = success
        
        # Sonuçları rapor et
        success_count = sum(results.values())
        logger.info(f"📊 Cluster {cluster_name}: {success_count}/4 monitors created successfully")
        
        return results
    
    def process_all_clusters(self):
        """Tüm cluster'ları işle"""
        logger.info("🎯 Starting OpenShift Monitor Creation Process")
        
        # CSV verilerini oku
        clusters = self.read_csv_data()
        if not clusters:
            logger.error("❌ No clusters found in CSV file")
            return
        
        # Uptime Kuma'ya bağlan
        if not self.connect_to_uptime_kuma():
            return
        
        # Clean Slate: ÖNCE eski verileri temizle
        logger.info("🧹 Starting clean slate synchronization...")
        self.clean_slate_sync()
        
        # Toplam istatistikler
        total_clusters = len(clusters)
        total_monitors_expected = total_clusters * 4
        total_monitors_created = 0
        successful_clusters = 0
        
        try:
            # Her cluster için monitörleri oluştur
            for i, cluster in enumerate(clusters, 1):
                logger.info(f"🔄 Processing cluster {i}/{total_clusters}: {cluster['clusterName']}")
                
                results = self.create_monitors_for_cluster(cluster)
                
                cluster_success_count = sum(results.values())
                total_monitors_created += cluster_success_count
                
                if cluster_success_count == 4:
                    successful_clusters += 1
                    logger.info(f"✅ Cluster {cluster['clusterName']}: All monitors created successfully")
                else:
                    failed_monitors = [k for k, v in results.items() if not v]
                    logger.warning(f"⚠️ Cluster {cluster['clusterName']}: Failed monitors: {failed_monitors}")
                
                # Progress göster
                logger.info(f"Progress: {i}/{total_clusters} clusters processed")
                
        except KeyboardInterrupt:
            logger.warning("❌ Process interrupted by user")
        except Exception as e:
            logger.error(f"❌ Unexpected error during processing: {e}")
        finally:
            # Bağlantıyı kapat
            self.disconnect()
        
        # Final rapor
        logger.info("=" * 60)
        logger.info("📊 FINAL REPORT")
        logger.info("=" * 60)
        logger.info(f"Total clusters processed: {total_clusters}")
        logger.info(f"Successful clusters: {successful_clusters}")
        logger.info(f"Failed clusters: {total_clusters - successful_clusters}")
        logger.info(f"Total monitors created: {total_monitors_created}/{total_monitors_expected}")
        logger.info(f"Success rate: {(total_monitors_created/total_monitors_expected)*100:.1f}%")
        
        if total_monitors_created == total_monitors_expected:
            logger.info("🎉 All monitors created successfully!")
        else:
            logger.warning("⚠️ Some monitors failed to create. Check logs for details.")


def main():
    """Main function"""
    print("=" * 60)
    print("🚀 OpenShift Cluster Monitor Creator")
    print("=" * 60)
    
    creator = OCPMonitorCreator()
    creator.process_all_clusters()


if __name__ == "__main__":
    main()