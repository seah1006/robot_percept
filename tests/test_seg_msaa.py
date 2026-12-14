"""Panda segmentation IDs must not pass through an MSAA colour resolve."""
import numpy as np
import mujoco
from sim.env import SimEnv

def test_seg_context_preserves_rgb_and_depth_pass():
    with SimEnv(seed=0,width=320,height=240) as env:
        before=env.render_rgbd(segmentation=False)
        pack=env.render_rgbd()
        assert env.model.vis.quality.offsamples==4
        assert env._renderer is not env._seg_renderer
        assert np.array_equal(before['rgb'],pack['rgb'])
        # A directly created offsamples=0 renderer is the pixel-exact reference.
        samples=env.model.vis.quality.offsamples
        env.model.vis.quality.offsamples=0
        try:r=mujoco.Renderer(env.model,height=env.height,width=env.width)
        finally:env.model.vis.quality.offsamples=samples
        try:
            opt=mujoco.MjvOption(); opt.geomgroup[3]=0
            r.enable_segmentation_rendering(); r.update_scene(env.data,camera=env.cam,scene_option=opt)
            raw=r.render(); valid=(raw[...,1]==int(mujoco.mjtObj.mjOBJ_GEOM)) & (raw[...,0]>=0)
            ref=np.full(pack['seg'].shape,-1,np.int32)
            ref[valid]=env._geom_objects[raw[...,0][valid]]
            assert np.array_equal(ref,pack['seg'])
            import cv2
            n,l,s,_=cv2.connectedComponentsWithStats((ref==0).astype(np.uint8),8)
            assert n==2
            assert s[1,4]>100
            assert s[1,2]<100 and s[1,3]<100
        finally:r.close()
        assert np.array_equal(before['depth'],env.render_rgbd(segmentation=False)['depth'])
        assert 'seg' not in env.render_rgbd(depth=False,segmentation=False)
        env.close()
        assert env._renderer is None and env._seg_renderer is None

def test_seg_renderer_recompiled_and_tracks_state():
    with SimEnv(seed=1,width=160,height=120) as env:
        first=env.render_rgbd(); old=env._seg_renderer
        env._dirty=True; env.reset(seed=2)
        assert env._seg_renderer is None
        second=env.render_rgbd()
        assert env._seg_renderer is not old
        assert not np.array_equal(first['seg'],second['seg'])
