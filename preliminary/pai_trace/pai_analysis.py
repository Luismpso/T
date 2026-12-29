"""Analysis of the Alibaba PAI GPU trace (cluster-trace-gpu-v2020) for Section 4.3 of the dissertation.

Usage (from the root of the repository, after download_trace.py):
    python preliminary/pai_trace/pai_analysis.py [DATA_DIR] [OUT_JSON]
DATA_DIR defaults to work/pai_trace and OUT_JSON to preliminary/pai_trace/results/pai_results.json.

1. Usage against request, per instance of the tasks that terminated normally:
   peak memory / requested memory, average CPU / requested CPU, average GPU / requested GPU.
2. Repeated jobs (same group tag, same task role): for each run, the rule
   R = (1 + margin) * max(peak memory of the last k runs that had already finished)
   is compared with the peak memory of the run (coverage) and with its request (saving).
   All k are evaluated on the same runs: those with at least KMAX finished previous runs.
"""
import heapq
import json
import sys
from collections import deque

import numpy as np
import pandas as pd

DATA = sys.argv[1] if len(sys.argv) > 1 else 'work/pai_trace'
OUT = sys.argv[2] if len(sys.argv) > 2 else 'preliminary/pai_trace/results/pai_results.json'
KS = [1, 2, 3, 5, 10]
KMAX = max(KS)
MARGINS = [0.0, 0.1, 0.2, 0.5]

task = pd.read_csv(f'{DATA}/pai_task_table.csv', header=None,
                   names=['job_name', 'task_name', 'inst_num', 'status', 'start_time', 'end_time',
                          'plan_cpu', 'plan_mem', 'plan_gpu', 'gpu_type'],
                   usecols=['job_name', 'task_name', 'status', 'start_time', 'end_time',
                            'plan_cpu', 'plan_mem', 'plan_gpu'])
sensor = pd.read_csv(f'{DATA}/pai_sensor_table.csv', header=None,
                     names=['job_name', 'task_name', 'worker_name', 'inst_id', 'machine', 'gpu_name',
                            'cpu_usage', 'gpu_wrk_util', 'avg_mem', 'max_mem', 'avg_gpu_wrk_mem',
                            'max_gpu_wrk_mem', 'read', 'write', 'read_count', 'write_count'],
                     usecols=['job_name', 'task_name', 'inst_id', 'cpu_usage', 'gpu_wrk_util', 'max_mem'])
group = pd.read_csv(f'{DATA}/pai_group_tag_table.csv', header=None,
                    names=['inst_id', 'user', 'gpu_type_spec', 'group', 'workload'],
                    usecols=['inst_id', 'group'])

res = {'n_tasks': int(len(task)), 'n_sensor_rows': int(len(sensor)), 'n_jobs_group_table': int(len(group))}

# ---------------------------------------------------------------- 1. usage against request
term = task[task.status == 'Terminated']
inst = sensor.merge(term, on=['job_name', 'task_name'], how='inner')
res['n_instances_terminated'] = int(len(inst))
grid = np.round(np.arange(0, 1.5001, 0.02), 2)
cdf = {}
for name, num, den in [('memory', 'max_mem', 'plan_mem'), ('cpu', 'cpu_usage', 'plan_cpu'), ('gpu', 'gpu_wrk_util', 'plan_gpu')]:
    d = inst[[num, den]].dropna()
    d = d[(d[den] > 0) & (d[num] >= 0)]
    r = np.array(d[num] / d[den], dtype=float)
    r.sort()
    cdf[name] = {
        'n': int(len(r)),
        'median': float(np.median(r)),
        'p90': float(np.quantile(r, 0.9)),
        'share_above_1': float((r > 1).mean()),
        'share_below_0.5': float((r < 0.5).mean()),
        'cdf': [[float(x), float(np.searchsorted(r, x, side='right') / len(r))] for x in grid],
    }
res['usage_vs_request'] = cdf

# ---------------------------------------------------------------- 2. repeated jobs
job_inst = sensor[['job_name', 'inst_id']].drop_duplicates('job_name')
peak = sensor.groupby(['job_name', 'task_name'], as_index=False)['max_mem'].max()
runs = (term[['job_name', 'task_name', 'start_time', 'end_time', 'plan_mem']]
        .merge(peak, on=['job_name', 'task_name'])
        .merge(job_inst, on='job_name')
        .merge(group, on='inst_id'))
runs = runs.dropna(subset=['group', 'start_time', 'end_time', 'plan_mem', 'max_mem'])
runs = runs[(runs.plan_mem > 0) & (runs.max_mem > 0) & (runs.end_time >= runs.start_time)]
res['n_runs_with_group'] = int(len(runs))
runs = runs.sort_values(['group', 'task_name', 'start_time'])

# number of finished previous runs available to each run, and the rule for each k
n_prev_all = []
eval_rows = []   # (plan_mem, peak, [max of last k peaks for k in KS])
for (_, _), g in runs.groupby(['group', 'task_name'], sort=False):
    st = g.start_time.to_numpy(); en = g.end_time.to_numpy()
    pk = g.max_mem.to_numpy(); pm = g.plan_mem.to_numpy()
    pending = []            # heap of (end_time, idx) of runs started but not yet finished
    finished = deque(maxlen=KMAX)   # peaks of finished runs, in order of end time
    n_fin = 0
    for i in range(len(g)):
        while pending and pending[0][0] <= st[i]:
            e, j = heapq.heappop(pending)
            finished.append(pk[j]); n_fin += 1
        n_prev_all.append(n_fin)
        if n_fin >= KMAX:
            last = list(finished)
            eval_rows.append((pm[i], pk[i], [max(last[-k:]) for k in KS]))
        heapq.heappush(pending, (en[i], i))

n_prev_all = np.array(n_prev_all)
res['share_runs_with_at_least_k_previous'] = {str(k): float((n_prev_all >= k).mean()) for k in range(0, 11)}
res['n_eval_runs'] = len(eval_rows)
pm = np.array([r[0] for r in eval_rows]); pk = np.array([r[1] for r in eval_rows])
mx = np.array([r[2] for r in eval_rows])            # shape (n, len(KS))
res['original_request'] = {'coverage': float((pk <= pm).mean())}
rule = {}
for m in MARGINS:
    rule[str(m)] = {}
    for j, k in enumerate(KS):
        R = (1 + m) * mx[:, j]
        rule[str(m)][str(k)] = {
            'coverage': float((pk <= R).mean()),
            'aggregate_saving': float(1 - R.sum() / pm.sum()),
            'median_saving': float(np.median(1 - R / pm)),
            'share_increase': float((R > pm).mean()),
        }
res['rule'] = rule
json.dump(res, open(OUT, 'w'), indent=1)
print(json.dumps({k: v for k, v in res.items() if k not in ('usage_vs_request', 'rule')}, indent=1))
for name, c in cdf.items():
    print(name, {k: v for k, v in c.items() if k != 'cdf'})
print('original', res['original_request'])
for m in MARGINS:
    print('margin', m, {k: {kk: round(vv, 3) for kk, vv in v.items()} for k, v in rule[str(m)].items()})
