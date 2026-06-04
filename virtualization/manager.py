import uuid
from typing import Dict, List, Optional
from virtualization.volume import VirtualVolume
from virtualization.allocator import ThinAllocator, BlockAllocator
from virtualization.metadata import Session as DBSession, VolumeModel, SnapshotModel, StoragePoolModel, engine
from storage.thin_pool import ThinPool
from storage.snapshoot import SnapshotManager, Snapshot
from storage.persistent import BlockStore, VolumeBlockStore
from iscsi.target import TargetManager, ISCSITarget
from iscsi.session import SessionManager
from common.constants import BLOCK_SIZE, DEFAULT_POOL


class VirtualizationManager:
    def __init__(self, pool_size_bytes: int = 1_000_000_000):
        self.volumes: Dict[str, VirtualVolume] = {}
        self.volume_stores: Dict[str, VolumeBlockStore] = {}
        self.snapshots: Dict[str, Snapshot] = {}
        self.pools: Dict[str, ThinPool] = {}
        self.block_stores: Dict[str, BlockStore] = {}
        self.targets: TargetManager = TargetManager()
        self.sessions: SessionManager = SessionManager()
        self.snapshot_manager: SnapshotManager = SnapshotManager()
        
        self.db_session = DBSession()
        
        self._init_default_pool(pool_size_bytes)
    
    def _init_default_pool(self, size_bytes: int):
        pool = ThinPool(DEFAULT_POOL, size_bytes)
        self.pools[DEFAULT_POOL] = pool
        
        block_store = BlockStore(DEFAULT_POOL, size_bytes)
        self.block_stores[DEFAULT_POOL] = block_store
        
        db_pool = StoragePoolModel(
            id=DEFAULT_POOL,
            name=DEFAULT_POOL,
            total_bytes=size_bytes,
            block_size=BLOCK_SIZE
        )
        try:
            self.db_session.add(db_pool)
            self.db_session.commit()
        except:
            self.db_session.rollback()
    
    def create_volume(self, name: str, size_bytes: int, thin_provisioned: bool = True) -> VirtualVolume:
        pool = self.pools[DEFAULT_POOL]
        block_store = self.block_stores[DEFAULT_POOL]
        
        if not pool.can_allocate(size_bytes):
            raise ValueError(f"Not enough space in pool. Required: {size_bytes}, Free: {pool.get_free_space()}")
        
        volume = VirtualVolume(str(uuid.uuid4())[:8], name, size_bytes, thin_provisioned)
        volume_store = VolumeBlockStore(volume.id, size_bytes, block_store)
        
        self.volumes[volume.id] = volume
        self.volume_stores[volume.id] = volume_store
        pool.reserve(volume.id, size_bytes)
        
        db_volume = VolumeModel(
            id=volume.id,
            name=name,
            size_bytes=size_bytes,
            thin_provisioned=thin_provisioned,
            pool_id=DEFAULT_POOL,
            allocated_bytes=0
        )
        try:
            self.db_session.add(db_volume)
            self.db_session.commit()
        except:
            self.db_session.rollback()
        
        return volume
    
    def get_volume(self, volume_id: str) -> Optional[VirtualVolume]:
        return self.volumes.get(volume_id)
    
    def get_volume_store(self, volume_id: str) -> Optional[VolumeBlockStore]:
        return self.volume_stores.get(volume_id)
    
    def list_volumes(self) -> List[VirtualVolume]:
        return list(self.volumes.values())
    
    def delete_volume(self, volume_id: str) -> bool:
        if volume_id not in self.volumes:
            return False
        
        volume = self.volumes.pop(volume_id)
        self.volume_stores.pop(volume_id, None)
        pool = self.pools[DEFAULT_POOL]
        pool.release(volume_id)
        
        try:
            db_volume = self.db_session.query(VolumeModel).filter_by(id=volume_id).first()
            if db_volume:
                self.db_session.delete(db_volume)
                self.db_session.commit()
        except:
            self.db_session.rollback()
        
        return True
    
    def read_block(self, volume_id: str, lba: int) -> bytes:
        store = self.get_volume_store(volume_id)
        if not store:
            raise ValueError(f"Volume not found: {volume_id}")
        return store.read_block(lba)
    
    def write_block(self, volume_id: str, lba: int, data: bytes) -> int:
        store = self.get_volume_store(volume_id)
        if not store:
            raise ValueError(f"Volume not found: {volume_id}")
        
        volume = self.get_volume(volume_id)
        if volume:
            volume.allocated_bytes = min(volume.allocated_bytes + BLOCK_SIZE, volume.size_bytes)
        
        return store.write_block(lba, data)
    
    def create_snapshot(self, volume_id: str, snapshot_name: str = None) -> Optional[Snapshot]:
        volume = self.get_volume(volume_id)
        if not volume:
            return None
        
        snapshot = self.snapshot_manager.create_snapshot(
            volume_id,
            volume.block_map,
            snapshot_name,
            volume.size_bytes
        )
        
        self.snapshots[snapshot.id] = snapshot
        
        db_snapshot = SnapshotModel(
            id=snapshot.id,
            volume_id=volume_id,
            name=snapshot.name,
            size_bytes=volume.size_bytes
        )
        try:
            self.db_session.add(db_snapshot)
            self.db_session.commit()
        except:
            self.db_session.rollback()
        
        return snapshot
    
    def get_snapshot(self, snapshot_id: str) -> Optional[Snapshot]:
        return self.snapshots.get(snapshot_id)
    
    def list_snapshots(self, volume_id: str) -> List[Snapshot]:
        return self.snapshot_manager.list_snapshots(volume_id)
    
    def delete_snapshot(self, snapshot_id: str) -> bool:
        if snapshot_id not in self.snapshots:
            return False
        
        snapshot = self.snapshots.pop(snapshot_id)
        self.snapshot_manager.delete_snapshot(snapshot_id)
        
        try:
            db_snapshot = self.db_session.query(SnapshotModel).filter_by(id=snapshot_id).first()
            if db_snapshot:
                self.db_session.delete(db_snapshot)
                self.db_session.commit()
        except:
            self.db_session.rollback()
        
        return True
    
    def create_target(self, volume_id: str, iqn: str = None, port: int = 3260) -> Optional[ISCSITarget]:
        volume = self.get_volume(volume_id)
        if not volume:
            return None
        
        target = self.targets.create_target(volume_id, iqn, port)
        return target
    
    def get_target(self, target_id: str) -> Optional[ISCSITarget]:
        return self.targets.get_target(target_id)
    
    def list_targets(self) -> List[ISCSITarget]:
        return self.targets.list_targets()
    
    def delete_target(self, target_id: str) -> bool:
        return self.targets.delete_target(target_id)
    
    def get_pool_stats(self, pool_id: str = DEFAULT_POOL) -> Optional[dict]:
        pool = self.pools.get(pool_id)
        if not pool:
            return None
        
        block_store = self.block_stores.get(pool_id)
        stats = pool.to_dict()
        if block_store:
            stats.update(block_store.to_dict())
        
        return stats
    
    def get_system_stats(self) -> dict:
        volume_stats = []
        for vol_id, vol in self.volumes.items():
            vol_dict = vol.to_dict()
            store = self.get_volume_store(vol_id)
            if store:
                vol_dict.update(store.to_dict())
            volume_stats.append(vol_dict)
        
        return {
            "volume_count": len(self.volumes),
            "snapshot_count": len(self.snapshots),
            "target_count": len(self.targets.targets),
            "session_count": len(self.sessions.sessions),
            "volumes": volume_stats,
            "pools": {pid: self.get_pool_stats(pid) for pid in self.pools.keys()},
        }
