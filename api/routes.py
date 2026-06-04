from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional

from virtualization.manager import VirtualizationManager

router = APIRouter()
manager = VirtualizationManager()


class VolumeCreate(BaseModel):
    name: str
    size_bytes: int
    thin_provisioned: Optional[bool] = True


class SnapshotCreate(BaseModel):
    volume_id: str
    name: Optional[str] = None


class TargetCreate(BaseModel):
    volume_id: str
    iqn: Optional[str] = None
    port: Optional[int] = 3260


@router.post("/volumes")
def create_volume(payload: VolumeCreate):
    try:
        volume = manager.create_volume(payload.name, payload.size_bytes, payload.thin_provisioned)
        return volume.to_dict()
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/volumes")
def list_volumes():
    volumes = manager.list_volumes()
    return [v.to_dict() for v in volumes]


@router.get("/volumes/{volume_id}")
def get_volume(volume_id: str):
    volume = manager.get_volume(volume_id)
    if not volume:
        raise HTTPException(status_code=404, detail="Volume not found")
    return volume.to_dict()


@router.delete("/volumes/{volume_id}")
def delete_volume(volume_id: str):
    if not manager.delete_volume(volume_id):
        raise HTTPException(status_code=404, detail="Volume not found")
    return {"status": "deleted"}


@router.post("/snapshots")
def create_snapshot(payload: SnapshotCreate):
    snapshot = manager.create_snapshot(payload.volume_id, payload.name)
    if not snapshot:
        raise HTTPException(status_code=404, detail="Volume not found")
    return snapshot.to_dict()


@router.get("/volumes/{volume_id}/snapshots")
def list_snapshots(volume_id: str):
    volume = manager.get_volume(volume_id)
    if not volume:
        raise HTTPException(status_code=404, detail="Volume not found")
    snapshots = manager.list_snapshots(volume_id)
    return [s.to_dict() for s in snapshots]


@router.delete("/snapshots/{snapshot_id}")
def delete_snapshot(snapshot_id: str):
    if not manager.delete_snapshot(snapshot_id):
        raise HTTPException(status_code=404, detail="Snapshot not found")
    return {"status": "deleted"}


@router.post("/targets")
def create_target(payload: TargetCreate):
    target = manager.create_target(payload.volume_id, payload.iqn, payload.port)
    if not target:
        raise HTTPException(status_code=404, detail="Volume not found")
    return target.export()


@router.get("/targets")
def list_targets():
    targets = manager.list_targets()
    return [t.export() for t in targets]


@router.get("/targets/{target_id}")
def get_target(target_id: str):
    target = manager.get_target(target_id)
    if not target:
        raise HTTPException(status_code=404, detail="Target not found")
    return target.export()


@router.delete("/targets/{target_id}")
def delete_target(target_id: str):
    if not manager.delete_target(target_id):
        raise HTTPException(status_code=404, detail="Target not found")
    return {"status": "deleted"}


@router.get("/stats")
def get_stats():
    return manager.get_system_stats()


@router.get("/health")
def health_check():
    return {"status": "healthy"}
