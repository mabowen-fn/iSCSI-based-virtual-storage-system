import uuid
from typing import Dict, List, Optional
from common.constants import BLOCK_SIZE


class VirtualVolume:
    def __init__(self, volume_id: str, name: str, size_bytes: int, thin_provisioned: bool = True):
        self.id = volume_id or str(uuid.uuid4())[:8]
        self.name = name
        self.size_bytes = size_bytes
        self.thin_provisioned = thin_provisioned
        self.allocated_bytes = 0
        self.block_map: Dict[int, int] = {}
        self.snapshot_chain: List[str] = []
        self.parent_volume: Optional['VirtualVolume'] = None
        
    def lba_to_physical_block(self, lba: int) -> Optional[int]:
        if lba in self.block_map:
            return self.block_map[lba]
        if self.parent_volume:
            return self.parent_volume.lba_to_physical_block(lba)
        return None
    
    def allocate_block(self, lba: int, physical_block: int):
        self.block_map[lba] = physical_block
        self.allocated_bytes += BLOCK_SIZE
    
    def write_block(self, lba: int, data: bytes) -> int:
        if lba >= self.size_bytes // BLOCK_SIZE:
            raise ValueError(f"LBA {lba} exceeds volume capacity")
        
        physical_block = max(self.block_map.values()) + 1 if self.block_map else 0
        self.allocate_block(lba, physical_block)
        return physical_block
    
    def get_capacity(self) -> int:
        return self.size_bytes
    
    def get_allocated(self) -> int:
        return self.allocated_bytes
    
    def get_free(self) -> int:
        return self.size_bytes - self.allocated_bytes
    
    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "size_bytes": self.size_bytes,
            "allocated_bytes": self.allocated_bytes,
            "free_bytes": self.get_free(),
            "thin_provisioned": self.thin_provisioned,
            "block_count": len(self.block_map),
        }
