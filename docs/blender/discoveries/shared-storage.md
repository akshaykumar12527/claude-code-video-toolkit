# Counting space shared by Blender files on APFS

A second copy of a shot can contain the same meshes, images or whole scene
files. Before a cleanup, ask two questions. Which files have the same bytes?
How much space does each of those files hold exclusively?

Start with [the local storage audit](../../studio-storage.md). It counts a
hard link once by device and inode. APFS clones have separate inodes and can
share data blocks. Adding their allocated sizes can count the same blocks
several times.

## Measure a pair

On an idle Mac, choose two ordinary files from a trusted local folder on
one APFS volume. Use direct paths without links. For example, take an input
and the exported copy of a packed scene. This command only reads metadata.
Use `cmp` separately to test equality. A zero in the private column can also
come from sharing with a snapshot or a third file.

```sh
python3 - input/portrait.blend export/portrait.blend <<'PY'
import ctypes as c
import os
import stat
import struct
import sys
from pathlib import Path

if sys.platform != "darwin" or len(sys.argv) != 3:
    raise SystemExit("Pass two local files on macOS.")

get = c.CDLL(None, use_errno=True).fgetattrlist
get.argtypes = [c.c_int, c.c_void_p, c.c_void_p, c.c_size_t, c.c_uint]
get.restype = c.c_int
# struct attrlist, ATTR_CMN_RETURNED_ATTRS and ATTR_CMNEXT_PRIVATESIZE
req = c.create_string_buffer(struct.pack("=HHIIIII", 5, 0, 0x80000000, 0, 0, 0, 8))
# Total length, five returned masks and a signed off_t.
record = struct.Struct("=6Iq")


def measure(name):
    path = Path(name).absolute()
    if path.resolve(strict=True) != path:
        raise ValueError(f"Use a direct path to {path}")
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError(f"Expected a regular file with one name at {path}")
        buf = c.create_string_buffer(record.size)
        if get(fd, req, buf, record.size, 0x20):  # FSOPT_ATTR_CMN_EXTENDED
            error = c.get_errno()
            raise OSError(error, os.strerror(error), str(path))
        size, common, _, _, _, extended, private = record.unpack(buf.raw)
        if (size, common, extended) != (record.size, 0x80000000, 8) or private < 0:
            raise RuntimeError(f"No private byte count for {path}")
        return info, private
    finally:
        os.close(fd)


first, second = map(measure, sys.argv[1:])
if first[0].st_dev != second[0].st_dev or first[0].st_ino == second[0].st_ino:
    raise ValueError("Choose distinct files on the same volume.")
print("logical  allocated  private  path")
for (info, private), name in zip((first, second), sys.argv[1:]):
    print(info.st_size, info.st_blocks * 512, private, name)
PY
```

All three sizes are in bytes. Logical size counts the file contents.
Allocated size uses the blocks reported for that file. Private size uses
`ATTR_CMNEXT_PRIVATESIZE` from the Mac's `getattrlist(2)` manual. It estimates
what would be released immediately if that one file went away. Treat a
missing attribute as unknown. Keep paths and output private.

## Count the copies that change

Try two independent, identical files of 1 MiB each, with no compression,
snapshots or sharing. If an APFS clone of the first replaces the
second, both files can report zero private bytes. One MiB is still in use.
The drop in the sum of the two private columns is twice the saving.

In a Blender test, 3,823 duplicate files held 3.41 GiB of private blocks.
After sharing, the retained originals had also lost 2.15 GiB from their
private column. The originals still needed their blocks. The estimate for
the copies replaced was 3.41 GiB. Reporting 5.56 GiB would have counted
blocks still in use as free. Check free space on the volume as well. Other jobs,
metadata and snapshots can change the result.

## Keep the edit intact

- Set aside masters, source assets, active jobs and anything still open.
  Group remaining candidates by length and SHA256. Compare the bytes before
  replacing a copy. Review the paths and the recovery plan with the owner.
- Keep an independent backup. A clone on the same drive protects neither
  file from drive failure. Budget for blocks to become private on the next save.
- Work on an idle tree. Skip links, files with access control lists and
  mismatched ownership, permissions or extended attributes. Keep a record
  of the original hashes, paths and timestamps. Replacement changes the inode
  and can invalidate tools that track file identity.
- Check that the two files have distinct inodes on the same volume.
  On a disposable pair, overwrite a few bytes of one file in place and
  verify the other stays intact. A hard link would fail this test.
  A save that replaces the entire file can hide a hard link.
- For an approved replacement, recheck both inputs, verify a staged clone
  and keep the original available until the installed path passes the same
  checks. Verify content, permissions, extended attributes and creation
  and modification times. Stop on any change to the inputs.
- Reopen each affected scene in Blender with automatic script execution
  disabled. Check linked assets and the delivery files separately. In this
  test all 41 replaced scene copies reopened. The file inventory matched
  before and after, including the recorded link targets.
