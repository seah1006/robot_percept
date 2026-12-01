"""Diag (read-only): ACT VAE latent leakage. L1 on exact training inputs with posterior z (train path) vs prior z=0 (inference path).

Usage (m2a_lerobot env, run from repo root): python diag_latent.py <policy_dir> <out.json> [n_batches]
"""
import json, sys
from pathlib import Path
import numpy as np
import torch
from torch.utils.data import default_collate
from m2a.data.train_act import act_api, tensors
from m2a.data.frame_cache import chunk_indices
from m2a.learn.rocm_compat import torchvision_import

policy_path, out = Path(sys.argv[1]), Path(sys.argv[2])
nb = int(sys.argv[3]) if len(sys.argv) > 3 else 25
torch.manual_seed(0); torch.set_num_threads(4)
with torchvision_import():
    from lerobot.configs.policies import PreTrainedConfig
_, _, _, Policy, processors = act_api()
cfg = PreTrainedConfig.from_pretrained(policy_path); cfg.device = 'cpu'
model = Policy.from_pretrained(policy_path, config=cfg, strict=True)
stats = torch.load(policy_path / 'm2a_stats.pt', map_location='cpu', weights_only=True)
pre, post = processors(cfg, stats)
C = Path.home() / 'm2a_data/f3/absolute/cache'
fr = {k: np.load(C / f'{k}.npy', mmap_mode='r') for k in ('index', 'state', 'action')}
fr['wrist'] = np.load(C / 'wrist.u8.npy', mmap_mode='r'); fr['mask'] = np.load(C / 'mask.u8.npy', mmap_mode='r')
N = len(fr['index']); rng = np.random.default_rng(41)
std = stats['action']['std'].numpy()

def get(i):
    ep, task, end = map(int, fr['index'][i]); idx, pad = chunk_indices(i, end, cfg.chunk_size)
    wrist = torch.from_numpy(fr['wrist'][i].copy()).permute(2, 0, 1).float().div(255)
    e = dict(tensors(wrist, torch.from_numpy(fr['mask'][i].copy()), torch.from_numpy(fr['state'][i].copy())),
             action=torch.from_numpy(fr['action'][idx].copy()), action_is_pad=torch.from_numpy(pad))
    return e

def set_dropout_eval(m):
    for mod in m.modules():
        if isinstance(mod, torch.nn.Dropout): mod.eval()

rows = {'l1_posterior': [], 'kld': [], 'l1_prior': [], 'pos_mm_prior_first5': [], 'pos_mm_posterior_first5': []}
with torch.no_grad():
    for b in range(nb):
        batch = pre(default_collate([get(int(i)) for i in rng.integers(N, size=8)]))
        model.train(); set_dropout_eval(model)
        loss, ld = model(dict(batch))
        rows['l1_posterior'].append(float(ld['l1_loss'])); rows['kld'].append(float(ld.get('kld_loss', float('nan'))))
        # posterior actions (normalized) -> mm via std
        bi = dict(batch); bi['observation.images'] = [bi[k] for k in cfg.image_features]
        a_hat_post, _ = model.model(bi)
        model.eval()
        a_hat_prior, _ = model.model(bi)
        m = (~batch['action_is_pad']).unsqueeze(-1).float()
        rows['l1_prior'].append(float(((a_hat_prior - batch['action']).abs() * m).sum() / (m.sum() * a_hat_prior.shape[-1])))
        gt = batch['action'][:, :5, :3].numpy(); valid = ~batch['action_is_pad'][:, :5].numpy()
        for name, ah in (('pos_mm_prior_first5', a_hat_prior), ('pos_mm_posterior_first5', a_hat_post)):
            d = (ah[:, :5, :3].numpy() - gt) * std[:3]
            rows[name].append(float(np.linalg.norm(d, axis=-1)[valid].mean() * 1000))
summary = {k: round(float(np.nanmean(v)), 4) for k, v in rows.items()}
summary.update(policy=str(policy_path), batches=nb, batch_size=8, kl_weight=getattr(cfg, 'kl_weight', None), use_vae=getattr(cfg, 'use_vae', None))
out.write_text(json.dumps(summary, indent=1)); print(json.dumps(summary))
