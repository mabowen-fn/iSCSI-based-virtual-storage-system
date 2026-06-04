from typing import Dict, Optional, Tuple
from common.constants import BLOCK_SIZE
import uuid


class Snapshot:
    def __init__(self, snapshot_id: str, volume_id: str, name: str, size_bytes: int):
        self.id = snapshot_id or str(uuid.uuid4())[:8]
        self.volume_id = volume_id
        self.name = name
        self.size_bytes = size_bytes
        self.block_map: Dict[int, int] = {}
        self.original_map: Dict[int, int] = {}
    
    def set_original_map(self, block_map: Dict[int, int]):
        self.original_map = block_map.copy()
        self.block_map = block_map.copy()
    
    def get_block_mapping(self, lba: int) -> Optional[int]:
        return self.block_map.get(lba)
    
    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "volume_id": self.volume_id,
            "name": self.name,
            "size_bytes": self.size_bytes,
            "block_count": len(self.block_map),
        }


class SnapshotManager:
    def __init__(self):
        self.snapshots: Dict[str, Snapshot] = {}
        self.snapshot_chains: Dict[str, list] = {}
    
    def create_snapshot(self, volume_id: str, volume_block_map: Dict[int, int], name: str = None, size_bytes: int = 0) -> Snapshot:
        snapshot_id = str(uuid.uuid4())[:8]
        snapshot_name = name or f"snapshot-{snapshot_id}"
        
        snapshot = Snapshot(snapshot_id, volume_id, snapshot_name, size_bytes)
        snapshot.set_original_map(volume_block_map)
        
        self.snapshots[snapshot_id] = snapshot
        
        if volume_id not in self.snapshot_chains:
            self.snapshot_chains[volume_id] = []
        self.snapshot_chains[volume_id].append(snapshot_id)
        
        return snapshot
    
    def get_snapshot(self, snapshot_id: str) -> Optional[Snapshot]:
        return self.snapshots.get(snapshot_id)
    
    def list_snapshots(self, volume_id: str) -> list:
        chain = self.snapshot_chains.get(volume_id, [])
        return [self.snapshots[sid] for sid in chain if sid in self.snapshots]
    
    def delete_snapshot(self, snapshot_id: str) -> bool:
        if snapshot_id not in self.snapshots:
            return False
        
        snapshot = self.snapshots.pop(snapshot_id)
        
        for volume_id, chain in self.snapshot_chains.items():
            if snapshot_id in chain:
                chain.remove(snapshot_id)
        
        return True
    
    def get_block_for_lba(self, snapshot_id: str, lba: int) -> Optional[int]:
        snapshot = self.get_snapshot(snapshot_id)
        if not snapshot:
            return None
        return snapshot.get_block_mapping(lba)
    
    def update_block_map_on_write(self, volume_id: str, lba: int, new_physical_block: int):
        chain = self.snapshot_chains.get(volume_id, [])
        for snapshot_id in chain:
            snapshot = self.snapshots.get(snapshot_id)
            if snapshot and lba not in snapshot.block_map:
                snapshot.block_map[lba] = snapshot.original_map.get(lba)
