import sys
import subprocess as sp
from pathlib import Path

executable = sys.executable

folder = Path("data-ophalen/fietsvergoedingen")
scripts = [folder / "gmailAPI.py", folder / "langchain.py"]

try:
    for script in scripts:
        proc = sp.Popen([executable, script])
        print(f"      Begon {folder / script} met PID: {proc.pid}")

        proc.wait()
        print(f"      Process {proc.pid} afgewerkt met code: {proc.returncode}")

    print("      Alle fietsvergoedingen opgehaald.")
except Exception as e:
    print(f"      {e}")