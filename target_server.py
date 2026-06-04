import asyncio
import logging
from typing import Dict, Optional
from virtualization.manager import VirtualizationManager
from iscsi.transport import ISCSITransport
from iscsi.command import SCSICommandDispatcher
from common.constants import BLOCK_SIZE

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class ISCSITargetServer:
    """Standalone iSCSI target server with storage backend."""
    
    def __init__(self, host: str = "0.0.0.0", port: int = 3260, pool_size_bytes: int = 1_000_000_000):
        self.host = host
        self.port = port
        self.manager = VirtualizationManager(pool_size_bytes)
        self.transport = ISCSITransport(host, port)
        self.active_luns: Dict[str, str] = {}
    
    async def start(self):
        """Start iSCSI target server."""
        logger.info(f"Starting iSCSI target on {self.host}:{self.port}")
        
        try:
            await self.transport.start(self._handle_scsi_command)
        except KeyboardInterrupt:
            logger.info("Shutting down...")
            await self.transport.stop()
        except Exception as e:
            logger.error(f"Server error: {e}")
            raise
    
    async def _handle_scsi_command(self, opcode: int, lun: int, lba: int, length: int) -> bytes:
        """Execute SCSI command and return response data."""
        try:
            lun_name = self.active_luns.get(str(lun))
            if not lun_name:
                return b'\x02'
            
            volume = self.manager.get_volume(lun_name)
            if not volume:
                return b'\x02'
            
            if opcode == 0x12:
                return self._inquiry(volume)
            elif opcode == 0x25:
                return self._read_capacity(volume)
            elif opcode == 0x28:
                return await self._read_10(volume, lba, length)
            elif opcode == 0x2A:
                return await self._write_10(volume, lba, length)
            elif opcode == 0x1A:
                return self._mode_sense(volume)
            elif opcode == 0xA0:
                return self._report_luns()
            elif opcode == 0x00:
                return b''
            else:
                logger.warning(f"Unsupported command: 0x{opcode:02x}")
                return b'\x02'
        except Exception as e:
            logger.error(f"Command execution error: {e}")
            return b'\x02'
    
    def _inquiry(self, volume) -> bytes:
        """INQUIRY command."""
        data = bytearray(96)
        data[0] = 0x00
        data[1] = 0x00
        data[2] = 0x06
        data[3] = 0x02
        data[4] = 91
        data[5:8] = b'STOR'
        data[8:24] = b'iSCSI Volume    '
        data[24:28] = b'1.00'
        return bytes(data)
    
    def _read_capacity(self, volume) -> bytes:
        """READ_CAPACITY(10) command."""
        num_blocks = volume.size_bytes // BLOCK_SIZE
        import struct
        return struct.pack('!II', num_blocks - 1, BLOCK_SIZE)
    
    async def _read_10(self, volume, lba: int, length: int) -> bytes:
        """READ(10) command."""
        data = b''
        for i in range(length):
            try:
                block_data = self.manager.read_block(volume.id, lba + i)
                data += block_data
            except:
                data += b'\x00' * BLOCK_SIZE
        return data
    
    async def _write_10(self, volume, lba: int, length: int) -> bytes:
        """WRITE(10) command - receives data in payload."""
        return b''
    
    def _mode_sense(self, volume) -> bytes:
        """MODE_SENSE command."""
        data = bytearray(64)
        data[0] = 0x3F
        data[1] = 0x00
        data[2] = 0x00
        data[3] = 0x08
        return bytes(data)
    
    def _report_luns(self) -> bytes:
        """REPORT_LUNS command."""
        import struct
        lun_data = struct.pack('!II', 8, 0)
        return lun_data.ljust(16, b'\x00')
    
    def add_volume_to_target(self, volume_id: str, lun: int = 0) -> bool:
        """Register volume for export."""
        volume = self.manager.get_volume(volume_id)
        if not volume:
            return False
        
        self.active_luns[str(lun)] = volume_id
        logger.info(f"Volume {volume_id} exported as LUN {lun}")
        return True
    
    def remove_volume_from_target(self, lun: int) -> bool:
        """Unregister volume."""
        if str(lun) in self.active_luns:
            del self.active_luns[str(lun)]
            return True
        return False


async def main():
    """Run iSCSI target server."""
    server = ISCSITargetServer(pool_size_bytes=104857600)
    
    vol = server.manager.create_volume("test-vol", 10485760)
    server.add_volume_to_target(vol.id, lun=0)
    logger.info(f"Created volume: {vol.id}")
    
    await server.start()


if __name__ == "__main__":
    asyncio.run(main())
