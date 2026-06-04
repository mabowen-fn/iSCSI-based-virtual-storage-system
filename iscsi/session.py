import uuid
from datetime import datetime
from typing import Dict, Optional, List


class Session:
    def __init__(self, session_id: str, initiator_name: str, target_name: str):
        self.session_id = session_id or str(uuid.uuid4())[:8]
        self.initiator_name = initiator_name
        self.target_name = target_name
        self.session_type = "Normal"
        self.created_at = datetime.utcnow()
        self.last_activity = datetime.utcnow()
        self.cmd_sn = 0
        self.exp_stat_sn = 0
        self.max_connections = 1
        self.connections: Dict[int, object] = {}
        self.authenticated = False
    
    def get_next_cmd_sn(self) -> int:
        self.cmd_sn += 1
        return self.cmd_sn
    
    def update_activity(self):
        self.last_activity = datetime.utcnow()
    
    def is_active(self, timeout_seconds: int = 300) -> bool:
        delta = (datetime.utcnow() - self.last_activity).total_seconds()
        return delta < timeout_seconds
    
    def to_dict(self) -> dict:
        return {
            "session_id": self.session_id,
            "initiator_name": self.initiator_name,
            "target_name": self.target_name,
            "session_type": self.session_type,
            "created_at": self.created_at.isoformat(),
            "authenticated": self.authenticated,
            "cmd_sn": self.cmd_sn,
            "connection_count": len(self.connections),
        }


class SessionManager:
    def __init__(self):
        self.sessions: Dict[str, Session] = {}
    
    def create_session(self, initiator_name: str, target_name: str) -> Session:
        session = Session(str(uuid.uuid4())[:8], initiator_name, target_name)
        self.sessions[session.session_id] = session
        return session
    
    def get_session(self, session_id: str) -> Optional[Session]:
        return self.sessions.get(session_id)
    
    def delete_session(self, session_id: str) -> bool:
        if session_id in self.sessions:
            del self.sessions[session_id]
            return True
        return False
    
    def list_sessions(self) -> List[Session]:
        return list(self.sessions.values())
    
    def get_active_sessions(self, timeout_seconds: int = 300) -> List[Session]:
        return [s for s in self.sessions.values() if s.is_active(timeout_seconds)]
    
    def authenticate_session(self, session_id: str) -> bool:
        session = self.get_session(session_id)
        if session:
            session.authenticated = True
            return True
        return False
    
    def cleanup_expired_sessions(self, timeout_seconds: int = 300):
        expired = [s.session_id for s in self.sessions.values() if not s.is_active(timeout_seconds)]
        for sid in expired:
            self.delete_session(sid)
