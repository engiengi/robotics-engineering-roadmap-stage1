"""Record real rendered RGB and physical state on the simulation timeline."""
import json
import time
from pathlib import Path
import numpy as np
from PIL import Image
import omni.replicator.core as rep
from pxr import UsdGeom, Gf
from isaacsim.core.utils.viewports import set_camera_view


class PickLiftCapture:
    def __init__(self, root, world, robot):
        self.root, self.world, self.robot = root, world, robot
        self.output = None
        self.file = None
        self.phase = 'ready'
        self.next_time = 0.
        self.index = 0
        path = '/World/OverviewCamera'
        camera = UsdGeom.Camera.Define(world.stage, path)
        camera.CreateFocalLengthAttr(.24)
        camera.CreateHorizontalApertureAttr(.36)
        camera.CreateVerticalApertureAttr(.2025)
        camera.CreateClippingRangeAttr(Gf.Vec2f(.01, 30.))
        set_camera_view(eye=np.array([1.35,-.85,.85]), target=np.array([.34,0.,.27]), camera_prim_path=path)
        self.product = rep.create.render_product(path, (1280,720))
        self.rgb = rep.AnnotatorRegistry.get_annotator('rgb')
        self.rgb.attach([self.product])

    def object_pose(self):
        prim = self.world.stage.GetPrimAtPath('/World/Object1')
        pose = UsdGeom.XformCache().GetLocalToWorldTransform(prim)
        return list(pose.ExtractTranslation()), list(pose.ExtractRotationQuat().GetImaginary())

    def request(self, req):
        action = req['action']
        if action == 'record_start':
            self.close()
            output = (self.root / req['output']).resolve()
            if not output.is_relative_to(self.root.resolve()):
                raise ValueError('Recording must stay inside the lecture folder')
            output.mkdir(parents=True, exist_ok=False)
            (output/'overview').mkdir()
            self.output = output
            self.file = (output/'frames.jsonl').open('w')
            self.next_time = self.world.current_time
            self.start_time = self.world.current_time
            self.index = 0
            self.phase = 'ready'
        elif action == 'record_stop':
            result = {'frames':self.index,'output':str(self.output.relative_to(self.root)) if self.output else None}
            self.close()
            return result
        elif action == 'phase':
            self.phase = req['phase']
        elif action == 'capture_frame':
            path = self.root / 'runtime/pick_lift_preview.jpg'
            Image.fromarray(np.asarray(self.rgb.get_data())[:,:,:3]).save(path)
            return {'path':'runtime/pick_lift_preview.jpg'}
        return {'phase':self.phase, 'sim_time':self.world.current_time}

    def step(self):
        if self.file is None or self.world.current_time+1e-7 < self.next_time:
            return
        rgb = np.asarray(self.rgb.get_data())
        if rgb.ndim != 3 or not rgb.size:
            return
        Image.fromarray(rgb[:,:,:3]).save(self.output/'overview'/f'{self.index:06}.jpg',quality=93)
        hand = self.world.stage.GetPrimAtPath('/World/Franka/panda_hand')
        xyz = UsdGeom.XformCache().GetLocalToWorldTransform(hand).ExtractTranslation()
        self.file.write(json.dumps({'frame':self.index,'sim_time':self.world.current_time,'wall_time':time.time(),
            'elapsed':self.world.current_time-self.start_time,'phase':self.phase,
            'q':self.robot.get_joint_positions().tolist(), 'hand_xyz':list(xyz),
            'box_xyz':self.object_pose()[0]})+'\n')
        self.file.flush()
        self.index += 1
        self.next_time += 1/30

    def close(self):
        if self.file:
            self.file.close()
        self.file = None
