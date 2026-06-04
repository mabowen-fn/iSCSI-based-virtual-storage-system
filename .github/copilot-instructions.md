# Copilot Instructions for iSCSI Storage Virtualization Platform

## Project Overview

This is a production-capable iSCSI storage virtualization platform in Python. It implements real storage virtualization concepts (not simplified demo code), built to RFC and SCSI standard specifications.

**Key principle**: All components must implement actual standards, not simplified versions. Refer to the README.md for the comprehensive architectural design.

## Setup and Environment

**Python version**: 3.13 (via .python-version)

**Package manager**: `uv` (with venv)

**Install dependencies**:
```bash
uv pip install -e .
```

**Run the API server**:
```bash
python main.py
```

The server starts on `http://localhost:8000` with FastAPI auto-documentation at `/docs`.

## Project Architecture

The system is organized into layers with clear separation of concerns:

### Core Layers (top to bottom)

1. **API Layer** (`api/`)
   - FastAPI-based REST interface
   - Routes: `/volumes` (POST/GET), `/targets` (POST)
   - Entry point: `api/server.py` (FastAPI app definition)
   - Routes defined in: `api/routes.py`

2. **Virtualization Layer** (`virtualization/`)
   - `manager.py`: VirtualizationManager (main orchestrator)
   - `volume.py`: VirtualVolume class (LBA → Physical Block translation)
   - `allocator.py`: Block allocation strategy
   - `metadata.py`: Volume metadata persistence
   - **Concept**: Volumes are NOT simple files; they have block maps, snapshot chains, and thin provisioning support

3. **iSCSI Protocol Layer** (`iscsi/`)
   - `target.py`: ISCSITarget (implements RFC 3720 / RFC 7143)
   - `session.py`: Session management
   - `command.py`: PDU command handlers
   - `protocol.py`: Binary PDU serialization/deserialization
   - **Reference**: RFC 3720 (iSCSI), RFC 7143 (iSCSI Extensions)

4. **Storage Backend** (`storage/`)
   - `block_device.py`: Physical block device abstraction
   - `thin_pool.py`: Thin provisioning pool management
   - `snapshoot.py`: Copy-on-Write (CoW) snapshot implementation
   - `lvm.py`: LVM integration (optional backend)
   - **Pattern**: Block 0 → Physical location mapping (VMware VMFS, Ceph RBD, OpenEBS style)

5. **Utilities**
   - `config/`: YAML-based configuration (storage.yml, targets.yml)
   - `scheduler/`: APScheduler-based background tasks
   - `data/volumes/`: Volume data storage location
   - `common/`: Shared utilities and helpers

## Key Conventions

### Storage Concepts

- **Logical Block Address (LBA)**: Client-facing block address
- **Virtual Block**: Storage layer abstraction
- **Physical Block**: Actual storage location
- Always implement the full translation chain (LBA → Virtual → Physical)

### Snapshot Model

- Use **Copy-on-Write (CoW)**, not simple copy
- Block table example:
  ```
  Original volume: Block 0 → Physical 120
  Snapshot taken: Block 0 → Physical 120 (same)
  Write to Block 0: Allocate new Physical 300, update volume → 300
  Snapshot still points to Physical 120
  ```
- Snapshots are constant-time operations

### SCSI Command Implementation

Each command handler inherits structure. Example pattern:
```python
class Read10Command:
    def execute(self, lun, lba, transfer_length):
        # Translate LBA to blocks
        # Read from storage backend
        # Return data
        pass
```

Key SCSI commands to implement:
- `0x12` INQUIRY
- `0x25` READ CAPACITY
- `0x28` READ(10)
- `0x2A` WRITE(10)
- `0x1A` MODE SENSE
- `0xA0` REPORT LUNS
- `0x00` TEST UNIT READY

**References**: SPC-4, SBC-4, SAM-6

### Configuration

- YAML-based configuration in `config/`
- Use Pydantic models for validation (pyproject.toml dependency)
- Store volume metadata in SQLAlchemy ORM (pyproject.toml dependency)

### API Response Format

All API responses should return structured data (JSON). Use Pydantic models for validation and serialization.

## Dependencies

```
fastapi       - API framework
uvicorn       - ASGI server
sqlalchemy    - ORM for metadata persistence
pydantic      - Data validation and serialization
pyyaml        - Configuration files
apscheduler   - Background task scheduling
```

All dependencies are in `pyproject.toml` and locked in `uv.lock`.

## Important Files and Their Purpose

| File | Purpose |
|------|---------|
| `main.py` | Entry point - starts uvicorn server |
| `api/server.py` | FastAPI application factory |
| `api/routes.py` | REST API route definitions |
| `virtualization/manager.py` | Main orchestration engine |
| `virtualization/volume.py` | VirtualVolume class (critical) |
| `iscsi/target.py` | iSCSI target implementation |
| `storage/block_device.py` | Storage backend abstraction |
| `config/*.yml` | YAML configuration files |
| `README.md` | Architecture decisions and rationale |

## Development Workflow

1. **Understand the spec first**: Before implementing any component, check the relevant RFC or SCSI spec (links in README.md)
2. **Start with data structures**: Define classes and data models before implementation
3. **Test against actual tools**: Use `iscsiadm`, `open-iscsi`, `fio` for integration testing
4. **Verify with Linux**: The true test is whether Linux iSCSI clients can mount and use the volumes

## What NOT to Do

- Don't use simplified implementations (e.g., `shutil.copyfile()` for snapshots)
- Don't hardcode paths; use configuration
- Don't skip metadata persistence
- Don't implement incomplete SCSI commands
- Don't assume single-threaded execution (async support needed)

## Further Reading

Refer to the **README.md** for:
- Complete architectural diagrams
- Phase-by-phase implementation plan
- Detailed explanation of storage virtualization concepts
- Metadata requirements and schema
- Real-world system comparisons (VMware VMFS, Ceph RBD, OpenEBS, ZFS, LVM Thin)
