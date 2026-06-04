import struct
from abc import ABC, abstractmethod
from common.constants import BLOCK_SIZE


class SCSICommandBase(ABC):
    def __init__(self, lun: int, task_tag: int):
        self.lun = lun
        self.task_tag = task_tag
    
    @abstractmethod
    def execute(self, volume) -> bytes:
        pass


class InquiryCommand(SCSICommandBase):
    def __init__(self, lun: int, task_tag: int, evpd: bool = False, page_code: int = 0, length: int = 96):
        super().__init__(lun, task_tag)
        self.evpd = evpd
        self.page_code = page_code
        self.length = length
    
    def execute(self, volume) -> bytes:
        inquiry_data = bytearray(96)
        inquiry_data[0] = 0x00
        inquiry_data[1] = 0x00
        inquiry_data[2] = 0x06
        inquiry_data[3] = 0x02
        inquiry_data[4] = 91
        inquiry_data[5:8] = b'STOR'
        inquiry_data[8:24] = b'iSCSI Volume    '
        inquiry_data[24:28] = b'1.00'
        return bytes(inquiry_data[:self.length])


class TestUnitReadyCommand(SCSICommandBase):
    def execute(self, volume) -> bytes:
        return b''


class ReadCapacityCommand(SCSICommandBase):
    def execute(self, volume) -> bytes:
        num_blocks = volume.size_bytes // BLOCK_SIZE
        return struct.pack('!II', num_blocks - 1, BLOCK_SIZE)


class Read10Command(SCSICommandBase):
    def __init__(self, lun: int, task_tag: int, lba: int, length: int):
        super().__init__(lun, task_tag)
        self.lba = lba
        self.length = length
    
    def execute(self, volume) -> bytes:
        data = b''
        for i in range(self.length):
            block_lba = self.lba + i
            if block_lba < volume.size_bytes // BLOCK_SIZE:
                phys_block = volume.lba_to_physical_block(block_lba)
                if phys_block is not None:
                    data += b'\x00' * BLOCK_SIZE
                else:
                    data += b'\x00' * BLOCK_SIZE
        return data


class Write10Command(SCSICommandBase):
    def __init__(self, lun: int, task_tag: int, lba: int, length: int, data: bytes):
        super().__init__(lun, task_tag)
        self.lba = lba
        self.length = length
        self.data = data
    
    def execute(self, volume) -> bytes:
        for i in range(self.length):
            block_lba = self.lba + i
            if block_lba < volume.size_bytes // BLOCK_SIZE:
                block_data = self.data[i*BLOCK_SIZE:(i+1)*BLOCK_SIZE]
                volume.write_block(block_lba, block_data)
        return b''


class ModeSenseCommand(SCSICommandBase):
    def __init__(self, lun: int, task_tag: int, page_code: int = 0, length: int = 64):
        super().__init__(lun, task_tag)
        self.page_code = page_code
        self.length = length
    
    def execute(self, volume) -> bytes:
        mode_data = bytearray(64)
        mode_data[0] = 0x3F
        mode_data[1] = 0x00
        mode_data[2] = 0x00
        mode_data[3] = 0x08
        return bytes(mode_data[:self.length])


class ReportLUNsCommand(SCSICommandBase):
    def __init__(self, lun: int, task_tag: int, length: int = 16):
        super().__init__(lun, task_tag)
        self.length = length
    
    def execute(self, volume) -> bytes:
        lun_data = struct.pack('!II', 8, 0)
        return lun_data.ljust(self.length, b'\x00')


class SCSICommandDispatcher:
    COMMAND_MAP = {
        0x00: TestUnitReadyCommand,
        0x12: InquiryCommand,
        0x1A: ModeSenseCommand,
        0x25: ReadCapacityCommand,
        0x28: Read10Command,
        0x2A: Write10Command,
        0xA0: ReportLUNsCommand,
    }
    
    @staticmethod
    def execute(opcode: int, lun: int, task_tag: int, **kwargs) -> bytes:
        cmd_class = SCSICommandDispatcher.COMMAND_MAP.get(opcode)
        if not cmd_class:
            return b'\x02'
        
        cmd = cmd_class(lun, task_tag, **kwargs)
        return cmd.execute(kwargs.get('volume'))
