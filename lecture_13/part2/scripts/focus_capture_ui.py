"""Arrange actual Kit windows for readable source captures; no sensor changes."""
def focus(request):
    import asyncio
    import omni.ui as ui
    import omni.usd
    import omni.kit.app
    mode=request.get('mode','graph')
    if mode=='overview_fix':
        # Apply the identical source-code camera correction in the running session.
        import inspect
        import numpy as np
        from isaacsim.core.utils.viewports import set_camera_view
        parent=inspect.currentframe().f_back.f_globals
        original=parent['camera']
        def corrected(name):
            if name!='overview':return original(name)
            for path in ['/World/RecordCamera','/OmniverseKit_Persp']:
                set_camera_view(eye=np.array([.55,-.55,.65]),target=np.array([-.01,0,.18]),camera_prim_path=path)
        parent['camera']=corrected
        corrected('overview')
        return {'overview_eye_m':[.55,-.55,.65],'reason':'Move inside corridor; previous y=-0.80 lay inside the side wall'}
    if mode=='camera_fix':
        from pxr import UsdGeom,Gf
        stage=omni.usd.get_context().get_stage()
        c=UsdGeom.Camera(stage.GetPrimAtPath('/World/RecordCamera'))
        previous=list(c.GetClippingRangeAttr().Get())
        c.CreateClippingRangeAttr(Gf.Vec2f(.01,100.))
        return {'previous_clipping_m':previous,'camera_clipping_m':[.01,100.]}
    if request.get('inspect'):
        import omni.graph.core as og
        import omni.timeline
        values={}
        for path in ['/World/ROS2_IMU/ReadIMU.outputs:linAcc','/World/ROS2_IMU/ReadIMU.outputs:sensorTime',
                     '/World/ROS2_IMU/Context.outputs:context','/World/ROS2_ClockTF/Time.outputs:simulationTime']:
            values[path]=str(og.Controller.get(og.Controller.attribute(path)))
        return {'windows':[(w.title,w.width,w.height) for w in ui.Workspace.get_windows()],
                'playing':omni.timeline.get_timeline_interface().is_playing(),'attributes':values}
    async def arrange():
        if mode=='graph':
            import omni.graph.window.action.action_graph_extension as action
            from omni.kit.widget.graph.graph_model import GraphModel
            window=action._extension_instance._window
            window.undock()
            for _ in range(3):await omni.kit.app.get_app().next_update_async()
            window.position_x=15;window.position_y=50;window.width=1570;window.height=900;window.focus()
            for _ in range(3):await omni.kit.app.get_app().next_update_async()
            model=window._main_widget.model;stage=omni.usd.get_context().get_stage()
            for node,pos in [('Tick',(0,0)),('Gate',(200,0)),('ReadIMU',(410,0)),('Context',(410,230)),('PublishIMU',(680,20))]:
                prim=stage.GetPrimAtPath('/World/ROS2_IMU/'+node)
                model[prim].expansion_state=GraphModel.ExpansionState.MINIMIZED
                model[prim].position=pos
            for _ in range(5):await omni.kit.app.get_app().next_update_async()
            window._main_widget.on_frame_selected_clicked()
        elif mode=='prim':
            for title in ['Action Graph']:
                w=ui.Workspace.get_window(title)
                if w:w.visible=False
            stage_window=ui.Workspace.get_window('Stage');prop=ui.Workspace.get_window('Property')
            for w,x,width in [(stage_window,10,775),(prop,790,800)]:
                w.visible=True;w.undock()
                for _ in range(3):await omni.kit.app.get_app().next_update_async()
                w.position_x=x;w.position_y=45;w.width=width;w.height=910;w.focus()
            omni.usd.get_context().get_selection().set_selected_prim_paths([
                '/World/TurtleBot3/Geometry/base_footprint/base_link/imu_link/IMU'],True)
    asyncio.ensure_future(arrange())
    return {'mode':mode,'presentation_only':True}
