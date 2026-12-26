"""Public diagnostic only. Build an inline command for disposable Debian or Arch containers."""

import argparse
import base64
from datetime import datetime, timezone
import json
from pathlib import Path
import zlib

IMAGE = "docker.io/library/python@sha256:1475c4f5b6bcb7d35e57661d6f5d7429ec4041275633c15f2b49350ac898276d"

DZN_IMAGE = "docker.io/library/archlinux@sha256:02487d5634a88ef78f93874fa4008dfd60c20cd785cb7dccb0757b130cf49662"
DZN_INSTALL = (
    "set -eu; echo U8-arch; "
    "pacman -Syu --noconfirm --needed vulkan-dzn vulkan-tools python python-pip "
    ">/tmp/pacman.log 2>&1 || { grep -E '^error:' /tmp/pacman.log | tail -4; exit 1; }; "
    "export LD_LIBRARY_PATH=/usr/lib/wsl/lib:${LD_LIBRARY_PATH:-/usr/lib}; "
    "export VK_DRIVER_FILES=/usr/share/vulkan/icd.d/dzn_icd.json; "
    "export PIP_TARGET=/tmp/wgpu; "
    'exec python -c "$@"'
)

# No user input, uploads, private mounts, credentials or inbound ports.
SETUP = r"""
import glob, os, re, shutil, subprocess, sys, tempfile
def emit(**data):
    print("U8 " + json.dumps(data, separators=(",", ":")), flush=True)

def run(*cmd):
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    return p.returncode, p.stdout

def lib(name):
    import ctypes
    try:
        ctypes.CDLL(name)
        return True
    except OSError:
        return False

def diagnose():
    os.environ.update(DEBIAN_FRONTEND="noninteractive", XDG_RUNTIME_DIR=tempfile.mkdtemp())
    emit(phase="boot", dxg=os.path.exists("/dev/dxg"), free=shutil.disk_usage("/tmp").free)
    if shutil.which("nvidia-smi"):
        code, out = run("nvidia-smi", "--query-gpu=name,driver_version,memory.total","--format=csv,noheader")
        if not code:
            emit(smi=out.strip()[:120])
    translated = os.environ.get("VK_DRIVER_FILES") == "/usr/share/vulkan/icd.d/dzn_icd.json"
    if translated:
        emit(dxcore=lib("libdxcore.so"), d3d12=lib("libd3d12.so"),
             dzn=lib("libvulkan_dzn.so"), version=run("pacman","-Q","vulkan-dzn")[1].strip())
    for step, cmd in [] if translated else [
        ("index", ["apt-get","update","-qq"]),
        ("loader", ["apt-get","install","-y","--no-install-recommends","libegl1","libvulkan1","vulkan-tools","mesa-vulkan-drivers"]),
    ]:
        if run(*cmd)[0]:
            emit(failure=step)
            return
    code, out = run("vulkaninfo","--summary")
    emit(vulkaninfo=code, errors=[s[:160] for s in out.splitlines() if "ERROR" in s][:3], devices=re.findall(r"deviceName\s*=\s*([^\n]+)", out)[:8],
         icds=sorted(os.path.basename(p) for d in ("/usr/share","/etc","/usr/local/share")
                     for p in glob.glob(d+"/vulkan/icd.d/*.json")))
    if code:
        emit(failure="vulkaninfo")
        return
    if run("python","-m","pip","install","--only-binary=:all:","wgpu==0.33.0")[0]:
        emit(failure="wgpu")
        return
    if translated:
        import importlib
        sys.path.insert(0, os.environ["PIP_TARGET"])
        importlib.invalidate_caches()
    import wgpu
    for a in wgpu.gpu.enumerate_adapters_sync():
        info = a.info
        emit(adapter=info["device"], vendor=info["vendor_id"], kind=info["adapter_type"],
             backend=info["backend_type"])
        if info["backend_type"] != "Vulkan":
            continue
        hw = info["vendor_id"] == 0x10DE and info["adapter_type"] == "DiscreteGPU"
        if not translated and not hw and info["adapter_type"] != "CPU":
            continue
        for n in range(2):
            try:
                image = draw(a)
                emit(draw=n, device=info["device"], backend="Vulkan", hardware=hw and not translated, translated=translated,
                     sha256=hashlib.sha256(image).hexdigest(),
                     png=base64.b64encode(image).decode())
            except Exception as exc:
                emit(failure="draw", reason=type(exc).__name__)
try:
    diagnose()
except ModuleNotFoundError as exc:
    emit(failure="import", module=exc.name)
except Exception as exc:
    emit(failure="diagnostic", reason=type(exc).__name__)
emit(phase="finished")
"""


def command(dzn=False):
    probe = Path(__file__).with_name("vulkan_probe.py").read_text()
    drawing, marker, _ = probe.partition("def main():")
    if not marker:
        raise ValueError("Unexpected public draw helper layout")
    source = drawing + SETUP
    compile(source, "<public-probe>", "exec")
    payload = base64.b64encode(zlib.compress(source.encode())).decode()
    launcher = ["bash", "-c", DZN_INSTALL, "probe"] if dzn else ["python", "-c"]
    return [
        "timeout", "-k", "5", "240", *launcher,
        "import sys,base64,zlib;exec(zlib.decompress(base64.b64decode(''.join(sys.argv[1:]))))",
        *[payload[i:i + 900] for i in range(0, len(payload), 900)],
    ]


def shutdown_actions(deadline):
    """Repeat zero-only actions if a transition is delayed. Never scale up."""
    actions = []
    for offset in (0, 1, 3, 5, 10, 20, 30):
        at = datetime.fromtimestamp(deadline + offset * 60, timezone.utc)
        actions.append(dict(schedule=f"{at.minute} {at.hour} * * *", replicas=0))
    return actions


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dzn", action="store_true")
    print(json.dumps(command(parser.parse_args().dzn)))
