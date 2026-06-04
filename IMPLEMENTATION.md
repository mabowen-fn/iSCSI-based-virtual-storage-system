# iSCSI Storage Virtualization Platform - Implementation Guide

## Architecture Complete

This implementation provides a production-capable iSCSI storage virtualization platform with:

### ✅ Core Components Implemented

1. **Persistent Storage Backend** (`storage/persistent.py`)
   - `BlockStore`: Manages physical block allocation with bitmap tracking
   - `VolumeBlockStore`: LBA-to-physical block mapping for each volume
   - Metadata persistence for block allocations

2. **Virtualization Layer** (`virtualization/`)
   - Volume management with thin provisioning
   - Block-level read/write with LBA translation
   - Snapshot support with Copy-on-Write semantics
   - Storage pool management with quota enforcement

3. **iSCSI Protocol Implementation** (`iscsi/`)
   - **transport.py**: Async socket-based networking (RFC 3720)
   - **protocol.py**: PDU serialization/deserialization
   - **command.py**: 7 SCSI commands (INQUIRY, READ_CAPACITY, READ_10, WRITE_10, MODE_SENSE, REPORT_LUNS, TEST_UNIT_READY)
   - **session.py**: Session tracking and command sequencing
   - **target.py**: iSCSI target management with portal groups

4. **Configuration System** (`config/loader.py`)
   - YAML-based storage.yml and targets.yml
   - ConfigManager for runtime access
   - Automatic default configuration generation

5. **Background Scheduler** (`scheduler/tasks.py`)
   - HealthMonitor: Periodic system health checks
   - SessionCleanup: Inactive session removal
   - StorageRebalance: Pool utilization monitoring
   - MonitoringService: Metrics and job status API

6. **REST API** (`api/`)
   - Complete volume lifecycle management
   - Snapshot operations
   - Target management
   - System monitoring endpoints
   - Health checks

7. **Standalone iSCSI Server** (`target_server.py`)
   - Async networking for client connections
   - SCSI command execution
   - Volume export to LUNs

---

## Running the System

### Option 1: REST API Only
```bash
source .venv/bin/activate
python3 main.py
# Server on http://localhost:8000
```

### Option 2: Integrated (API + iSCSI + Scheduler)
```bash
source .venv/bin/activate
python3 integrated_server.py
# API on http://localhost:8000
# iSCSI on 0.0.0.0:3260
# Scheduler running background tasks
```

### Option 3: iSCSI Target Only
```bash
source .venv/bin/activate
python3 target_server.py
# iSCSI on 0.0.0.0:3260
```

---

## Configuration

### storage.yml
```yaml
pools:
  - name: main
    size_gb: 100
    block_size: 4096

volumes:
  - name: volume-01
    size_gb: 10
    pool: main
    thin_provisioned: true

targets:
  - name: target-01
    iqn: iqn.2026.local.storage:volume-01
    volume: volume-01
    port: 3260
    lun: 0
```

### targets.yml
```yaml
target-01:
  name: target-01
  iqn: iqn.2026.local.storage:volume-01
  volume: volume-01
  port: 3260
  lun: 0
```

---

## API Endpoints

### Volumes
- `POST /volumes` - Create volume
- `GET /volumes` - List volumes
- `GET /volumes/{id}` - Volume details
- `DELETE /volumes/{id}` - Delete volume

### Snapshots
- `POST /snapshots` - Create snapshot
- `GET /volumes/{id}/snapshots` - List snapshots
- `DELETE /snapshots/{id}` - Delete snapshot

### Targets
- `POST /targets` - Create target
- `GET /targets` - List targets
- `GET /targets/{id}` - Target details
- `DELETE /targets/{id}` - Delete target

### Monitoring
- `GET /health` - Health check
- `GET /stats` - System statistics
- `GET /monitoring/health` - Detailed health
- `GET /monitoring/metrics` - System metrics
- `GET /monitoring/jobs` - Scheduled jobs

### Configuration
- `GET /config/storage` - Current configuration
- `POST /config/reload` - Reload from files

---

## Storage Architecture

### Block Allocation Flow
```
LBA (Logical Block Address)
    ↓
VolumeBlockStore (LBA → Physical block mapping)
    ↓
BlockStore (Physical block allocation)
    ↓
Block Storage File (data.bin)
```

### Thin Provisioning
- Volumes allocate blocks on first write
- Bitmap tracks allocated vs free blocks
- Metadata persisted in metadata.bin
- LBA mappings persisted in lba_map.bin

### Snapshots (Copy-on-Write)
- Snapshot captures block mapping at creation time
- Subsequent writes allocate new blocks for volume
- Snapshot retains original block references
- Constant-time snapshot creation

---

## Key Classes

### VirtualizationManager
- Central orchestrator for all storage operations
- Manages volumes, snapshots, targets, sessions
- Coordinates with persistent storage backend

### ISCSITransport
- Async networking layer
- Login/Logout negotiation
- PDU handling
- Connection management

### BlockStore & VolumeBlockStore
- Physical block management
- LBA translation
- Persistent metadata

### StorageScheduler
- APScheduler-based background tasks
- Health monitoring every 30s
- Session cleanup every 60s
- Storage rebalance every 120s

---

## Testing

Use `test.http` with VSCode REST Client extension:

```http
### Create volume
POST http://localhost:8000/volumes
Content-Type: application/json

{
  "name": "test-vol",
  "size_bytes": 104857600
}

### List volumes
GET http://localhost:8000/volumes

### System metrics
GET http://localhost:8000/monitoring/metrics
```

---

## Next Steps for Production

1. **CHAP Authentication** - Add RFC 7144 CHAP auth support
2. **Multipath Support** - Session bonding across connections
3. **Replication** - Primary/secondary volume replication
4. **HA Failover** - Automatic target failover
5. **Persistent Metadata DB** - Use SQLite for recovery
6. **Linux iSCSI Client Tests** - Test with iscsiadm/open-iscsi

---

## Performance Considerations

- Block bitmap uses bytes (8 blocks per byte)
- LBA mappings stored in binary format (8 bytes per entry)
- Metadata synced on write for durability
- Async I/O for scalability
- Pool-level allocation reduces fragmentation

---

## Standards Compliance

- **RFC 3720** - iSCSI Protocol
- **RFC 7143** - iSCSI Extensions
- **SPC-4** - SCSI Primary Commands
- **SBC-4** - SCSI Block Commands
- **SAM-6** - SCSI Architecture Model
