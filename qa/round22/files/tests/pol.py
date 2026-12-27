import ctypes, fcntl, os, struct, sys
SET, GETEX = 0x800c6613, 0xc0096616           # _IOR('f',19,fscrypt_policy_v1)=0x800c6613 ; GET_EX _IOWR('f',22,__u8[9])
def get(p):
    fd = os.open(p, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    try:
        b = bytearray(struct.pack('=Q', 24) + bytes(24)); fcntl.ioctl(fd, GETEX, b); return bytes(b[8:32])
    finally: os.close(fd)
def set_(p, ident):
    fd = os.open(p, os.O_RDONLY | os.O_DIRECTORY)
    try: fcntl.ioctl(fd, SET, bytearray(struct.pack('=BBBB4x', 2, 1, 4, 3) + bytes.fromhex(ident)))
    finally: os.close(fd)
if __name__ == '__main__':
    if len(sys.argv) > 2: set_(sys.argv[1], sys.argv[2])
    b = get(sys.argv[1]); print(b.hex())
