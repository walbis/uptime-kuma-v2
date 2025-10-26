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
import time
from typing import Dict, List, Optional
from uptime_kuma_api import UptimeKumaApi, MonitorType
from config import (
    UPTIME_KUMA_URL, USERNAME, PASSWORD, 
    MONITOR_DEFAULTS, CSV_FILE, JSON_QUERY_CSV_FILE, CSV_SEPARATOR,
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
        # Alarm grupları için cache
        self.created_alarms_top_group = None  # top-level "Openshift Alarms" group
        self.created_alarm_type_groups = {}  # alarm_name -> alarm_type_group_id mapping
        self.created_alarm_env_groups = {}  # "group_name-alarm_name" -> alarm_env_group_id mapping
        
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
            # Alarm cache'lerini de temizle
            self.created_alarms_top_group = None
            self.created_alarm_type_groups.clear()
            self.created_alarm_env_groups.clear()
            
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
    
    def clean_slate_alarms_sync(self) -> None:
        """Clean Slate: Openshift Alarms altındaki her şeyi sil (top-level grup hariç)"""
        try:
            # Mevcut tüm monitörleri al
            all_monitors = self.api.get_monitors()
            
            # Openshift Alarms top-level group'larını bul (duplicate olabilir)
            alarms_top_group_ids = []
            for monitor in all_monitors:
                if monitor.get('type') == 'group' and monitor.get('name') == 'Openshift Alarms':
                    alarms_top_group_ids.append(monitor['id'])
                    logger.info(f"📁 Found 'Openshift Alarms' group (ID: {monitor['id']})")
            
            if not alarms_top_group_ids:
                logger.warning("⚠️ 'Openshift Alarms' groups not found - no cleanup needed")
                return
            
            logger.info(f"📁 Found {len(alarms_top_group_ids)} 'Openshift Alarms' groups: {alarms_top_group_ids}")
            
            # Tüm Openshift Alarms grupları altındaki öğeleri topla
            all_items_to_delete = []
            for alarms_top_group_id in alarms_top_group_ids:
                items_to_delete = self._get_all_children_recursive(all_monitors, alarms_top_group_id)
                all_items_to_delete.extend(items_to_delete)
                # Top-level grup'u da ekle (en sonda silinmesi için)
                all_items_to_delete.append([m for m in all_monitors if m['id'] == alarms_top_group_id][0])
            
            if not all_items_to_delete:
                logger.info("✅ No alarm items to clean under 'Openshift Alarms'")
                return
            
            logger.info(f"🧹 Found {len(all_items_to_delete)} alarm items to clean under all 'Openshift Alarms' groups")
            
            # Önce monitörleri sil, sonra grupları (bottom-up approach)
            self._delete_items_bottom_up(all_items_to_delete)
            
            # Alarm cache'lerini de temizle
            self.created_alarms_top_group = None
            self.created_alarm_type_groups.clear()
            self.created_alarm_env_groups.clear()
            
            # Wait for database consistency after deletion
            logger.info("⏳ Waiting for database consistency after clean slate...")
            time.sleep(2)
            
            # Verify deletion is complete by ensuring no "Openshift Alarms" groups exist
            current_monitors = self.api.get_monitors()
            remaining_alarms_groups = [m for m in current_monitors if m.get('type') == 'group' and m.get('name') == 'Openshift Alarms']
            
            if remaining_alarms_groups:
                logger.warning(f"⚠️ Found {len(remaining_alarms_groups)} remaining 'Openshift Alarms' groups after clean slate: {[g['id'] for g in remaining_alarms_groups]}")
                
                # Try advanced deletion for remaining groups
                logger.info("🔄 Attempting advanced deletion for remaining alarm groups...")
                for remaining_group in remaining_alarms_groups:
                    success = self._force_delete_group_with_cascading(remaining_group['id'])
                    if success:
                        logger.info(f"🗑️ Successfully deleted stubborn group: Openshift Alarms (ID: {remaining_group['id']})")
                    else:
                        logger.error(f"❌ Failed to delete stubborn group {remaining_group['id']} - creating new group structure")
                        # Clear problematic cache
                        self.created_alarms_top_group = None
                        self.created_alarm_type_groups.clear()
                        self.created_alarm_env_groups.clear()
                
                # Final verification
                time.sleep(1)
                final_monitors = self.api.get_monitors()
                final_remaining = [m for m in final_monitors if m.get('type') == 'group' and m.get('name') == 'Openshift Alarms']
                
                if final_remaining:
                    logger.error(f"❌ Still found {len(final_remaining)} 'Openshift Alarms' groups after advanced deletion: {[g['id'] for g in final_remaining]}")
                    logger.info("🔄 Creating fresh group structure with new IDs to avoid conflicts...")
                    # Clear all cache so new structure will be created
                    self.created_alarms_top_group = None
                    self.created_alarm_type_groups.clear() 
                    self.created_alarm_env_groups.clear()
                else:
                    logger.info("✅ Force deletion successful: no 'Openshift Alarms' groups remain")
            else:
                logger.info("✅ Clean slate verified: no 'Openshift Alarms' groups remain")
            
            logger.info("✅ Alarms clean slate completed - ready for fresh alarm creation")
                
        except Exception as e:
            logger.error(f"❌ Error during alarms clean slate: {e}")
    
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
                    
                    if len(values) >= 6:  # 6 sütun gerekli: clusterName, domain, appsVip, apiVip, group, promToken
                        cluster = {
                            'clusterName': values[0].strip(),
                            'domain': values[1].strip(),
                            'appsVip': values[2].strip(),
                            'apiVip': values[3].strip(),
                            'group': values[4].strip(),
                            'promToken': values[5].strip()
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
    
    def read_json_query_data(self) -> List[Dict]:
        """JSON Query CSV dosyasını oku ve alarm verilerini döndür"""
        queries = []
        try:
            with open(JSON_QUERY_CSV_FILE, 'r', encoding='utf-8') as file:
                # BOM karakterini temizle
                content = file.read()
                if content.startswith('\\ufeff'):
                    content = content[1:]
                
                # CSV'yi parse et
                lines = content.strip().split('\n')
                header = lines[0].split(CSV_SEPARATOR)
                
                logger.info(f"JSON Query CSV headers: {header}")
                
                for line_num, line in enumerate(lines[1:], 2):
                    if not line.strip():  # Boş satırları atla
                        continue
                        
                    values = line.split(CSV_SEPARATOR)
                    
                    if len(values) >= 5:  # 5 sütun gerekli: alarmName, query, jsonQueryExpression, condition, expectedValue
                        query = {
                            'alarmName': values[0].strip(),
                            'query': values[1].strip(),
                            'jsonQueryExpression': values[2].strip(),
                            'condition': values[3].strip(),
                            'expectedValue': values[4].strip()
                        }
                        queries.append(query)
                        logger.debug(f"Parsed alarm: {query['alarmName']}")
                    else:
                        logger.warning(f"JSON Query Line {line_num}: Invalid data format: {line}")
                        
            logger.info(f"✅ Successfully read {len(queries)} alarms from JSON Query CSV")
            return queries
            
        except FileNotFoundError:
            logger.error(f"❌ JSON Query CSV file not found: {JSON_QUERY_CSV_FILE}")
            return []
        except Exception as e:
            logger.error(f"❌ Error reading JSON Query CSV file: {e}")
            return []
    
    def create_or_get_alarms_top_level_group(self) -> Optional[int]:
        """Top-level 'Openshift Alarms' group oluştur veya mevcut olanını al"""
        top_level_group_name = "Openshift Alarms"
        
        logger.debug(f"🔍 Cache check: created_alarms_top_group = {self.created_alarms_top_group}")
        
        if self.created_alarms_top_group:
            logger.debug(f"🔍 Using cached alarm top group ID: {self.created_alarms_top_group}")
            return self.created_alarms_top_group
        
        try:
            # Önce mevcut top-level grubu kontrol et
            existing_groups = self.api.get_monitors()
            logger.debug(f"🔍 Checking {len(existing_groups)} monitors for existing '{top_level_group_name}' group...")
            
            for monitor in existing_groups:
                if monitor.get('type') == 'group' and monitor.get('name') == top_level_group_name:
                    self.created_alarms_top_group = monitor['id']
                    logger.info(f"📁 Found existing alarms top-level group: {top_level_group_name} (ID: {monitor['id']})")
                    return monitor['id']
            
            logger.debug(f"🔍 No existing '{top_level_group_name}' group found, creating new one...")
            
            # Top-level grup yoksa oluştur
            top_level_group_result = self.api.add_monitor(
                type=MonitorType.GROUP,
                name=top_level_group_name,
                description="All OpenShift Alarms"
            )
            
            # API sonucunu kontrol et
            if isinstance(top_level_group_result, dict):
                top_level_group_id = top_level_group_result.get('monitorID') or top_level_group_result.get('monitorId') or top_level_group_result.get('id') or top_level_group_result.get('monitor_id')
                if not top_level_group_id:
                    logger.error(f"❌ Alarms top-level group creation returned unexpected format: {top_level_group_result}")
                    return None
            else:
                top_level_group_id = top_level_group_result
            
            self.created_alarms_top_group = top_level_group_id
            logger.info(f"📁 Created new alarms top-level group: {top_level_group_name} (ID: {top_level_group_id})")
            # Small delay for database consistency
            time.sleep(0.2)
            return top_level_group_id
            
        except Exception as e:
            logger.error(f"❌ Failed to create alarms top-level group: {e}")
            return None
    
    def _validate_parent_exists(self, parent_id: int, retry_count: int = 5, initial_delay: float = 0.5) -> bool:
        """Parent group'un gerçekten var olduğunu doğrula"""
        # First check without delay for immediate availability
        try:
            current_monitors = self.api.get_monitors()
            for monitor in current_monitors:
                if monitor.get('id') == parent_id and monitor.get('type') == 'group':
                    logger.debug(f"✅ Parent validation successful: ID {parent_id} exists (immediate)")
                    return True
        except Exception:
            pass
        
        # If not found immediately, wait a bit for database consistency
        time.sleep(initial_delay)
        
        for attempt in range(retry_count):
            try:
                current_monitors = self.api.get_monitors()
                for monitor in current_monitors:
                    if monitor.get('id') == parent_id and monitor.get('type') == 'group':
                        logger.debug(f"✅ Parent validation successful: ID {parent_id} exists (attempt {attempt + 1})")
                        return True
                
                if attempt < retry_count - 1:
                    logger.debug(f"🔍 Parent ID {parent_id} not found, retrying in 0.5 seconds... (attempt {attempt + 1}/{retry_count})")
                    time.sleep(0.5)
                else:
                    logger.warning(f"⚠️ Parent ID {parent_id} not found after {retry_count} attempts")
                    return False
                    
            except Exception as e:
                logger.error(f"❌ Error validating parent {parent_id}: {e}")
                if attempt < retry_count - 1:
                    time.sleep(0.5)
                else:
                    return False
        return False

    def _force_delete_group_with_cascading(self, group_id: int, max_attempts: int = 10) -> bool:
        """Stubborn group'ları silmek için gelişmiş cascading deletion"""
        logger.info(f"🔧 Advanced deletion attempt for group ID {group_id}")
        
        for attempt in range(max_attempts):
            try:
                # First, get current state
                current_monitors = self.api.get_monitors()
                target_group = None
                
                for monitor in current_monitors:
                    if monitor.get('id') == group_id:
                        target_group = monitor
                        break
                
                if not target_group:
                    logger.info(f"✅ Group ID {group_id} no longer exists (attempt {attempt + 1})")
                    return True
                
                # Check for any children that might be preventing deletion
                children = self._get_all_children_recursive(current_monitors, group_id)
                if children:
                    logger.info(f"🔍 Found {len(children)} children blocking deletion, removing them first...")
                    
                    # Delete children first (reverse order - deepest first)
                    children_deleted = 0
                    for child in reversed(children):
                        try:
                            self.api.delete_monitor(child['id'])
                            children_deleted += 1
                            logger.debug(f"🗑️ Deleted child: {child.get('name', 'Unknown')} (ID: {child['id']})")
                            time.sleep(0.2)  # Small delay between deletions
                        except Exception as e:
                            logger.debug(f"⚠️ Could not delete child {child['id']}: {e}")
                    
                    logger.info(f"🗑️ Deleted {children_deleted}/{len(children)} children")
                    time.sleep(0.5)  # Wait for database consistency
                
                # Now attempt to delete the group itself
                self.api.delete_monitor(group_id)
                logger.info(f"🗑️ Successfully deleted group ID {group_id} on attempt {attempt + 1}")
                
                # Verify deletion
                time.sleep(0.5)
                verification_monitors = self.api.get_monitors()
                still_exists = any(m.get('id') == group_id for m in verification_monitors)
                
                if not still_exists:
                    return True
                else:
                    logger.warning(f"⚠️ Group {group_id} still exists after deletion attempt {attempt + 1}")
                    
            except Exception as e:
                logger.warning(f"⚠️ Deletion attempt {attempt + 1} failed for group {group_id}: {e}")
                
            if attempt < max_attempts - 1:
                # Progressive backoff delay
                delay = 0.5 * (attempt + 1)
                logger.debug(f"⏳ Waiting {delay} seconds before next deletion attempt...")
                time.sleep(delay)
        
        logger.error(f"❌ Failed to delete group {group_id} after {max_attempts} attempts")
        return False

    def create_or_get_alarm_type_group(self, alarm_name: str, alarms_top_group_id: Optional[int] = None) -> Optional[int]:
        """Alarm type group oluştur veya mevcut olanını al: 'Openshift - <alarmName>'"""
        alarm_type_group_name = f"Openshift - {alarm_name}"
        
        # Cache'den kontrol et
        if alarm_name in self.created_alarm_type_groups:
            logger.info(f"📁 Using cached alarm type group: {alarm_type_group_name} (ID: {self.created_alarm_type_groups[alarm_name]})")
            return self.created_alarm_type_groups[alarm_name]
        
        # Parent group validation with recovery - temporarily disabled to avoid false negatives
        # if alarms_top_group_id and not self._validate_parent_exists(alarms_top_group_id):
        #     logger.warning(f"⚠️ Parent {alarms_top_group_id} doesn't exist, attempting to recreate top-level group...")
        #     # Clear cache and try to recreate parent
        #     self.created_alarms_top_group = None
        #     new_parent_id = self.create_or_get_alarms_top_level_group()
        #     if not new_parent_id:
        #         logger.error(f"❌ Cannot create alarm type group: failed to recreate parent")
        #         return None
        #     alarms_top_group_id = new_parent_id
        
        try:
            # Alarm type grubu oluştur
            alarm_type_group_config = {
                'type': MonitorType.GROUP,
                'name': alarm_type_group_name,
                'description': f"OpenShift Alarm Type: {alarm_name}"
            }
            
            # Top-level group varsa ekle
            if alarms_top_group_id:
                alarm_type_group_config['parent'] = alarms_top_group_id
                
            alarm_type_group_result = self.api.add_monitor(**alarm_type_group_config)
            
            # API sonucunu kontrol et
            if isinstance(alarm_type_group_result, dict):
                alarm_type_group_id = alarm_type_group_result.get('monitorID') or alarm_type_group_result.get('monitorId') or alarm_type_group_result.get('id') or alarm_type_group_result.get('monitor_id')
                if not alarm_type_group_id:
                    logger.error(f"❌ Alarm type group creation returned unexpected format: {alarm_type_group_result}")
                    return None
            else:
                alarm_type_group_id = alarm_type_group_result
            
            # Cache'e kaydet
            self.created_alarm_type_groups[alarm_name] = alarm_type_group_id
            logger.info(f"📁 Created new alarm type group: {alarm_type_group_name} (ID: {alarm_type_group_id})")
            # Small delay for database consistency
            time.sleep(0.2)
            return alarm_type_group_id
            
        except Exception as e:
            # Check for foreign key constraint error and attempt recovery
            if "foreign key constraint fails" in str(e) and alarms_top_group_id:
                logger.warning(f"⚠️ Foreign key error detected for parent {alarms_top_group_id}, attempting recovery...")
                # Clear cache and retry with fresh parent
                self.created_alarms_top_group = None
                time.sleep(1)  # Brief pause for database consistency
                
                # Get fresh parent ID
                fresh_parent_id = self.create_or_get_alarms_top_level_group()
                if fresh_parent_id and fresh_parent_id != alarms_top_group_id:
                    logger.info(f"📁 Retrying with fresh parent ID: {fresh_parent_id}")
                    alarm_type_group_config['parent'] = fresh_parent_id
                    try:
                        retry_result = self.api.add_monitor(**alarm_type_group_config)
                        if isinstance(retry_result, dict):
                            retry_id = retry_result.get('monitorID') or retry_result.get('monitorId') or retry_result.get('id') or retry_result.get('monitor_id')
                        else:
                            retry_id = retry_result
                        
                        if retry_id:
                            self.created_alarm_type_groups[alarm_name] = retry_id
                            logger.info(f"📁 Successfully created alarm type group on retry: {alarm_type_group_name} (ID: {retry_id})")
                            return retry_id
                    except Exception as retry_e:
                        logger.error(f"❌ Retry also failed: {retry_e}")
            
            logger.error(f"❌ Failed to create alarm type group for {alarm_name}: {e}")
            return None
    
    def create_or_get_alarm_env_group(self, group_name: str, alarm_name: str, alarm_type_group_id: Optional[int] = None) -> Optional[int]:
        """Alarm environment group oluştur: '<group> - <alarmName>'"""
        alarm_env_group_name = f"{group_name} - {alarm_name}"
        env_group_key = f"{group_name}-{alarm_name}"
        
        # Cache'den kontrol et
        if env_group_key in self.created_alarm_env_groups:
            logger.info(f"📁 Using cached alarm env group: {alarm_env_group_name} (ID: {self.created_alarm_env_groups[env_group_key]})")
            return self.created_alarm_env_groups[env_group_key]
        
        # Parent group validation - temporarily disabled to avoid false negatives
        # if alarm_type_group_id and not self._validate_parent_exists(alarm_type_group_id):
        #     logger.error(f"❌ Cannot create alarm env group: parent {alarm_type_group_id} doesn't exist")
        #     return None
        
        try:
            # Environment alarm grubu oluştur
            alarm_env_group_config = {
                'type': MonitorType.GROUP,
                'name': alarm_env_group_name,
                'description': f"OpenShift Alarm Environment: {group_name} - {alarm_name}"
            }
            
            # Alarm type group varsa ekle
            if alarm_type_group_id:
                alarm_env_group_config['parent'] = alarm_type_group_id
                
            alarm_env_group_result = self.api.add_monitor(**alarm_env_group_config)
            
            # API sonucunu kontrol et
            if isinstance(alarm_env_group_result, dict):
                alarm_env_group_id = alarm_env_group_result.get('monitorID') or alarm_env_group_result.get('monitorId') or alarm_env_group_result.get('id') or alarm_env_group_result.get('monitor_id')
                if not alarm_env_group_id:
                    logger.error(f"❌ Alarm env group creation returned unexpected format: {alarm_env_group_result}")
                    return None
            else:
                alarm_env_group_id = alarm_env_group_result
            
            # Cache'e kaydet
            self.created_alarm_env_groups[env_group_key] = alarm_env_group_id
            logger.info(f"📁 Created new alarm env group: {alarm_env_group_name} (ID: {alarm_env_group_id})")
            return alarm_env_group_id
            
        except Exception as e:
            logger.error(f"❌ Failed to create alarm env group for {group_name} - {alarm_name}: {e}")
            return None
    
    def create_or_get_alarm_cluster_group(self, cluster_name: str, alarm_name: str, alarm_env_group_id: Optional[int] = None) -> Optional[int]:
        """Alarm cluster group oluştur: '<clusterName> - <alarmName>'"""
        alarm_cluster_group_name = f"{cluster_name} - {alarm_name}"
        
        # Parent group validation - temporarily disabled to avoid false negatives
        # if alarm_env_group_id and not self._validate_parent_exists(alarm_env_group_id):
        #     logger.error(f"❌ Cannot create alarm cluster group: parent {alarm_env_group_id} doesn't exist")
        #     return None
        
        try:
            # Cluster alarm grubu oluştur
            alarm_cluster_group_config = {
                'type': MonitorType.GROUP,
                'name': alarm_cluster_group_name,
                'description': f"OpenShift Alarm Cluster: {cluster_name} - {alarm_name}"
            }
            
            # Environment alarm group varsa ekle
            if alarm_env_group_id:
                alarm_cluster_group_config['parent'] = alarm_env_group_id
                
            alarm_cluster_group_result = self.api.add_monitor(**alarm_cluster_group_config)
            
            # API sonucunu kontrol et
            if isinstance(alarm_cluster_group_result, dict):
                alarm_cluster_group_id = alarm_cluster_group_result.get('monitorID') or alarm_cluster_group_result.get('monitorId') or alarm_cluster_group_result.get('id') or alarm_cluster_group_result.get('monitor_id')
                if not alarm_cluster_group_id:
                    logger.error(f"❌ Alarm cluster group creation returned unexpected format: {alarm_cluster_group_result}")
                    return None
            else:
                alarm_cluster_group_id = alarm_cluster_group_result
            
            logger.info(f"📁 Created new alarm cluster group: {alarm_cluster_group_name} (ID: {alarm_cluster_group_id})")
            return alarm_cluster_group_id
            
        except Exception as e:
            logger.error(f"❌ Failed to create alarm cluster group for {cluster_name} - {alarm_name}: {e}")
            return None
    
    def create_json_query_monitor(self, cluster: Dict, query: Dict, group_id: int) -> bool:
        """JSON Query monitor oluştur"""
        cluster_name = cluster['clusterName']
        domain = cluster['domain']
        prom_token = cluster['promToken']
        alarm_name = query['alarmName']
        query_path = query['query']
        json_query_expr = query['jsonQueryExpression']
        condition = query['condition']
        expected_value = query['expectedValue']
        
        try:
            monitor_name = f"{cluster_name} - {alarm_name}"
            monitor_url = f"https://prometheus-k8s-openshift-monitoring.apps.{cluster_name}.{domain}{query_path}"
            
            monitor_config = {
                'type': MonitorType.JSON_QUERY,
                'name': monitor_name,
                'url': monitor_url,
                'parent': group_id,
                'jsonPath': json_query_expr,
                'expectedValue': f"{condition} {expected_value}",  # Condition + value birleşik
                'headers': f'{{"Authorization": "Bearer {prom_token}"}}',
                'method': 'GET',
                'body': '',
                'httpBodyEncoding': 'json',
                **MONITOR_DEFAULTS
            }
            
            # JSON Query özel ayarları
            monitor_config.update({
                'maxretries': 0,  # Retries: 0
                'resendInterval': 0,  # Resend Notification if Down X times: 0
                'expiryNotification': True,  # Certificate Expiry Notification: Yes
                'ignoreTls': True,  # Ignore TLS/SSL errors: Yes
                'upsideDown': False,  # Upside Down Mode: No
                'maxredirects': 10,  # Max. Redirects: 10
                'accepted_statuscodes': ['200-299']  # Accepted Status Codes: 200-299
            })
            
            result = self.api.add_monitor(**monitor_config)
            
            # API sonucunu kontrol et
            if isinstance(result, dict):
                monitor_id = result.get('monitorID') or result.get('monitorId') or result.get('id') or result.get('monitor_id')
                if not monitor_id:
                    logger.error(f"❌ JSON Query monitor creation returned unexpected format: {result}")
                    return False
            else:
                monitor_id = result
            
            logger.info(f"🚨 Created JSON Query monitor: {monitor_name} (ID: {monitor_id}) -> {monitor_url}")
            logger.debug(f"   JSON Query: {json_query_expr} | Condition: {condition} | Expected: {expected_value}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to create JSON Query monitor {cluster_name} - {alarm_name}: {e}")
            return False
    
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
        
        # Parent group validation - temporarily disabled to avoid false negatives
        # if parent_group_id and not self._validate_parent_exists(parent_group_id):
        #     logger.error(f"❌ Cannot create group for {cluster_name}: parent {parent_group_id} doesn't exist")
        #     return None
        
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
    
    def create_alarms_for_cluster(self, cluster: Dict, queries: List[Dict]) -> Dict[str, bool]:
        """Bir cluster için tüm alarm monitörlerini oluştur"""
        cluster_name = cluster['clusterName']
        group_name = cluster['group']  # CSV'deki group sütunundan al
        
        logger.info(f"🚨 Creating alarms for cluster: {cluster_name}")
        
        # Önce Alarms top-level group oluştur
        alarms_top_group_id = self.create_or_get_alarms_top_level_group()
        if not alarms_top_group_id:
            logger.error(f"❌ Cannot create alarms top-level group")
            return {}
        
        results = {}
        
        # Her alarm tipi için grupları oluştur ve monitörleri ekle
        for query in queries:
            alarm_name = query['alarmName']
            
            # Alarm type group oluştur: "Openshift - <alarmName>"
            alarm_type_group_id = self.create_or_get_alarm_type_group(alarm_name, alarms_top_group_id)
            if not alarm_type_group_id:
                logger.error(f"❌ Cannot create alarm type group: {alarm_name}")
                results[alarm_name] = False
                continue
            
            # Environment group oluştur: "<group> - <alarmName>"
            alarm_env_group_id = self.create_or_get_alarm_env_group(group_name, alarm_name, alarm_type_group_id)
            if not alarm_env_group_id:
                logger.error(f"❌ Cannot create alarm env group: {group_name} - {alarm_name}")
                results[alarm_name] = False
                continue
                
            # JSON Query monitörünü doğrudan env group altında oluştur (cluster group'a gerek yok)
            success = self.create_json_query_monitor(cluster, query, alarm_env_group_id)
            results[alarm_name] = success
        
        # Sonuçları rapor et
        success_count = sum(results.values())
        logger.info(f"📊 Cluster {cluster_name}: {success_count}/{len(queries)} alarms created successfully")
        
        return results
    
    def process_all_clusters(self):
        """Tüm cluster'ları işle"""
        logger.info("🎯 Starting OpenShift Monitor Creation Process")
        
        # CSV verilerini oku
        clusters = self.read_csv_data()
        if not clusters:
            logger.error("❌ No clusters found in CSV file")
            return
        
        # JSON Query verilerini oku  
        queries = self.read_json_query_data()
        if not queries:
            logger.error("❌ No queries found in JSON Query CSV file")
            return
        
        # Uptime Kuma'ya bağlan
        if not self.connect_to_uptime_kuma():
            return
        
        # Clean Slate: ÖNCE eski verileri temizle
        logger.info("🧹 Starting clean slate synchronization...")
        self.clean_slate_sync()
        
        # Clean Slate: Alarms'ları da temizle - Gelişmiş silme mekanizması ile aktif
        logger.info("🧹 Starting alarms clean slate synchronization...")
        self.clean_slate_alarms_sync()
        
        # Toplam istatistikler
        total_clusters = len(clusters)
        total_queries = len(queries)
        total_monitors_expected = total_clusters * 4  # Regular monitors
        total_alarms_expected = total_clusters * total_queries  # Alarm monitors
        total_monitors_created = 0
        total_alarms_created = 0
        successful_clusters = 0
        successful_alarm_clusters = 0
        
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
                
                # Alarmları da oluştur
                alarm_results = self.create_alarms_for_cluster(cluster, queries)
                
                alarm_success_count = sum(alarm_results.values())
                total_alarms_created += alarm_success_count
                
                if alarm_success_count == total_queries:
                    successful_alarm_clusters += 1
                    logger.info(f"✅ Cluster {cluster['clusterName']}: All alarms created successfully")
                else:
                    failed_alarms = [k for k, v in alarm_results.items() if not v]
                    logger.warning(f"⚠️ Cluster {cluster['clusterName']}: Failed alarms: {failed_alarms}")
                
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
        logger.info(f"Successful clusters (monitors): {successful_clusters}")
        logger.info(f"Successful clusters (alarms): {successful_alarm_clusters}")
        logger.info(f"Failed clusters: {total_clusters - successful_clusters}")
        logger.info(f"Total monitors created: {total_monitors_created}/{total_monitors_expected}")
        logger.info(f"Total alarms created: {total_alarms_created}/{total_alarms_expected}")
        monitor_success_rate = (total_monitors_created/total_monitors_expected)*100 if total_monitors_expected > 0 else 0
        alarm_success_rate = (total_alarms_created/total_alarms_expected)*100 if total_alarms_expected > 0 else 0
        logger.info(f"Monitor success rate: {monitor_success_rate:.1f}%")
        logger.info(f"Alarm success rate: {alarm_success_rate:.1f}%")
        
        if total_monitors_created == total_monitors_expected and total_alarms_created == total_alarms_expected:
            logger.info("🎉 All monitors and alarms created successfully!")
        else:
            logger.warning("⚠️ Some monitors or alarms failed to create. Check logs for details.")


def main():
    """Main function"""
    print("=" * 60)
    print("🚀 OpenShift Cluster Monitor Creator")
    print("=" * 60)
    
    creator = OCPMonitorCreator()
    creator.process_all_clusters()


if __name__ == "__main__":
    main()