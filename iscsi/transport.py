import asyncio
import struct
import logging
from typing import Optional, Callable
from iscsi.protocol import PDU, OpCode, SCSICommand, SCSIResponse
from iscsi.session import Session

logger = logging.getLogger(__name__)


class ISCSIConnection:
    """Handles a single iSCSI connection (RFC 3720)."""
    
    def __init__(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter, target_name: str):
        self.reader = reader
        self.writer = writer
        self.target_name = target_name
        self.session: Optional[Session] = None
        self.initiator_name = None
        self.connection_id = 0
        self.cmd_sn = 0
        self.exp_stat_sn = 0
        self.running = True
    
    async def login(self) -> bool:
        """Handle iSCSI login negotiation."""
        try:
            pdu_data = await self.reader.readexactly(48)
            login_pdu = PDU.deserialize(pdu_data)
            
            if login_pdu.opcode != OpCode.LOGIN_REQUEST:
                logger.error(f"Expected LOGIN_REQUEST, got {login_pdu.opcode}")
                return False
            
            text_data = login_pdu.data_segment.decode('utf-8', errors='ignore')
            self._parse_login_keys(text_data)
            
            response = self._build_login_response()
            self.writer.write(response)
            await self.writer.drain()
            
            return True
        except Exception as e:
            logger.error(f"Login failed: {e}")
            return False
    
    def _parse_login_keys(self, text: str):
        """Parse iSCSI key=value pairs from login text."""
        for line in text.split('\0'):
            if '=' in line:
                key, value = line.split('=', 1)
                if key == 'InitiatorName':
                    self.initiator_name = value
                elif key == 'SessionType':
                    pass
    
    def _build_login_response(self) -> bytes:
        """Build LOGIN_RESPONSE PDU."""
        response_text = f"TargetName={self.target_name}\0".encode('utf-8')
        
        pdu = PDU(OpCode.LOGIN_RESPONSE, final=True)
        pdu.data_segment = response_text
        
        header = struct.pack(
            '!BBHIIIIII',
            OpCode.LOGIN_RESPONSE | 0x80,
            0,
            0,
            len(response_text),
            0,
            0,
            0,
            0,
            0
        )
        return header + response_text
    
    async def handle_command(self, command_handler: Callable) -> bool:
        """Receive and process iSCSI commands."""
        try:
            pdu_data = await asyncio.wait_for(self.reader.readexactly(48), timeout=30.0)
            pdu = PDU.deserialize(pdu_data)
            
            if pdu.opcode == OpCode.LOGOUT_REQUEST:
                self.running = False
                return False
            
            if pdu.opcode == OpCode.SCSI_CMD:
                await self._handle_scsi_command(pdu, command_handler)
            
            return True
        except asyncio.TimeoutError:
            logger.debug("Command receive timeout")
            return False
        except Exception as e:
            logger.error(f"Command handling error: {e}")
            return False
    
    async def _handle_scsi_command(self, pdu: PDU, command_handler: Callable):
        """Process SCSI command PDU."""
        try:
            cmd_data = pdu.data_segment
            if len(cmd_data) < 16:
                return
            
            opcode, flags, lun, _, lba, _, length, _ = struct.unpack(
                '!BBHIIHI', cmd_data[:16]
            )
            
            response_data = await command_handler(opcode, lun, lba, length)
            
            response_header = struct.pack(
                '!BBHIIIIII',
                OpCode.SCSI_RESPONSE | 0x80,
                0,
                0,
                len(response_data),
                pdu.task_tag,
                pdu.cmd_sn,
                0,
                0,
                0
            )
            
            self.writer.write(response_header + response_data)
            await self.writer.drain()
        except Exception as e:
            logger.error(f"SCSI command error: {e}")
    
    async def close(self):
        """Close connection."""
        self.running = False
        self.writer.close()
        await self.writer.wait_closed()


class ISCSITransport:
    """iSCSI network transport - listens for connections."""
    
    def __init__(self, host: str = "0.0.0.0", port: int = 3260):
        self.host = host
        self.port = port
        self.target_name = "iqn.2026.local.storage:default"
        self.connections = {}
        self.server = None
        self.running = False
    
    async def start(self, command_handler: Callable):
        """Start listening for iSCSI connections."""
        self.running = True
        try:
            self.server = await asyncio.start_server(
                lambda r, w: self._handle_connection(r, w, command_handler),
                self.host,
                self.port
            )
            
            addr = self.server.sockets[0].getsockname()
            logger.info(f"iSCSI target listening on {addr[0]}:{addr[1]}")
            
            async with self.server:
                await self.server.serve_forever()
        except Exception as e:
            logger.error(f"iSCSI transport error: {e}")
            self.running = False
    
    async def _handle_connection(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter, command_handler: Callable):
        """Handle new client connection."""
        addr = writer.get_extra_info('peername')
        logger.info(f"New connection from {addr}")
        
        conn = ISCSIConnection(reader, writer, self.target_name)
        self.connections[addr] = conn
        
        try:
            if not await conn.login():
                logger.warning(f"Login failed for {addr}")
                return
            
            logger.info(f"Client {conn.initiator_name} logged in")
            
            while conn.running:
                if not await conn.handle_command(command_handler):
                    break
        except Exception as e:
            logger.error(f"Connection error: {e}")
        finally:
            await conn.close()
            del self.connections[addr]
            logger.info(f"Connection closed: {addr}")
    
    async def stop(self):
        """Stop listening."""
        self.running = False
        if self.server:
            self.server.close()
            await self.server.wait_closed()
        
        for conn in list(self.connections.values()):
            await conn.close()
