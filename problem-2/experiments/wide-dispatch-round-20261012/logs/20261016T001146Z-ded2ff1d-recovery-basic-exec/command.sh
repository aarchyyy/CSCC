python3 -c 'import json,os,socket
from pathlib import Path
print('"'"'RECOVERY_BASIC '"'"'+json.dumps(dict(hostname=socket.gethostname(),uid=os.getuid(),workspace=Path('"'"'/root/private_data/p2-workspace-20261008'"'"').is_dir(),kfd=Path('"'"'/dev/kfd'"'"').exists(),dri=Path('"'"'/dev/dri'"'"').exists(),hip_runtime=Path('"'"'/opt/dtk/hip/lib/libamdhip64.so'"'"').exists())),flush=True)
'
