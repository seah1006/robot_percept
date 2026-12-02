"""SAM 3 text-prompt proposals isolated from the torch-free simulation process."""
from __future__ import annotations
import os, pickle, struct, subprocess, sys
from dataclasses import dataclass
import numpy as np

DEFAULT_PROMPTS = ('wooden board', 'small wooden part', 'wooden dowel', 'cam lock', 'metal bracket', 'blue block')
# 임의 지정: confidence/area/overlap gates and cross-prompt mask NMS threshold.
DEFAULT_FILTERS = dict(score_min=.30, min_pixels=20, max_area_fraction=.18,
                       min_table_fraction=.70, max_robot_fraction=.05, nms_iou=.75)
SAM_PYTHON = os.path.expanduser('~/m2a_venvs/sam3/bin/python')


def mask_iou(a, b):
    inter = np.count_nonzero(a & b)
    return inter / max(np.count_nonzero(a | b), 1)


def filter_instances(masks, scores, labels, *, table_mask=None, robot_mask=None, **overrides):
    """Apply arbitrary engineering gates (임의 지정), then score-ordered mask NMS."""
    cfg = dict(DEFAULT_FILTERS)
    unknown = set(overrides) - set(cfg)
    if unknown:
        raise TypeError(f'unknown filter settings: {sorted(unknown)}')
    cfg.update(overrides)
    masks = np.asarray(masks, dtype=bool)
    if masks.ndim == 2:
        masks = masks[None]
    scores = np.asarray(scores, dtype=np.float32)
    labels = np.asarray(labels, dtype=str)
    if not (len(masks) == len(scores) == len(labels)):
        raise ValueError('masks, scores and labels must have equal length')
    if not len(masks):
        shape = masks.shape[1:] if masks.ndim == 3 else (0, 0)
        return np.empty((0, *shape), bool), scores[:0], labels[:0]
    area_total = masks.shape[1] * masks.shape[2]
    kept = []
    for i in np.argsort(scores)[::-1]:
        mask = masks[i]; area = int(mask.sum())
        if scores[i] < cfg['score_min'] or area < cfg['min_pixels']:
            continue
        if area / area_total > cfg['max_area_fraction']:
            continue
        if table_mask is not None and np.count_nonzero(mask & table_mask) / area < cfg['min_table_fraction']:
            continue
        if robot_mask is not None and np.count_nonzero(mask & robot_mask) / area > cfg['max_robot_fraction']:
            continue
        if any(mask_iou(mask, masks[j]) >= cfg['nms_iou'] for j in kept):
            continue
        kept.append(int(i))
    return masks[kept], scores[kept], labels[kept]


def table_region(depth, K, T_table_cam, table_size_xy, margin=.02):
    """Calibrated table footprint; margin=.02 m is 임의 지정."""
    from .geometry import backproject
    cloud = backproject(np.asarray(depth), np.asarray(K), np.asarray(T_table_cam))
    x, y = cloud[..., 0], cloud[..., 1]
    sx, sy = np.asarray(table_size_xy, dtype=float) / 2 + margin
    return np.isfinite(depth) & (depth > 0) & (abs(x) < sx) & (abs(y) < sy)


def _read(stream):
    head = stream.read(8)
    if len(head) < 8: return None
    return pickle.loads(stream.read(struct.unpack('<Q', head)[0]))


def _write(stream, obj):
    data = pickle.dumps(obj, protocol=4)
    stream.write(struct.pack('<Q', len(data)) + data); stream.flush()


class _Sam3Runtime:
    """Torch-owning implementation; construct only in the model worker."""
    def __init__(self, device='cuda', dtype='float16'):
        import torch
        from transformers import Sam3Model, Sam3Processor
        self.torch, self.device, self.dtype = torch, device, getattr(torch, dtype)
        self.processor = Sam3Processor.from_pretrained('facebook/sam3', local_files_only=True)
        self.model = Sam3Model.from_pretrained('facebook/sam3', local_files_only=True,
            torch_dtype=self.dtype).to(device).eval()

    def raw(self, rgb, prompts=DEFAULT_PROMPTS):
        torch, proc = self.torch, self.processor
        rgb = np.asarray(rgb, dtype=np.uint8)
        image = proc(images=rgb, return_tensors='pt')
        pixels = image['pixel_values'].to(device=self.device, dtype=self.dtype)
        text = proc(text=list(prompts), return_tensors='pt')
        ids, attention = text['input_ids'].to(self.device), text['attention_mask'].to(self.device)
        masks, scores, labels = [], [], []
        with torch.inference_mode():
            vision = self.model.get_vision_features(pixels)  # exactly once per image
            for i, prompt in enumerate(prompts):
                output = self.model(vision_embeds=vision, input_ids=ids[i:i+1], attention_mask=attention[i:i+1])
                result = proc.post_process_instance_segmentation(output, threshold=0.3, mask_threshold=0.5,
                    target_sizes=[tuple(rgb.shape[:2])])[0]
                pm = result['masks'].detach().cpu().numpy().astype(bool)
                ps = result['scores'].detach().float().cpu().numpy()
                masks.extend(pm); scores.extend(ps.tolist()); labels.extend([prompt] * len(pm))
        return (np.asarray(masks, bool).reshape((-1, *rgb.shape[:2])),
                np.asarray(scores, np.float32), np.asarray(labels, dtype=str))

    def segment(self, rgb, prompts=DEFAULT_PROMPTS, table_mask=None, robot_mask=None, filters=None):
        masks, scores, labels = self.raw(rgb, prompts)
        return filter_instances(masks, scores, labels, table_mask=table_mask,
            robot_mask=robot_mask, **(filters or {}))


def serve(device='cuda', dtype='float16'):
    out = os.fdopen(os.dup(1), 'wb'); os.dup2(2, 1)
    runtime = _Sam3Runtime(device, dtype); _write(out, 'ready')
    while (request := _read(sys.stdin.buffer)) is not None:
        try:
            result = runtime.segment(**request)
            _write(out, dict(ok=True, masks=result[0], scores=result[1], labels=result[2]))
        except Exception as exc:
            _write(out, dict(ok=False, error=f'{type(exc).__name__}: {exc}'))


@dataclass
class Sam3Subprocess:
    """Torch-free client exposing segment_text/segment."""
    device: str = 'cuda'
    dtype: str = 'float16'
    root: str | None = None

    def __post_init__(self):
        root = self.root or os.getcwd()
        env = dict(os.environ, HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', PYTHONPATH=root,
            LD_LIBRARY_PATH=os.path.expanduser('~/miniforge3/envs/robot_percept_rocm/lib'),
            HSA_ENABLE_DXG_DETECTION='1', TORCH_ROCM_AOTRITON_ENABLE_EXPERIMENTAL='1')
        env.pop('MUJOCO_GL', None)
        # GPU ownership is capped at 285 s, as required by the shared ROCm host.
        command = ['flock', '-w', '900', '/tmp/rp_measure.lock', 'flock', '-w', '900',
                   '/tmp/rp_gpu.lock', 'timeout', '285', SAM_PYTHON, '-m',
                   'm2a.percept.sam3_adapter', '--serve', self.device, self.dtype]
        if not self.device.startswith('cuda'):
            command = [SAM_PYTHON, '-m', 'm2a.percept.sam3_adapter', '--serve', self.device, self.dtype]
        self.proc = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=env, cwd=root)
        if _read(self.proc.stdout) != 'ready': raise RuntimeError('SAM 3 worker failed to start')

    def segment(self, rgb, prompts=DEFAULT_PROMPTS, *, table_mask=None, robot_mask=None, filters=None):
        _write(self.proc.stdin, dict(rgb=np.ascontiguousarray(rgb), prompts=tuple(prompts),
            table_mask=table_mask, robot_mask=robot_mask, filters=filters))
        response = _read(self.proc.stdout)
        if response is None or not response.get('ok'):
            raise RuntimeError('SAM 3 worker exited' if response is None else response['error'])
        return response['masks'], response['scores'], response['labels']

    def segment_text(self, rgb, prompts):
        return self.segment(rgb, prompts)

    def close(self):
        if self.proc.poll() is None:
            self.proc.stdin.close(); self.proc.wait(timeout=10)


if __name__ == '__main__' and len(sys.argv) >= 2 and sys.argv[1] == '--serve':
    serve(sys.argv[2] if len(sys.argv)>2 else 'cuda', sys.argv[3] if len(sys.argv)>3 else 'float16')
