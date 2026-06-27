#!/usr/bin/env python3
import sys
import subprocess
import os

SERVICE_MAP = {
    "gemini-proxy": "gemini_proxy.py",
    "immortal-sniper": "immortal_sniper.py",
    "immortal-logger": "immortal_logger.py",
    "quant-lab": "quant_lab/app.py",
    "cross-coin-daemon": "quant_lab/cross_coin_daemon.py"
}

def run_preflight_check(service_name):
    if service_name not in SERVICE_MAP:
        print(f"[FAIL] Unknown service '{service_name}'. Allowed: {list(SERVICE_MAP.keys())}")
        return False
        
    target_file = SERVICE_MAP[service_name]
    
    if not os.path.exists(target_file):
        print(f"[FAIL] Target file '{target_file}' not found in current directory.")
        return False
        
    print(f"[*] Running syntax check on {target_file}...")
    try:
        subprocess.run(["python3", "-m", "py_compile", target_file], check=True, capture_output=True)
        print(f"[PASS] Syntax check passed for {target_file}.")
        
        print(f"[*] Running semantic AST check on {target_file}...")
        import ast
        with open(target_file, "r") as f:
            tree = ast.parse(f.read(), filename=target_file)
            
        imports = set(["__name__", "True", "False", "None", "print", "len", "str", "int", "float", "list", "dict", "set", "Exception", "isinstance", "open", "Exception"])
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imports.add(alias.name)
            elif isinstance(node, ast.ImportFrom):
                for alias in node.names:
                    imports.add(alias.name)
        
        # Extremely basic static check for common missing modules
        common_modules = ["json", "requests", "os", "sys", "time", "subprocess", "math"]
        for node in ast.walk(tree):
            if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
                if node.id in common_modules and node.id not in imports:
                    # Ignore if defined locally in a function
                    print(f"[FAIL] SEMANTIC ERROR in {target_file}!")
                    print(f"       Unresolved Reference: '{node.id}' is used but not imported globally.")
                    return False
        
        print(f"[PASS] Semantic check passed for {target_file}.")
        
    except subprocess.CalledProcessError as e:
        print(f"[FAIL] SYNTAX ERROR in {target_file}!")
        print(e.stderr.decode("utf-8"))
        return False
    except SyntaxError as e:
        print(f"[FAIL] AST SYNTAX ERROR in {target_file}!")
        print(e)
        return False
        
    return True

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 agent_safe_restart.py <pm2_service_name>")
        sys.exit(1)
        
    service = sys.argv[1]
    
    print(f"=== AGENT PRE-FLIGHT VERIFICATION: {service} ===")
    
    if run_preflight_check(service):
        print(f"[*] Pre-flight verification successful. Executing pm2 restart {service}...")
        try:
            subprocess.run(["pm2", "restart", service], check=True)
            print(f"[SUCCESS] {service} restarted safely.")
        except subprocess.CalledProcessError:
            print(f"[FAIL] pm2 restart failed.")
            sys.exit(1)
    else:
        print("[BLOCKED] pm2 restart aborted due to pre-flight verification failure.")
        sys.exit(1)
