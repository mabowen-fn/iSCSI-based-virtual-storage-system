import struct
from enum import IntEnum
from typing import Optional, Tuple


class OpCode(IntEnum):
    NOP_OUT = 0x00
    TASK_MGT_FUNC = 0x04
    SCSI_CMD = 0x01
    SCSI_RESPONSE = 0x21
    TASK_MGT_RESPONSE = 0x22
    LOGIN_REQUEST = 0x03
    LOGIN_RESPONSE = 0x23
    TEXT_REQUEST = 0x04
    TEXT_RESPONSE = 0x24
    LOGOUT_REQUEST = 0x06
    LOGOUT_RESPONSE = 0x26
    NOP_IN = 0x20
    SCSI_DATA_IN = 0x25
    ASYNC_MESSAGE = 0x32


class PDU:
    def __init__(self, opcode: int, final: bool = True, immediate: bool = False):
        self.opcode = opcode
        self.final = final
        self.immediate = immediate
        self.task_tag = 0
        self.cmd_sn = 0
        self.exp_stat_sn = 0
        self.data_segment = b''
    
    def serialize(self) -> bytes:
        header = struct.pack(
            '!BBHIIIIII',
            self.opcode | (self.final << 7) | (self.immediate << 6),
            0,
            0,
            len(self.data_segment),
            self.task_tag,
            self.cmd_sn,
            self.exp_stat_sn,
            0,
            0
        )
        return header + self.data_segment
    
    @staticmethod
    def deserialize(data: bytes) -> 'PDU':
        if len(data) < 48:
            raise ValueError("PDU too short")
        
        header = data[:48]
        opcode_byte, _, _, data_len, task_tag, cmd_sn, exp_stat_sn, _, _ = struct.unpack(
            '!BBHIIIIII', header
        )
        
        opcode = opcode_byte & 0x3F
        final = bool(opcode_byte & 0x80)
        immediate = bool(opcode_byte & 0x40)
        
        pdu = PDU(opcode, final, immediate)
        pdu.task_tag = task_tag
        pdu.cmd_sn = cmd_sn
        pdu.exp_stat_sn = exp_stat_sn
        pdu.data_segment = data[48:48+data_len] if data_len > 0 else b''
        
        return pdu


class SCSICommand:
    def __init__(self, opcode: int, lun: int, lba: int, length: int):
        self.opcode = opcode
        self.lun = lun
        self.lba = lba
        self.length = length
    
    def serialize(self) -> bytes:
        cmd = struct.pack(
            '!BBHIIHI',
            self.opcode,
            0,
            self.lun,
            0,
            self.lba,
            0,
            self.length,
            0
        )
        return cmd
    
    @staticmethod
    def deserialize(data: bytes) -> 'SCSICommand':
        if len(data) < 16:
            raise ValueError("SCSI command too short")
        
        opcode, _, lun, _, lba, _, length, _ = struct.unpack(
            '!BBHIIHI', data[:16]
        )
        return SCSICommand(opcode, lun, lba, length)


class SCSIResponse:
    def __init__(self, status: int, residual_count: int = 0):
        self.status = status
        self.residual_count = residual_count
    
    def serialize(self) -> bytes:
        return struct.pack(
            '!BBHII',
            0x21,
            self.status,
            0,
            0,
            self.residual_count
        )
