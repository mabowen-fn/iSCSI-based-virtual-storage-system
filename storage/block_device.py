from pathlib import Path
from typing import Optional


class BlockDevice:
    def __init__(self, path: str, size_bytes: int):
        self.path = Path(path)
        self.size_bytes = size_bytes
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._ensure_device()
    
    def _ensure_device(self):
        if not self.path.exists():
            with open(self.path, "wb") as f:
                f.truncate(self.size_bytes)
    
    def read(self, offset: int, length: int) -> bytes:
        with open(self.path, "rb") as f:
            f.seek(offset)
            return f.read(length)
    
    def write(self, offset: int, data: bytes) -> int:
        with open(self.path, "r+b") as f:
            f.seek(offset)
            f.write(data)
        return len(data)
    
    def read_block(self, block_id: int, block_size: int = 4096) -> bytes:
        offset = block_id * block_size
        return self.read(offset, block_size)
    
    def write_block(self, block_id: int, data: bytes, block_size: int = 4096) -> int:
        offset = block_id * block_size
        return self.write(offset, data)
    
    def get_size(self) -> int:
        return self.path.stat().st_size
    
    def sync(self):
        import os
        fd = os.open(str(self.path), os.O_RDONLY)
        os.fsync(fd)
        os.close(fd)
    
    def close(self):
        self.sync()
