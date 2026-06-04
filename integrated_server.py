#!/usr/bin/env python3
"""
Integrated iSCSI Storage Virtualization Platform.
Runs both REST API and iSCSI target server.
"""

import asyncio
import logging
import sys
from pathlib import Path

from virtualization.manager import VirtualizationManager
from config.loader import ConfigManager, VolumeConfig, TargetConfig
from scheduler.tasks import StorageScheduler, MonitoringService
from iscsi.target_server import ISCSITargetServer

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class IntegratedStorageServer:
    """Integrated storage server with API + iSCSI + scheduler."""
    
    def __init__(self, api_port: int = 8000, iscsi_port: int = 3260, pool_size_gb: int = 100):
        self.api_port = api_port
        self.iscsi_port = iscsi_port
        self.pool_size_bytes = pool_size_gb * 1024**3
        
        self.manager = VirtualizationManager(self.pool_size_bytes)
        self.config = ConfigManager()
        self.scheduler = StorageScheduler(self.manager)
        self.monitoring = MonitoringService(self.scheduler)
        self.iscsi_server = ISCSITargetServer(
            host="0.0.0.0",
            port=iscsi_port,
            pool_size_bytes=self.pool_size_bytes
        )
    
    def _setup_from_config(self):
        """Load and apply configuration."""
        logger.info("Loading configuration...")
        
        volumes_config = self.config.get_all_volumes()
        targets_config = self.config.get_all_targets()
        
        for vol_cfg in volumes_config:
            try:
                vol = self.manager.create_volume(
                    vol_cfg.name,
                    vol_cfg.size_gb * 1024**3,
                    vol_cfg.thin_provisioned
                )
                logger.info(f"Created volume: {vol.name} ({vol_cfg.size_gb}GB)")
            except Exception as e:
                logger.warning(f"Failed to create volume {vol_cfg.name}: {e}")
        
        for tgt_cfg in targets_config:
            try:
                vol = self.manager.get_volume(tgt_cfg.volume)
                if not vol:
                    logger.warning(f"Volume {tgt_cfg.volume} not found for target {tgt_cfg.name}")
                    continue
                
                target = self.manager.create_target(
                    vol.id,
                    tgt_cfg.iqn,
                    tgt_cfg.port
                )
                logger.info(f"Created target: {tgt_cfg.name} (LUN {tgt_cfg.lun})")
            except Exception as e:
                logger.warning(f"Failed to create target {tgt_cfg.name}: {e}")
    
    async def start_rest_api(self):
        """Start REST API server (in separate task)."""
        logger.info(f"Starting REST API on port {self.api_port}")
        try:
            import uvicorn
            config = uvicorn.Config(
                "api.server:app",
                host="0.0.0.0",
                port=self.api_port,
                log_level="info"
            )
            server = uvicorn.Server(config)
            await server.serve()
        except Exception as e:
            logger.error(f"REST API error: {e}")
    
    async def start_iscsi_target(self):
        """Start iSCSI target server."""
        logger.info(f"Starting iSCSI target on port {self.iscsi_port}")
        try:
            await self.iscsi_server.start()
        except Exception as e:
            logger.error(f"iSCSI server error: {e}")
    
    async def start(self):
        """Start all services."""
        self._setup_from_config()
        await self.scheduler.start()
        
        tasks = [
            asyncio.create_task(self.start_rest_api()),
            asyncio.create_task(self.start_iscsi_target()),
        ]
        
        await asyncio.gather(*tasks)


async def main():
    """Main entry point."""
    try:
        server = IntegratedStorageServer(
            api_port=8000,
            iscsi_port=3260,
            pool_size_gb=100
        )
        await server.start()
    except KeyboardInterrupt:
        logger.info("Received interrupt signal, shutting down...")
        sys.exit(0)
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
