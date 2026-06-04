from typing import Dict
from common.constants import BLOCK_SIZE


class ThinPool:
    def __init__(self, pool_id: str, total_bytes: int):
        self.pool_id = pool_id
        self.total_bytes = total_bytes
        self.allocated_bytes = 0
        self.volumes: Dict[str, int] = {}
    
    def reserve(self, volume_id: str, size_bytes: int) -> bool:
        if self.allocated_bytes + size_bytes > self.total_bytes:
            return False
        
        self.volumes[volume_id] = size_bytes
        self.allocated_bytes += size_bytes
        return True
    
    def release(self, volume_id: str) -> bool:
        if volume_id not in self.volumes:
            return False
        
        self.allocated_bytes -= self.volumes.pop(volume_id)
        return True
    
    def get_free_space(self) -> int:
        return self.total_bytes - self.allocated_bytes
    
    def get_allocated_space(self) -> int:
        return self.allocated_bytes
    
    def get_utilization_percent(self) -> float:
        return (self.allocated_bytes / self.total_bytes) * 100 if self.total_bytes > 0 else 0
    
    def can_allocate(self, size_bytes: int) -> bool:
        return (self.allocated_bytes + size_bytes) <= self.total_bytes
    
    def get_volume_usage(self, volume_id: str) -> int:
        return self.volumes.get(volume_id, 0)
    
    def to_dict(self) -> dict:
        return {
            "pool_id": self.pool_id,
            "total_bytes": self.total_bytes,
            "allocated_bytes": self.allocated_bytes,
            "free_bytes": self.get_free_space(),
            "utilization_percent": self.get_utilization_percent(),
            "volume_count": len(self.volumes),
        }
