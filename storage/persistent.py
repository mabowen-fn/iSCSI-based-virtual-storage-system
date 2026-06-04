import os
import struct
from pathlib import Path
from typing import Dict, Optional
from common.constants import BLOCK_SIZE, DATA_DIR


class BlockStore:
    """Persistent block storage backend - maps logical blocks to physical storage."""
    
    def __init__(self, pool_id: str, size_bytes: int):
        self.pool_id = pool_id
        self.size_bytes = size_bytes
        self.total_blocks = size_bytes // BLOCK_SIZE
        self.pool_dir = DATA_DIR / "pools" / pool_id
        self.pool_dir.mkdir(parents=True, exist_ok=True)
        
        self.data_file = self.pool_dir / "data.bin"
        self.metadata_file = self.pool_dir / "metadata.bin"
        
        self._ensure_storage()
        self.block_bitmap: Dict[int, bool] = {}
        self._load_metadata()
    
    def _ensure_storage(self):
        if not self.data_file.exists():
            with open(self.data_file, "wb") as f:
                f.truncate(self.size_bytes)
        
        if not self.metadata_file.exists():
            with open(self.metadata_file, "wb") as f:
                bitmap = bytearray(self.total_blocks // 8 + 1)
                f.write(bitmap)
    
    def _load_metadata(self):
        if self.metadata_file.exists():
            with open(self.metadata_file, "rb") as f:
                bitmap_data = f.read()
                for i, byte in enumerate(bitmap_data):
                    for bit in range(8):
                        block_id = i * 8 + bit
                        if block_id < self.total_blocks:
                            self.block_bitmap[block_id] = bool(byte & (1 << bit))
    
    def _save_metadata(self):
        bitmap = bytearray(self.total_blocks // 8 + 1)
        for block_id, allocated in self.block_bitmap.items():
            if allocated:
                byte_idx = block_id // 8
                bit_idx = block_id % 8
                bitmap[byte_idx] |= (1 << bit_idx)
        
        with open(self.metadata_file, "wb") as f:
            f.write(bitmap)
    
    def read_block(self, block_id: int) -> bytes:
        if block_id < 0 or block_id >= self.total_blocks:
            raise ValueError(f"Invalid block ID: {block_id}")
        
        offset = block_id * BLOCK_SIZE
        with open(self.data_file, "rb") as f:
            f.seek(offset)
            return f.read(BLOCK_SIZE)
    
    def write_block(self, block_id: int, data: bytes) -> int:
        if block_id < 0 or block_id >= self.total_blocks:
            raise ValueError(f"Invalid block ID: {block_id}")
        
        if len(data) > BLOCK_SIZE:
            raise ValueError(f"Data too large for block: {len(data)} > {BLOCK_SIZE}")
        
        padded_data = data.ljust(BLOCK_SIZE, b'\x00')
        offset = block_id * BLOCK_SIZE
        
        with open(self.data_file, "r+b") as f:
            f.seek(offset)
            f.write(padded_data)
        
        self.block_bitmap[block_id] = True
        self._save_metadata()
        
        return len(padded_data)
    
    def allocate_block(self, block_id: int) -> bool:
        if block_id < 0 or block_id >= self.total_blocks:
            return False
        
        self.block_bitmap[block_id] = True
        self._save_metadata()
        return True
    
    def deallocate_block(self, block_id: int) -> bool:
        if block_id < 0 or block_id >= self.total_blocks:
            return False
        
        self.block_bitmap[block_id] = False
        self._save_metadata()
        return True
    
    def is_allocated(self, block_id: int) -> bool:
        return self.block_bitmap.get(block_id, False)
    
    def get_allocated_count(self) -> int:
        return sum(1 for allocated in self.block_bitmap.values() if allocated)
    
    def get_free_blocks(self) -> int:
        return self.total_blocks - self.get_allocated_count()
    
    def sync(self):
        with open(self.data_file, "rb") as f:
            os.fsync(f.fileno())
    
    def to_dict(self) -> dict:
        return {
            "pool_id": self.pool_id,
            "total_blocks": self.total_blocks,
            "allocated_blocks": self.get_allocated_count(),
            "free_blocks": self.get_free_blocks(),
            "total_bytes": self.size_bytes,
            "data_file": str(self.data_file),
            "metadata_file": str(self.metadata_file),
        }


class VolumeBlockStore:
    """Per-volume block store with LBA-to-physical block mapping."""
    
    def __init__(self, volume_id: str, size_bytes: int, pool_store: BlockStore):
        self.volume_id = volume_id
        self.size_bytes = size_bytes
        self.total_blocks = size_bytes // BLOCK_SIZE
        self.pool_store = pool_store
        
        self.volume_dir = DATA_DIR / "volumes" / volume_id
        self.volume_dir.mkdir(parents=True, exist_ok=True)
        
        self.lba_map_file = self.volume_dir / "lba_map.bin"
        self.lba_map: Dict[int, int] = {}
        
        self._load_lba_map()
    
    def _load_lba_map(self):
        if self.lba_map_file.exists():
            with open(self.lba_map_file, "rb") as f:
                while True:
                    data = f.read(8)
                    if not data:
                        break
                    lba, phys_block = struct.unpack("!II", data)
                    self.lba_map[lba] = phys_block
    
    def _save_lba_map(self):
        with open(self.lba_map_file, "wb") as f:
            for lba, phys_block in sorted(self.lba_map.items()):
                f.write(struct.pack("!II", lba, phys_block))
    
    def read_block(self, lba: int) -> bytes:
        if lba < 0 or lba >= self.total_blocks:
            return b'\x00' * BLOCK_SIZE
        
        phys_block = self.lba_map.get(lba)
        if phys_block is None:
            return b'\x00' * BLOCK_SIZE
        
        return self.pool_store.read_block(phys_block)
    
    def write_block(self, lba: int, data: bytes) -> int:
        if lba < 0 or lba >= self.total_blocks:
            raise ValueError(f"Invalid LBA: {lba}")
        
        if lba not in self.lba_map:
            free_blocks = self.pool_store.get_free_blocks()
            if free_blocks == 0:
                raise ValueError("No free blocks in pool")
            
            phys_block = self._find_free_physical_block()
            if phys_block is None:
                raise ValueError("Cannot allocate physical block")
            
            self.pool_store.allocate_block(phys_block)
            self.lba_map[lba] = phys_block
        
        phys_block = self.lba_map[lba]
        bytes_written = self.pool_store.write_block(phys_block, data)
        self._save_lba_map()
        
        return bytes_written
    
    def _find_free_physical_block(self) -> Optional[int]:
        used_blocks = set(self.lba_map.values())
        for block_id in range(self.pool_store.total_blocks):
            if not self.pool_store.is_allocated(block_id):
                return block_id
        return None
    
    def get_block_mapping(self, lba: int) -> Optional[int]:
        return self.lba_map.get(lba)
    
    def to_dict(self) -> dict:
        return {
            "volume_id": self.volume_id,
            "total_blocks": self.total_blocks,
            "mapped_blocks": len(self.lba_map),
            "volume_dir": str(self.volume_dir),
        }
