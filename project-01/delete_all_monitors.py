#!/usr/bin/env python3
"""
Delete all monitors and groups from Uptime Kuma
Tüm monitörleri ve grupları silen script
"""

import logging
from uptime_kuma_api import UptimeKumaApi
from config import UPTIME_KUMA_URL, USERNAME, PASSWORD, ENABLE_LOGGING, LOG_LEVEL

# Logging setup
if ENABLE_LOGGING:
    logging.basicConfig(
        level=getattr(logging, LOG_LEVEL),
        format='%(asctime)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler('delete_monitors.log'),
            logging.StreamHandler()
        ]
    )
logger = logging.getLogger(__name__)

class MonitorDeleter:
    def __init__(self):
        self.api = None
        self.deleted_monitors = 0
        self.deleted_groups = 0
        self.failed_deletions = 0

    def connect(self):
        """Uptime Kuma'ya bağlan"""
        try:
            logger.info(f"Connecting to Uptime Kuma: {UPTIME_KUMA_URL}")
            self.api = UptimeKumaApi(UPTIME_KUMA_URL)
            self.api.login(USERNAME, PASSWORD)
            logger.info("✅ Successfully connected to Uptime Kuma")
            return True
        except Exception as e:
            logger.error(f"❌ Failed to connect to Uptime Kuma: {e}")
            # Kısa bir bekleme sonrası tekrar dene
            import time
            logger.info("🔄 Retrying connection in 2 seconds...")
            time.sleep(2)
            try:
                self.api = UptimeKumaApi(UPTIME_KUMA_URL)
                self.api.login(USERNAME, PASSWORD)
                logger.info("✅ Successfully connected to Uptime Kuma (retry)")
                return True
            except Exception as e2:
                logger.error(f"❌ Retry also failed: {e2}")
                return False

    def get_all_monitors(self):
        """Tüm monitörleri getir"""
        try:
            monitors = self.api.get_monitors()
            logger.info(f"📊 Found {len(monitors)} total items (monitors + groups)")
            return monitors
        except Exception as e:
            logger.error(f"❌ Failed to get monitors: {e}")
            return []

    def delete_monitor(self, monitor_id, monitor_name, monitor_type):
        """Tek bir monitor veya grup sil"""
        try:
            self.api.delete_monitor(monitor_id)
            
            if monitor_type == 'group':
                self.deleted_groups += 1
                logger.info(f"🗑️ Deleted group: {monitor_name} (ID: {monitor_id})")
            else:
                self.deleted_monitors += 1
                logger.info(f"🗑️ Deleted monitor: {monitor_name} (ID: {monitor_id})")
            
            return True
        except Exception as e:
            self.failed_deletions += 1
            logger.error(f"❌ Failed to delete {monitor_name} (ID: {monitor_id}): {e}")
            return False

    def delete_all_monitors(self):
        """Tüm monitörleri ve grupları sil"""
        monitors = self.get_all_monitors()
        
        if not monitors:
            logger.warning("⚠️ No monitors found to delete")
            return True

        # Önce normal monitörleri sil, sonra grupları
        regular_monitors = []
        groups = []
        
        for monitor in monitors:
            monitor_type = monitor.get('type', 'http')
            if monitor_type == 'group':
                groups.append(monitor)
            else:
                regular_monitors.append(monitor)

        total_items = len(regular_monitors) + len(groups)
        logger.info(f"📊 Found {len(regular_monitors)} monitors and {len(groups)} groups to delete")
        
        if total_items == 0:
            logger.info("✅ No items to delete")
            return True

        # Otomatik onay (script çalıştırıldığı için onayı atla)
        print(f"\n⚠️ WARNING: Deleting ALL {total_items} monitors and groups!")
        print("Starting automatic deletion...")
        logger.info("🚀 Auto-confirmed deletion of all monitors")

        logger.info("🚀 Starting deletion process...")

        # Önce normal monitörleri sil
        if regular_monitors:
            logger.info(f"🔄 Deleting {len(regular_monitors)} regular monitors...")
            for i, monitor in enumerate(regular_monitors, 1):
                monitor_id = monitor.get('id')
                monitor_name = monitor.get('name', f'Monitor-{monitor_id}')
                monitor_type = monitor.get('type', 'http')
                
                logger.info(f"Progress: {i}/{len(regular_monitors)} - Deleting {monitor_name}")
                self.delete_monitor(monitor_id, monitor_name, monitor_type)

        # Sonra grupları sil
        if groups:
            logger.info(f"🔄 Deleting {len(groups)} groups...")
            for i, group in enumerate(groups, 1):
                group_id = group.get('id')
                group_name = group.get('name', f'Group-{group_id}')
                
                logger.info(f"Progress: {i}/{len(groups)} - Deleting group {group_name}")
                self.delete_monitor(group_id, group_name, 'group')

        return True

    def disconnect(self):
        """Bağlantıyı kapat"""
        try:
            if self.api:
                self.api.disconnect()
                logger.info("🔌 Disconnected from Uptime Kuma")
        except Exception as e:
            logger.error(f"❌ Error disconnecting: {e}")

    def run(self):
        """Ana işlem"""
        print("=" * 60)
        print("🗑️ Uptime Kuma Monitor Deleter")
        print("=" * 60)
        logger.info("🎯 Starting monitor deletion process")

        # Bağlan
        if not self.connect():
            return False

        try:
            # Tüm monitörleri sil
            success = self.delete_all_monitors()
            
            # Sonuç raporu
            print("\n" + "=" * 60)
            print("📊 DELETION REPORT")
            print("=" * 60)
            logger.info(f"Deleted monitors: {self.deleted_monitors}")
            logger.info(f"Deleted groups: {self.deleted_groups}")
            logger.info(f"Failed deletions: {self.failed_deletions}")
            logger.info(f"Total deleted: {self.deleted_monitors + self.deleted_groups}")
            
            if self.failed_deletions == 0:
                logger.info("🎉 All items deleted successfully!")
            else:
                logger.warning(f"⚠️ {self.failed_deletions} deletions failed")
            
            return success

        finally:
            self.disconnect()

if __name__ == "__main__":
    deleter = MonitorDeleter()
    success = deleter.run()
    exit(0 if success else 1)