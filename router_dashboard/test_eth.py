import os
import sys
import pty
import select
import time

ROUTER_IP = "192.168.1.1"
SSH_USER = "Eproot"
SSH_PASS = "adminEp"

master, slave = pty.openpty()
ssh_cmd = ["ssh", "-o", "StrictHostKeyChecking=no", f"{SSH_USER}@{ROUTER_IP}"]

pid = os.fork()
if pid == 0:
    os.setsid()
    os.dup2(slave, 0)
    os.dup2(slave, 1)
    os.dup2(slave, 2)
    os.close(slave)
    os.close(master)
    os.execvp("ssh", ssh_cmd)
    sys.exit(1)
    
os.close(slave)

buffer = b""
logged_in = False
start_time = time.time()
while time.time() - start_time < 8:
    r, w, x = select.select([master], [], [], 0.5)
    if r:
        try:
            data = os.read(master, 1024)
            if not data:
                break
            buffer += data
            
            if b"login:" in buffer.lower() and b"last login" not in buffer.lower():
                os.write(master, f"{SSH_USER}\n".encode())
                buffer = b""
            elif b"password:" in buffer.lower() and b"password is default" not in buffer.lower():
                os.write(master, f"{SSH_PASS}\n".encode())
                buffer = b""
            elif b"wap>" in buffer.lower():
                logged_in = True
                break
        except OSError:
            break

if logged_in:
    print("LOGGED IN SUCCESSFULLY!")
    buffer = b""
    
    commands = [
        "display lanport workmode",
        "display portrate",
        "get port config all"
    ]
    
    for cmd in commands:
        print(f"\n--- RUNNING COMMAND: {cmd} ---")
        os.write(master, f"{cmd}\n".encode())
        
        cmd_buffer = b""
        cmd_start = time.time()
        while time.time() - cmd_start < 3:
            r, w, x = select.select([master], [], [], 0.5)
            if r:
                try:
                    data = os.read(master, 1024)
                    if not data:
                        break
                    cmd_buffer += data
                    if b"wap>" in cmd_buffer.lower():
                        break
                except OSError:
                    break
        print(cmd_buffer.decode(errors="ignore"))
else:
    print("FAILED TO LOG IN!")

os.kill(pid, 9)
os.waitpid(pid, 0)
