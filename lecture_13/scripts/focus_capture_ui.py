"""Frame the real Isaac Sim UI for lecture screenshots (rc22 capture tooling)."""
def focus(request):
    import omni.ui as ui
    import omni.graph.window.action.action_graph_extension as action
    window=action._extension_instance._window
    if window is None:
        raise RuntimeError('Open the graph with control.py graph first')
    if request.get('inspect'):
        return {'windows':[(w.title,w.width,w.height) for w in ui.Workspace.get_windows()],
                'docked':window.docked,
                'view':{'zoom':window._main_widget._graph_view.zoom},
                'widget_methods':[name for name in dir(window._main_widget) if any(key in name for key in ['catalog','frame','graph','split'])]}
    import asyncio
    import omni.kit.app
    import omni.usd
    async def frame():
        window.undock()
        for _ in range(3):await omni.kit.app.get_app().next_update_async()
        window.position_x=20;window.position_y=60
        window.width=1560;window.height=880
        window.focus()
        for _ in range(3):await omni.kit.app.get_app().next_update_async()
        if request.get('compact'):
            from omni.kit.widget.graph.graph_model import GraphModel
            model=window._main_widget.model
            stage=omni.usd.get_context().get_stage()
            for node,position in [('Tick',(0,0)),('Context',(0,100)),('Publish',(270,45))]:
                prim=stage.GetPrimAtPath('/World/ROS2_3d/'+node)
                model[prim].expansion_state=GraphModel.ExpansionState.MINIMIZED
                model[prim].position=position
            for _ in range(5):await omni.kit.app.get_app().next_update_async()
        window._main_widget.on_frame_selected_clicked()
    asyncio.ensure_future(frame())
    return {'window':'Action Graph','presentation_only':True}
