import fcntl
import socket
import struct

import logging
logging.basicConfig(level=logging.DEBUG,
                    format='%(asctime)s:%(levelname)s: %(message)s')

VSOCK_PORT = 80
VSOCK_READ_SIZE = 64  # 64*1024


class VSock:
    def __init__(self, port):
        self.port = port
        self.socket = socket.socket(socket.AF_VSOCK, socket.SOCK_STREAM)
        self.cid = self.get_local_vsock_cid()
        self.socket.bind((self.cid, self.port))
        self.socket.listen()

    def get_local_vsock_cid(self):
        with open("/dev/vsock", "rb") as f:
            r = fcntl.ioctl(f, socket.IOCTL_VM_SOCKETS_GET_LOCAL_CID, "    ")
            return struct.unpack("I", r)[0]

    def readline(self) -> str:
        self.conn, _ = self.socket.accept()
        ret = ""
        while not ret.endswith("\n"):
            buf = self.conn.recv(VSOCK_READ_SIZE).decode("utf-8")
            logging.debug(f"XXX: read: '{buf}'")
            if not buf:
                return None
            ret += buf
        return ret

    def send(self, message):
        logging.debug(f"XXX: sending: {message}")
        actual_msg = message.encode("utf-8")
        prefix = f"{len(actual_msg): 10d}"
        self.conn.sendall(prefix.encode("ascii"))
        self.conn.sendall(actual_msg)
        logging.debug(f"XXX: sent: {message}")
        self.conn.close()
