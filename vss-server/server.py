import fcntl
import socket
import struct
import subprocess

VSOCK_PORT = 2222  # Change if needed

def get_local_vsock_cid(self):
    with open("/dev/vsock", "rb") as f:
        r = fcntl.ioctl(f, socket.IOCTL_VM_SOCKETS_GET_LOCAL_CID, "    ")
        return struct.unpack("I", r)[0]

def handle_client(conn):
    try:
        # Read full command from client
        command_parts = []
        while True:
            chunk = conn.recv(4096).decode()
            if not chunk:
                break
            command_parts.append(chunk)
            if chunk.endswith("\n"):  # Assume command ends with newline
                break

        command = "".join(command_parts).strip()
        if not command:
            return

        # Run the command with separate stdout and stderr
        process = subprocess.Popen(
            command, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
        )

        # Stream stdout and stderr
        for line in iter(process.stdout.readline, ''):
            conn.sendall(f"OUT: {line}".encode())
        for line in iter(process.stderr.readline, ''):
            conn.sendall(f"ERR: {line}".encode())

        process.stdout.close()
        process.stderr.close()

        # Wait for the process to finish and get the exit code
        exit_code = process.wait()
        conn.sendall(f"EXIT: {exit_code}\n".encode())

    except Exception as e:
        conn.sendall(f"EXCEPTION: {str(e)}\n".encode())

    finally:
        conn.close()

def main():
    server = socket.socket(socket.AF_VSOCK, socket.SOCK_STREAM)
    cid = get_local_vsock_cid()
    server.bind((cid, VSOCK_PORT))
    server.listen()

    print(f"Listening for VSOCK connections on port {VSOCK_PORT}...")

    while True:
        conn, _ = server.accept()
        handle_client(conn)

if __name__ == "__main__":
    main()
