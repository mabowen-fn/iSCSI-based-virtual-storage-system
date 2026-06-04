import uuid
from datetime import datetime
from typing import Dict, Optional, List
from common.constants import TARGET_PREFIX, ISCSI_LOGIN_STATUS_SUCCESS


class ISCSITarget:
    def __init__(self, target_id: str, iqn: str, volume_id: str, port: int = 3260):
        self.target_id = target_id or str(uuid.uuid4())[:8]
        self.iqn = iqn or f"{TARGET_PREFIX}:{target_id}"
        self.volume_id = volume_id
        self.port = port
        self.enabled = True
        self.created_at = datetime.utcnow()
        self.sessions: Dict[str, object] = {}
        self.portal_groups: List[str] = ["1"]
    
    def add_session(self, session_id: str, session: object) -> bool:
        if len(self.sessions) >= 128:
            return False
        self.sessions[session_id] = session
        return True
    
    def remove_session(self, session_id: str) -> bool:
        if session_id in self.sessions:
            del self.sessions[session_id]
            return True
        return False
    
    def get_session_count(self) -> int:
        return len(self.sessions)
    
    def is_online(self) -> bool:
        return self.enabled
    
    def enable(self):
        self.enabled = True
    
    def disable(self):
        self.enabled = False
    
    def export(self) -> dict:
        return {
            "target_id": self.target_id,
            "iqn": self.iqn,
            "volume_id": self.volume_id,
            "port": self.port,
            "status": "online" if self.enabled else "offline",
            "session_count": len(self.sessions),
            "created_at": self.created_at.isoformat(),
            "portal_groups": self.portal_groups,
        }
    
    def to_dict(self) -> dict:
        return self.export()


class TargetManager:
    def __init__(self):
        self.targets: Dict[str, ISCSITarget] = {}
    
    def create_target(self, volume_id: str, iqn: str = None, port: int = 3260) -> ISCSITarget:
        target_id = str(uuid.uuid4())[:8]
        target = ISCSITarget(target_id, iqn, volume_id, port)
        self.targets[target_id] = target
        return target
    
    def get_target(self, target_id: str) -> Optional[ISCSITarget]:
        return self.targets.get(target_id)
    
    def get_target_by_iqn(self, iqn: str) -> Optional[ISCSITarget]:
        for target in self.targets.values():
            if target.iqn == iqn:
                return target
        return None
    
    def delete_target(self, target_id: str) -> bool:
        if target_id in self.targets:
            del self.targets[target_id]
            return True
        return False
    
    def list_targets(self) -> List[ISCSITarget]:
        return list(self.targets.values())
    
    def list_targets_for_volume(self, volume_id: str) -> List[ISCSITarget]:
        return [t for t in self.targets.values() if t.volume_id == volume_id]
    
    def enable_target(self, target_id: str) -> bool:
        target = self.get_target(target_id)
        if target:
            target.enable()
            return True
        return False
    
    def disable_target(self, target_id: str) -> bool:
        target = self.get_target(target_id)
        if target:
            target.disable()
            return True
        return False
