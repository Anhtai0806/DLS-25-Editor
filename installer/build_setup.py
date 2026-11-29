"""Build a self-contained installer from a prepared payload directory."""
import pathlib
import struct
import subprocess
import sys
import tempfile
import zipfile

payload, output = map(pathlib.Path, sys.argv[1:3])
csc = pathlib.Path(r'C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe')
with tempfile.TemporaryDirectory() as temp:
    stub = pathlib.Path(temp) / 'stub.exe'
    archive = pathlib.Path(temp) / 'payload.zip'
    subprocess.run([str(csc), '/nologo', '/target:winexe', '/reference:System.IO.Compression.FileSystem.dll',
                    '/out:' + str(stub), str(pathlib.Path(__file__).with_name('Setup.cs'))], check=True)
    with zipfile.ZipFile(archive, 'w', allowZip64=True) as bundle:
        for path in payload.rglob('*'):
            if path.is_file():
                method = zipfile.ZIP_STORED if path.suffix.lower() == '.apk' else zipfile.ZIP_DEFLATED
                bundle.write(path, path.relative_to(payload), compress_type=method)
    with output.open('wb') as out, stub.open('rb') as src:
        import shutil
        shutil.copyfileobj(src, out)
        with archive.open('rb') as src:
            shutil.copyfileobj(src, out)
        out.write(struct.pack('<q', archive.stat().st_size))
