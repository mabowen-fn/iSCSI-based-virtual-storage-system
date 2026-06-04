from sqlalchemy import create_engine, Column, String, Integer, LargeBinary, DateTime, Float, Boolean, ForeignKey
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from datetime import datetime
from common.constants import METADATA_DB

METADATA_DB.parent.mkdir(parents=True, exist_ok=True)

engine = create_engine(f"sqlite:///{METADATA_DB}", echo=False)
Session = sessionmaker(bind=engine)
Base = declarative_base()


class VolumeModel(Base):
    __tablename__ = "volumes"
    
    id = Column(String(64), primary_key=True)
    name = Column(String(255), nullable=False, unique=True)
    size_bytes = Column(Integer, nullable=False)
    thin_provisioned = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    pool_id = Column(String(64), ForeignKey("storage_pools.id"))
    parent_id = Column(String(64), ForeignKey("volumes.id"), nullable=True)
    allocated_bytes = Column(Integer, default=0)
    
    snapshots = relationship("SnapshotModel", back_populates="volume", foreign_keys="SnapshotModel.volume_id")
    parent = relationship("VolumeModel", remote_side=[id], backref="children")
    block_maps = relationship("BlockMapModel", back_populates="volume")


class SnapshotModel(Base):
    __tablename__ = "snapshots"
    
    id = Column(String(64), primary_key=True)
    volume_id = Column(String(64), ForeignKey("volumes.id"), nullable=False)
    name = Column(String(255), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    size_bytes = Column(Integer, nullable=False)
    
    volume = relationship("VolumeModel", back_populates="snapshots", foreign_keys=[volume_id])
    block_maps = relationship("BlockMapModel", back_populates="snapshot")


class BlockMapModel(Base):
    __tablename__ = "block_maps"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    volume_id = Column(String(64), ForeignKey("volumes.id"), nullable=True)
    snapshot_id = Column(String(64), ForeignKey("snapshots.id"), nullable=True)
    lba = Column(Integer, nullable=False)
    physical_block = Column(Integer, nullable=False)
    
    volume = relationship("VolumeModel", back_populates="block_maps")
    snapshot = relationship("SnapshotModel", back_populates="block_maps")


class StoragePoolModel(Base):
    __tablename__ = "storage_pools"
    
    id = Column(String(64), primary_key=True)
    name = Column(String(255), nullable=False, unique=True)
    total_bytes = Column(Integer, nullable=False)
    allocated_bytes = Column(Integer, default=0)
    block_size = Column(Integer, default=4096)
    created_at = Column(DateTime, default=datetime.utcnow)


class SessionModel(Base):
    __tablename__ = "sessions"
    
    id = Column(String(64), primary_key=True)
    initiator_name = Column(String(255), nullable=False)
    target_name = Column(String(255), nullable=False)
    session_type = Column(String(32))
    created_at = Column(DateTime, default=datetime.utcnow)
    last_activity = Column(DateTime, default=datetime.utcnow)


class TargetModel(Base):
    __tablename__ = "targets"
    
    id = Column(String(64), primary_key=True)
    iqn = Column(String(255), nullable=False, unique=True)
    volume_id = Column(String(64), ForeignKey("volumes.id"))
    port = Column(Integer, default=3260)
    created_at = Column(DateTime, default=datetime.utcnow)
    enabled = Column(Boolean, default=True)


Base.metadata.create_all(engine)
