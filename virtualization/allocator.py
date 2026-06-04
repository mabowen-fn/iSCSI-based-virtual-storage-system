from typing import Dict, Set
from common.constants import BLOCK_SIZE, DATA_DIR


class BlockAllocator:
    def __init__(self, total_blocks: int):
        self.total_blocks = total_blocks
        self.allocated_blocks: Set[int] = set()
        self.free_blocks: Set[int] = set(range(total_blocks))
        self.next_block = 0
    
    def allocate(self, count: int = 1) -> list:
        if count > len(self.free_blocks):
            raise ValueError(f"Not enough free blocks: {len(self.free_blocks)} < {count}")
        
        allocated = []
        for _ in range(count):
            block = self.next_free_block()
            self.allocated_blocks.add(block)
            self.free_blocks.discard(block)
            allocated.append(block)
        
        return allocated
    
    def next_free_block(self) -> int:
        while self.next_block in self.allocated_blocks:
            self.next_block += 1
            if self.next_block >= self.total_blocks:
                self.next_block = 0
        return self.next_block
    
    def deallocate(self, block: int):
        if block in self.allocated_blocks:
            self.allocated_blocks.discard(block)
            self.free_blocks.add(block)
    
    def is_allocated(self, block: int) -> bool:
        return block in self.allocated_blocks
    
    def get_free_space(self) -> int:
        return len(self.free_blocks) * BLOCK_SIZE
    
    def get_allocated_space(self) -> int:
        return len(self.allocated_blocks) * BLOCK_SIZE


class ThinAllocator:
    def __init__(self, pool_size_bytes: int):
        self.pool_size_bytes = pool_size_bytes
        self.total_blocks = pool_size_bytes // BLOCK_SIZE
        self.allocator = BlockAllocator(self.total_blocks)
        self.block_storage: Dict[int, bytes] = {}
        
        DATA_DIR.mkdir(parents=True, exist_ok=True)
    
    def allocate_blocks(self, count: int) -> list:
        return self.allocator.allocate(count)
    
    def write_block(self, block_id: int, data: bytes):
        if len(data) > BLOCK_SIZE:
            raise ValueError(f"Data exceeds block size: {len(data)} > {BLOCK_SIZE}")
        self.block_storage[block_id] = data.ljust(BLOCK_SIZE, b'\x00')
    
    def read_block(self, block_id: int) -> bytes:
        return self.block_storage.get(block_id, b'\x00' * BLOCK_SIZE)
    
    def get_free_space(self) -> int:
        return self.allocator.get_free_space()
    
    def get_allocated_space(self) -> int:
        return self.allocator.get_allocated_space()
