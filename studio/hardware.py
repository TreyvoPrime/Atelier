import json
import os
import platform
import shutil
import subprocess
from studio.accelerator_devices import inventory, version


def probe():
    detected=inventory()
    result = {"os": platform.platform(), "free_bytes": detected['free_bytes'],
              "bpy": version("bpy"), "ffmpeg": shutil.which("ffmpeg"), "accelerator":detected}
    for name in ("blender", "VRoidStudio"):
        result[name] = shutil.which(name) or shutil.which(os.environ.get(name.upper() + "_EXE", ""))
    if os.name == "nt":
        cpu=detected['cpu']
        if isinstance(cpu,list):
            names=[x['Name'] for x in cpu]
            result['cpu']=names[0] if len(names)==1 else names
            result['threads']=sum(int(x['NumberOfLogicalProcessors']) for x in cpu)
        result['gpu']=detected['gpus']
        if detected['total_bytes'] is not None:
            result['totalKiB']=detected['total_bytes']//1024
            result['freeKiB']=detected['available_bytes']//1024
            result['recommended']='portable' if result['totalKiB']<18000000 else 'desktop'
    else:
        result['cpu']=detected['cpu']; result['threads']=detected['logical_threads']
    return result
