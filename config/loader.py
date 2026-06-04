import yaml
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from common.constants import DATA_DIR


@dataclass
class PoolConfig:
    name: str
    size_gb: int
    block_size: int = 4096


@dataclass
class VolumeConfig:
    name: str
    size_gb: int
    pool: str = "main"
    thin_provisioned: bool = True


@dataclass
class TargetConfig:
    name: str
    iqn: str
    volume: str
    port: int = 3260
    lun: int = 0


@dataclass
class StorageConfig:
    pools: List[PoolConfig]
    volumes: List[VolumeConfig]
    targets: List[TargetConfig]


class ConfigLoader:
    """Load storage configuration from YAML files."""
    
    def __init__(self, config_dir: Path = None):
        self.config_dir = config_dir or Path("config")
        self.config_dir.mkdir(exist_ok=True)
        
        self.storage_config_file = self.config_dir / "storage.yml"
        self.targets_config_file = self.config_dir / "targets.yml"
    
    def load_storage_config(self) -> StorageConfig:
        """Load storage.yml configuration."""
        if not self.storage_config_file.exists():
            self._create_default_storage_config()
        
        with open(self.storage_config_file, 'r') as f:
            data = yaml.safe_load(f) or {}
        
        pools_data = data.get('pools', [])
        volumes_data = data.get('volumes', [])
        targets_data = data.get('targets', [])
        
        pools = [PoolConfig(**p) for p in pools_data]
        volumes = [VolumeConfig(**v) for v in volumes_data]
        targets = [TargetConfig(**t) for t in targets_data]
        
        return StorageConfig(pools=pools, volumes=volumes, targets=targets)
    
    def load_targets_config(self) -> Dict[str, TargetConfig]:
        """Load targets.yml configuration."""
        if not self.targets_config_file.exists():
            self._create_default_targets_config()
        
        with open(self.targets_config_file, 'r') as f:
            data = yaml.safe_load(f) or {}
        
        targets = {}
        for name, config in data.items():
            if isinstance(config, dict):
                targets[name] = TargetConfig(**config)
        
        return targets
    
    def _create_default_storage_config(self):
        """Create default storage.yml."""
        default_config = {
            'pools': [
                {
                    'name': 'main',
                    'size_gb': 100,
                    'block_size': 4096
                }
            ],
            'volumes': [
                {
                    'name': 'volume-01',
                    'size_gb': 10,
                    'pool': 'main',
                    'thin_provisioned': True
                }
            ],
            'targets': [
                {
                    'name': 'target-01',
                    'iqn': 'iqn.2026.local.storage:volume-01',
                    'volume': 'volume-01',
                    'port': 3260,
                    'lun': 0
                }
            ]
        }
        
        with open(self.storage_config_file, 'w') as f:
            yaml.dump(default_config, f, default_flow_style=False)
    
    def _create_default_targets_config(self):
        """Create default targets.yml."""
        default_config = {
            'target-01': {
                'name': 'target-01',
                'iqn': 'iqn.2026.local.storage:volume-01',
                'volume': 'volume-01',
                'port': 3260,
                'lun': 0
            }
        }
        
        with open(self.targets_config_file, 'w') as f:
            yaml.dump(default_config, f, default_flow_style=False)
    
    def save_storage_config(self, config: StorageConfig):
        """Save storage configuration to YAML."""
        data = {
            'pools': [
                {
                    'name': p.name,
                    'size_gb': p.size_gb,
                    'block_size': p.block_size
                } for p in config.pools
            ],
            'volumes': [
                {
                    'name': v.name,
                    'size_gb': v.size_gb,
                    'pool': v.pool,
                    'thin_provisioned': v.thin_provisioned
                } for v in config.volumes
            ],
            'targets': [
                {
                    'name': t.name,
                    'iqn': t.iqn,
                    'volume': t.volume,
                    'port': t.port,
                    'lun': t.lun
                } for t in config.targets
            ]
        }
        
        with open(self.storage_config_file, 'w') as f:
            yaml.dump(data, f, default_flow_style=False)
    
    def add_volume_config(self, volume: VolumeConfig):
        """Add new volume to config."""
        config = self.load_storage_config()
        config.volumes.append(volume)
        self.save_storage_config(config)
    
    def add_target_config(self, target: TargetConfig):
        """Add new target to config."""
        config = self.load_storage_config()
        config.targets.append(target)
        self.save_storage_config(config)


class ConfigManager:
    """High-level config management."""
    
    def __init__(self, config_dir: Path = None):
        self.loader = ConfigLoader(config_dir)
        self.storage_config = self.loader.load_storage_config()
        self.targets_config = self.loader.load_targets_config()
    
    def get_pool_config(self, pool_name: str) -> Optional[PoolConfig]:
        """Get pool configuration."""
        for pool in self.storage_config.pools:
            if pool.name == pool_name:
                return pool
        return None
    
    def get_volume_config(self, volume_name: str) -> Optional[VolumeConfig]:
        """Get volume configuration."""
        for vol in self.storage_config.volumes:
            if vol.name == volume_name:
                return vol
        return None
    
    def get_target_config(self, target_name: str) -> Optional[TargetConfig]:
        """Get target configuration."""
        for tgt in self.storage_config.targets:
            if tgt.name == target_name:
                return tgt
        return None
    
    def get_all_pools(self) -> List[PoolConfig]:
        """Get all pool configs."""
        return self.storage_config.pools
    
    def get_all_volumes(self) -> List[VolumeConfig]:
        """Get all volume configs."""
        return self.storage_config.volumes
    
    def get_all_targets(self) -> List[TargetConfig]:
        """Get all target configs."""
        return self.storage_config.targets
    
    def reload(self):
        """Reload configuration from files."""
        self.storage_config = self.loader.load_storage_config()
        self.targets_config = self.loader.load_targets_config()
