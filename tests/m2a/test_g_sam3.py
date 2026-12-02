import numpy as np
from m2a.percept.sam3_adapter import filter_instances
from m2a.percept.o3 import O3

def square(shape,y0,y1,x0,x1):
    m=np.zeros(shape,bool); m[y0:y1,x0:x1]=True; return m

def test_post_filter_large_outside_robot_and_nms():
    shape=(20,20); table=square(shape,2,18,2,18); robot=square(shape,8,13,8,13); good=square(shape,3,7,3,7); duplicate=good.copy(); duplicate[6,6]=False; large=square(shape,1,19,1,19); outside=square(shape,0,4,16,20); on_robot=square(shape,8,13,8,13)
    out,scores,labels=filter_instances(np.asarray([good,duplicate,large,outside,on_robot]),[.9,.8,.99,.95,.92],['good','dup','large','outside','robot'],table_mask=table,robot_mask=robot,min_pixels=4,max_area_fraction=.5,min_table_fraction=.8,max_robot_fraction=.1,nms_iou=.7)
    assert out.shape==(1,*shape); assert labels.tolist()==['good']; assert np.allclose(scores,[.9])

def test_post_filter_empty_shape_and_unknown_setting():
    import pytest
    out,scores,labels=filter_instances(np.empty((0,5,6),bool),[],[]); assert out.shape==(0,5,6) and not len(scores) and not len(labels)
    with pytest.raises(TypeError): filter_instances(np.empty((0,5,6),bool),[],[],made_up=1)

def test_importing_sam3_keeps_o3_default_proposal_mode_unchanged():
    assert O3.__init__.__defaults__[6]=='plateau'; assert O3().seg=='plateau'
