# Storage Virtualization Demo

and

Production-capable iSCSI Storage Virtualization Platform

A real implementation requires:

```text
RFC 3720     iSCSI
RFC 7143     iSCSI Extensions
SPC-4        SCSI Primary Commands
SBC-4        SCSI Block Commands
SAM-6        SCSI Architecture Model
Persistent Metadata
LUN Management
Session Management
Target Portal Groups
Task Management Functions
CHAP Authentication
Multipath Support
Snapshots
Thin Provisioning
Copy-on-Write
Storage Pools
HA Failover
```

---

If the goal is:

> "Build a complete final-year / master's level storage virtualization project in Python"

then I would design it first and generate code from that design.

# Actual Architecture

```text
src/
├── api/
├── config/
├── core/
│   ├── metadata/
│   ├── allocator/
│   ├── pool/
│   ├── volume/
│   ├── snapshot/
│   └── scheduler/
│
├── iscsi/
│   ├── pdu/
│   ├── session/
│   ├── login/
│   ├── transport/
│   ├── target/
│   ├── discovery/
│   └── auth/
│
├── scsi/
│   ├── commands/
│   ├── inquiry/
│   ├── read_write/
│   ├── mode_sense/
│   ├── report_luns/
│   └── task_management/
│
├── storage/
│   ├── backend/
│   ├── filesystem/
│   ├── blockdevice/
│   ├── cow/
│   └── thin/
│
├── cluster/
│   ├── replication/
│   ├── heartbeat/
│   └── election/
│
└── tests/
```V

---

# Storage Layer

A volume is not:

```python
vm01.img
```

A real volume is:

```python
class VirtualVolume:

    volume_id
    size_bytes

    block_map

    snapshot_chain

    thin_provisioned

    parent_volume

    allocated_blocks
```

with:

```python
Logical Block Address
          ↓
Virtual Block
          ↓
Physical Block
```

translation tables.

Exactly like:

* VMware VMFS
* Ceph RBD
* OpenEBS
* ZFS
* LVM Thin

---

# Snapshot Engine

Instead of:

```python
shutil.copyfile()
```

real snapshots use:

```text
Copy On Write
```

Block table:

```text
Block 0 -> Physical 120
Block 1 -> Physical 121
Block 2 -> Physical 122
```

Snapshot:

```text
Snapshot A

Block 0 -> Physical 120
Block 1 -> Physical 121
Block 2 -> Physical 122
```

Write Block 1:

```text
Old block copied
New block allocated

Volume:
Block1 -> Physical 300

Snapshot:
Block1 -> Physical 121
```

constant-time snapshots.

---

# Real iSCSI Layer

A real target implements:

```text
Login Request
Login Response

Text Request
Text Response

NOP-In
NOP-Out

SCSI Command

SCSI Response

Data In
Data Out

Logout
```

All are binary PDUs.

For example:

```python
class ISCSIPDU:

    opcode

    flags

    task_tag

    cmd_sn

    exp_stat_sn

    data_segment
```

serialized exactly according to RFC3720.

---

# SCSI Layer

Implement:

```text
0x12 INQUIRY

0x25 READ CAPACITY

0x28 READ(10)

0x2A WRITE(10)

0x1A MODE SENSE

0xA0 REPORT LUNS

0x00 TEST UNIT READY
```

Each command handler:

```python
class Read10Command:

    def execute(
        self,
        lun,
        lba,
        transfer_length
    ):
        ...
```

---

# Metadata

SQLite becomes the bottleneck.

I would use:

```text
PostgreSQL
```

Tables:

```sql
volumes
snapshots
targets
sessions
initiators
block_maps
physical_blocks
storage_pools
```

---

# What I would generate instead

If we continue properly, I would generate:

### Phase 1

A complete architecture document.

~1500 lines.

---

### Phase 2

The entire file structure.

~100 files.

---

### Phase 3

All core classes.

~10,000 lines.

---

### Phase 4

Full SCSI implementation.

---

### Phase 5

Full iSCSI implementation.

---

### Phase 6

Integration tests using Linux:

```bash
iscsiadm
open-iscsi
fio
```

to verify that:

```bash
iscsiadm -m discovery
iscsiadm -m node --login

mkfs.ext4 /dev/sdb

mount /dev/sdb /mnt/test
```

works against the Python target.
