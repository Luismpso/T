"""Download the three tables of the Alibaba PAI GPU trace (cluster-trace-gpu-v2020) used in Section 4.3.

Usage (from the root of the repository):
    python preliminary/pai_trace/download_trace.py [OUT_DIR]
OUT_DIR defaults to work/pai_trace, which is not versioned. About 500 MB are downloaded and about
1.3 GB of CSV files are extracted. The checksums are those published with the trace:
https://github.com/alibaba/clusterdata/tree/master/cluster-trace-gpu-v2020
"""
import hashlib
import os
import sys
import tarfile
import urllib.request

BASE = 'https://aliopentrace.oss-cn-beijing.aliyuncs.com/v2020GPUTraces/'
FILES = {
    'pai_task_table.tar.gz': 'cd1d6dc3215d2a8607ccf6b6dd952b5db776df86926c73259fea7c1499ac40e5',
    'pai_sensor_table.tar.gz': '9a0b82e8bdf3949281e4ba1423d9b4b34847e52799eecb138966de46da69c7a0',
    'pai_group_tag_table.tar.gz': '722fef30b7fb7aa50dabd79155614b5423a9d65cf45a9b26c590d57725423a14',
}

out = sys.argv[1] if len(sys.argv) > 1 else os.path.join('work', 'pai_trace')
os.makedirs(out, exist_ok=True)


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


for name, digest in FILES.items():
    archive = os.path.join(out, name)
    if not (os.path.exists(archive) and sha256(archive) == digest):
        print(f'downloading {name} ...', flush=True)
        urllib.request.urlretrieve(BASE + name, archive)
    if sha256(archive) != digest:
        sys.exit(f'checksum mismatch for {name}; delete it and try again')
    print(f'extracting {name} ...', flush=True)
    with tarfile.open(archive, 'r:gz') as tar:
        members = [m for m in tar.getmembers() if m.isfile() and m.name.endswith('.csv') and '/' not in m.name.strip('./')]
        if sys.version_info >= (3, 12):
            tar.extractall(out, members=members, filter='data')
        else:
            tar.extractall(out, members=members)
print('done:', sorted(f for f in os.listdir(out) if f.endswith('.csv')))
