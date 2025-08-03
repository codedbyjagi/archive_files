from typing import Tuple

#: Metadata used by the mover to operate on the file
FileInfo = Tuple[str, int, int]  # (file_path, user_id, group_id)

#: Uniquely identifies a file (device + inode)
FileKey = Tuple[int, int]  # (st_dev, st_ino)

# Used to signal end of processing in queues (aka Sentinel message)
EndOfQueue = None
