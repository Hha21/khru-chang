import sys, os, time, runpy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from kc_lib import *
import intersect
t = time.time()
clear(); root, shell, jroot = build_device()
bpy.context.view_layer.update()
probe = clearance_probe()
intersect.audit(extra=[probe], label="v4")
bpy.data.objects.remove(probe, do_unlink=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(os.path.dirname(os.path.abspath(__file__)), "device_v4.blend"))
print("built+audited in", round(time.time() - t, 1), "s")
runpy.run_path("/Users/patrickfan/Documents/GitHub/TSIN_Codex_Hack_FLOODTOWER/.claude/worktrees/agent-ac9c435594f1e603c/tools/export_khru_chang_glb.py")
