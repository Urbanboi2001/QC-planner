import uvicorn
import os
import sys
import multiprocessing

import main

if __name__ == "__main__":
    multiprocessing.freeze_support()
    
    import threading
    import webbrowser
    import time
    import socket
    
    def get_local_ip():
        try:
            hostname = socket.gethostname()
            ip = socket.gethostbyname(hostname)
            if ip.startswith('127.'):
                s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                s.settimeout(2)
                try:
                    s.connect(("192.168.1.1", 80))
                    ip = s.getsockname()[0]
                except Exception:
                    pass
                finally:
                    s.close()
            return ip
        except Exception:
            return "127.0.0.1"
    
    local_ip = get_local_ip()
    port = 8000
    
    # Browser auto-open disabled for production stability
    print(f"\n  QC Planner running at:")
    print(f"    Local:   http://127.0.0.1:{port}")
    print(f"    Network: http://{local_ip}:{port}")
    print(f"\n  Other PCs on the network can access the second URL.")
    print(f"  Ensure Windows Firewall allows TCP port {port}.\n")
    
    uvicorn.run(main.app, host="0.0.0.0", port=port, reload=False, workers=1)
