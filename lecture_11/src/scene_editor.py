"""Keep the prepared scene editable while the GUI owns Play/Stop and stage changes."""
import json
from pathlib import Path
import omni.timeline
import omni.usd
from omni.kit.mainwindow import get_main_window
from isaacsim.core.utils.extensions import enable_extension

def author_home_pose(stage, joint_names, positions):
    """Persist the editor's initial state and drive targets in the exported USD.

    Runtime articulation commands alone are lost when File > Open reloads a
    stage. USD rotational joint state/drive values use degrees, not radians.
    """
    import math
    from pxr import PhysxSchema, UsdPhysics
    targets = dict(zip(joint_names, positions))
    found = set()
    for prim in stage.Traverse():
        if not prim.GetPath().HasPrefix('/World/Franka'):
            continue
        name = prim.GetName()
        if name not in targets or not prim.IsA(UsdPhysics.Joint):
            continue
        angular = prim.IsA(UsdPhysics.RevoluteJoint)
        axis = 'angular' if angular else 'linear'
        value = math.degrees(float(targets[name])) if angular else float(targets[name])
        state = PhysxSchema.JointStateAPI.Apply(prim, axis)
        state.CreatePositionAttr(value)
        state.CreateVelocityAttr(0.0)
        drive = UsdPhysics.DriveAPI.Get(prim, axis)
        if drive:
            drive.CreateTargetPositionAttr(value)
            drive.CreateTargetVelocityAttr(0.0)
        found.add(name)
    missing = set(targets) - found
    if missing:
        raise RuntimeError(f'Cannot author editor home pose for joints: {sorted(missing)}')

def run(app, stage_path):
    # The minimal Python experience does not load the editing property panels.
    for extension in ('omni.kit.property.geometry', 'omni.physics.physx.ui',
                      'omni.graph.window.action'):
        enable_extension(extension)
    app.update()
    # The standalone Python experience starts with its main menu hidden.
    # Editing requires Create, File and Window even while the timeline is stopped.
    get_main_window().get_main_menu_bar().visible = True
    runtime=Path(__file__).resolve().parents[1]/'runtime'
    timeline=omni.timeline.get_timeline_interface()
    timeline.stop()
    # Stop restores the pre-simulation transforms from the construction stage.
    # Reopen the exported scene so the stopped view also shows the saved home.
    if not omni.usd.get_context().open_stage(str(stage_path)):
        raise RuntimeError(f'Cannot open editor scene: {stage_path}')
    for _ in range(10):
        app.update()
    import numpy as np
    from isaacsim.core.utils.viewports import set_camera_view
    set_camera_view(eye=np.array([1.65, 1.4, 1.05]), target=np.array([.35, 0., .32]))
    print('SCENE_EDITOR_READY: use Play/Stop, Stage, Property, File > Save As',flush=True)
    try:
        while app.is_running():
            app.update()
            path=runtime/'sim_request.json'
            if not path.exists():continue
            request=json.loads(path.read_text());path.unlink();action=request['action']
            if action=='stop':
                (runtime/'sim_response.json').write_text(json.dumps({'action':action,'ok':True}));break
            if action=='play':timeline.play()
            elif action=='pause':timeline.pause()
            elif action=='select':omni.usd.get_context().get_selection().set_selected_prim_paths(request['paths'],True)
            else:
                (runtime/'sim_response.json').write_text(json.dumps({'action':action,'ok':False,'error':'Use the GUI to edit the scene'}));continue
            (runtime/'sim_response.json').write_text(json.dumps({'action':action,'ok':True}))
    finally:
        (runtime/'sim_status.json').write_text(json.dumps({'ready':False,'phase':'stopped'}))
        timeline.stop();app.close()
