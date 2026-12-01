"""Explicit, checksum-verified download. Never runs automatically at app startup."""
import argparse,hashlib,urllib.request
from pathlib import Path
FILES={'kokoro-v1.0.onnx':'7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5','voices-v1.0.bin':'bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d'}
parser=argparse.ArgumentParser(description='Kokoro English: 311 MiB model + 27 MiB voices; allow 1–2 GB working RAM, CPU supported. Runtime packages are additional. No paid services.')
parser.add_argument('--download',action='store_true',help='Download disclosed model files from public Kokoro ONNX GitHub releases.')
args=parser.parse_args()
if not args.download:parser.print_help();raise SystemExit()
root=Path(__file__).resolve().parent/'models';root.mkdir(exist_ok=True)
for name,expected in FILES.items():
    path=root/name
    if path.exists() and hashlib.sha256(path.read_bytes()).hexdigest()==expected:print(name,'already verified');continue
    temporary=path.with_suffix('.download')
    print('Downloading',name,flush=True)
    urllib.request.urlretrieve('https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/'+name,temporary)
    if hashlib.sha256(temporary.read_bytes()).hexdigest()!=expected:temporary.unlink();raise SystemExit('Checksum mismatch. Download discarded.')
    temporary.replace(path);print(name,'verified')
print('Ready. Choose Kokoro in step 3 and enable the setup readiness checkbox.')
