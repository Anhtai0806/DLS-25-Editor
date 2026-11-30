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
        installed = []
        for path in payload.rglob('*'):
            if path.is_file():
                method = zipfile.ZIP_STORED if path.suffix.lower() == '.apk' else zipfile.ZIP_DEFLATED
                name = path.relative_to(payload).as_posix()
                if name.split('/')[0].lower() in ('backups', 'data'):
                    continue
                bundle.write(path, name, compress_type=method)
                installed.append(name)
        for name in ('Go_cai_dat.bat', 'uninstall.ps1'):
            bundle.write(pathlib.Path(__file__).with_name(name), name, compress_type=zipfile.ZIP_DEFLATED)
            installed.append(name)
        installed.append('installed-files.txt')
        bundle.writestr('installed-files.txt', '\n'.join(installed), compress_type=zipfile.ZIP_DEFLATED)
    with output.open('wb') as out, stub.open('rb') as src:
        import shutil
        shutil.copyfileobj(src, out)
        with archive.open('rb') as src:
            shutil.copyfileobj(src, out)
        out.write(struct.pack('<q', archive.stat().st_size))
