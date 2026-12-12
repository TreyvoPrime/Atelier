import json
import os
import platform
import shutil
import subprocess
from importlib.metadata import version


def probe():
    result = {"os": platform.platform(), "free_bytes": shutil.disk_usage(".").free,
              "bpy": version("bpy"), "ffmpeg": shutil.which("ffmpeg")}
    for name in ("blender", "VRoidStudio"):
        result[name] = shutil.which(name) or shutil.which(os.environ.get(name.upper() + "_EXE", ""))
    if os.name == "nt":
        script = """
        $system = Get-CimInstance Win32_OperatingSystem
        $cpu = Get-CimInstance Win32_Processor
        $gpu = Get-CimInstance Win32_VideoController | Select-Object Name, DriverVersion
        @{cpu=$cpu.Name; threads=$cpu.NumberOfLogicalProcessors; gpu=$gpu;
          totalKiB=$system.TotalVisibleMemorySize; freeKiB=$system.FreePhysicalMemory} | ConvertTo-Json
        """
        result.update(json.loads(subprocess.check_output(["powershell.exe", "-NoProfile", "-Command", script], timeout=20)))
        result["recommended"] = "portable" if result["totalKiB"] < 18000000 else "desktop"
    return result
