import json
from unittest.mock import Mock
import pytest
from tools import eval_g15 as g
from perception.dds_usage import DDSUsage,DailyCapExceeded

@pytest.fixture(autouse=True)
def isolated(tmp_path,monkeypatch):
    monkeypatch.setenv('HOME',str(tmp_path/'home'))
    monkeypatch.setenv('RP_DDS_USAGE_PATH',str(tmp_path/'usage.jsonl'))
    monkeypatch.setenv('DDS_API_TOKEN','unit-test-fake')
    monkeypatch.setenv('DDS_API_TOKEN_FILE',str(tmp_path/'token'))
    monkeypatch.setenv('RP_GDINO15_ALLOW_UPLOAD','1')
    monkeypatch.setenv('RP_DDS_DAILY_CAP','50')

def client():
    c=Mock();c.detect.return_value=dict(ok=True,model=g.MODEL,objects=[dict(category='red mug',bbox=[10,10,20,20],score=.8)],extra={'preserved':True})
    return c

def collect(out,seeds=(1000,),c=None):
    c=c or client()
    g.collect(out,'tune',list(seeds),len(seeds),client=c,renderer=lambda seed:(b'fake jpeg',[640,480]))
    return c

def test_save_resume_ledger(tmp_path):
    c=collect(tmp_path)
    raw=g.load(tmp_path,'tune',1000)
    assert raw['response']['extra']=={'preserved':True}
    assert len(raw['frame_sha256'])==64
    assert raw['model']==g.MODEL and raw['prompt']==g.prompt()
    g.collect(tmp_path,'tune',[1000],0,client=c,renderer=Mock(side_effect=AssertionError))
    assert c.detect.call_count==1
    rows=[json.loads(line) for line in (tmp_path/'usage.jsonl').read_text().splitlines()]
    assert [r['event'] for r in rows]==['call','completion']
    assert rows[1]['success'] is True

@pytest.mark.parametrize('maximum',[None,0,1])
def test_max_calls(tmp_path,maximum):
    c=client()
    with pytest.raises(ValueError): g.collect(tmp_path,'tune',[1000,1001],maximum,client=c,renderer=Mock(side_effect=AssertionError))
    c.detect.assert_not_called()
    assert not (tmp_path/'usage.jsonl').exists()

def test_no_freeze_no_eval(tmp_path):
    with pytest.raises(ValueError,match='without freeze'): g.score(tmp_path,'eval',[100000])

def test_labels():
    for cls,phrase in g.vocab().items():
        assert g.map_label(phrase.upper()+' .')==cls
        assert g.map_label(cls) is None
    assert g.map_label('red box') is None
    assert g.map_label('unknown') is None

def test_metrics():
    row=dict(seed=1,frame_size=[640,480],response=dict(objects=[dict(category='red mug',bbox=[10,10,20,20],score=.8),dict(label='blue cup',bbox=[5,5,10,10],score=.9)]))
    truth={1:[dict(class_id='mug',box=[10,10,20,20]),dict(class_id='can',box=[30,30,40,40])]}
    m=g.metrics([row],truth,dict(score_threshold=.5,area_cap=1))
    assert m['selection']['correct']==1 and m['selection']['n']==2
    assert m['absent_specificity']['correct']==6 and m['absent_specificity']['n']==7
    assert m['wrong_total']==1 and m['no_detection']==1
    assert g.stat(180,300)['wilson95']==pytest.approx([.543636,.653833],abs=.00001)

def test_daily_cap(tmp_path,monkeypatch):
    monkeypatch.setenv('RP_DDS_DAILY_CAP','0');c=client()
    with pytest.raises(DailyCapExceeded): collect(tmp_path,c=c)
    c.detect.assert_not_called()

def test_pending_no_retry(tmp_path):
    c=client();c.detect.side_effect=RuntimeError('mock failure')
    with pytest.raises(RuntimeError): collect(tmp_path,c=c)
    assert g.rawpath(tmp_path,'tune',1000).with_suffix('.pending.json').exists()
    with pytest.raises(RuntimeError,match='unresolved'): collect(tmp_path,c=client())
    rows=[json.loads(x) for x in (tmp_path/'usage.jsonl').read_text().splitlines()]
    assert rows[-1]['success'] is False

def test_upload_gate(tmp_path,monkeypatch):
    monkeypatch.delenv('RP_GDINO15_ALLOW_UPLOAD');c=client()
    with pytest.raises(ValueError,match='approval'): collect(tmp_path,c=c)
    c.detect.assert_not_called()

def test_truth_and_full_counts():
    tune=g.truth_records('tune');ev=g.truth_records('eval')
    assert set(tune)==set(range(1000,1020))
    assert set(ev)==set(range(100000,100100))
    assert sum(map(len,ev.values()))==300
    assert sum(9-len({t['class_id'] for t in ts}) for ts in ev.values())==620

def test_freeze_tamper_and_score(tmp_path):
    c=client();c.detect.return_value={'ok':True,'objects':[]}
    collect(tmp_path,range(1000,1020),c)
    frozen=g.freeze(tmp_path)
    assert frozen['policy']['area_cap']==1
    assert g.verify_freeze(tmp_path)['sha256']==frozen['sha256']
    result=g.score(tmp_path,'tune',g.seeds_for('tune'))
    assert result['complete'] and result['groups']['include_all']['selection']['n']==61
    with pytest.raises(ValueError,match='exists'): g.freeze(tmp_path)
    raw=g.rawpath(tmp_path,'tune',1000);raw.write_text(raw.read_text()+'\n')
    with pytest.raises(ValueError,match='changed'): g.verify_freeze(tmp_path)

def test_plan_and_cli(tmp_path,capsys):
    g.main(['--plan','--split','tune','--count','20','--out',str(tmp_path)])
    assert json.loads(capsys.readouterr().out)['estimated_cost_cny']==2
    g.main(['--plan','--split','eval','--start','100000','--count','30','--out',str(tmp_path)])
    assert json.loads(capsys.readouterr().out)['expected_calls']==30
    with pytest.raises(SystemExit) as e:g.main(['--run','--count','1','--out',str(tmp_path)])
    assert e.value.code==2

def test_clip_and_label_diagnostics():
    row=dict(seed=1,frame_size=[640,480],response=dict(objects=[dict(category='blue cup',bbox=[600,400,640.4,480.2],score=.8),dict(category='bottle',bbox=[1,1,2,2],score=.9),dict(category='alien',bbox=[1,1,2,2],score=.9)]))
    policy=dict(score_threshold=.5,area_cap=1)
    assert g.select(row,policy)['cup']['box']==[600,400,640,480]
    m=g.metrics([row],{1:[dict(class_id='cup',box=[600,400,640,480])]},policy)
    assert m['selection']['correct']==1
    assert m['ambiguous_labels']==1 and m['unmapped_labels']==1

def test_eval30_denominators():
    truth=g.truth_records('eval')
    rows=[dict(seed=s,frame_size=[640,480],response=dict(objects=[])) for s in range(100000,100030)]
    m=g.metrics(rows,truth,dict(score_threshold=.5,area_cap=1))
    assert m['selection']['n']==90 and m['absent_specificity']['n']==186
