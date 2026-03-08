import sys
import subprocess as sp
from pathlib import Path

executable = sys.executable

folder = Path("data-ophalen/fietsvergoeding")
scripts = [folder / "gmailAPI.py", folder / "langchain.py"]

for script in scripts:
    proc = sp.Popen([executable, script])
    print(f"      Started {folder / script} with PID: {proc.pid}")

    proc.wait()
    print(f"      Process {proc.pid} finished with code: {proc.returncode}")

print("      Alle fietsvergoedingen opgehaald.")