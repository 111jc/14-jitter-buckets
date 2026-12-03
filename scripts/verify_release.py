"""Check an entire local release tree or a Zenodo/GitHub source ZIP, by SHA-256."""
import argparse
import hashlib
import subprocess
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = {"paper/en.pdf","paper/zh.pdf","paper/en.tex","paper/zh.tex","paper/references.bib",
            "AUDIT.md","src/hardware.py","src/replay.py","scripts/reproduce.py","proof/Partition.lean",
            "CITATION.cff",".zenodo.json","LICENSE","LICENSES/CC-BY-4.0.txt","audit/retest-results.json"}


def checksum(blob):
    return hashlib.sha256(blob).hexdigest()


def parsed(data):
    result={}
    for row in data.decode("utf-8").splitlines():
        digest,path=row.split("  ",1)
        parts=PurePosixPath(path)
        assert len(digest)==64 and set(digest)<=set("0123456789abcdef")
        assert path not in result and not parts.is_absolute() and ".." not in parts.parts and "\\" not in path
        result[path]=digest
    assert REQUIRED<=result.keys()
    return result


def verify_zip(path, reference_manifest):
    with ZipFile(path) as archive:
        files=[n for n in archive.namelist() if not n.endswith("/")]
        assert len(files)==len(set(files)), "duplicate ZIP entries"
        manifests=[n for n in files if PurePosixPath(n).name=="SHA256SUMS"]
        assert len(manifests)==1
        name=manifests[0]
        prefix=name[:-len("SHA256SUMS")]
        content=archive.read(name)
        assert content==reference_manifest, "downloaded manifest differs from the audited manifest"
        expected=parsed(content)
        assert set(files)=={prefix+n for n in [*expected,"SHA256SUMS"]}, "file set differs"
        for n,digest in expected.items():
            if checksum(archive.read(prefix+n))!=digest:
                raise ValueError(f"archive mismatch: {n}")
    return len(expected)+1, prefix


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--zip",type=Path)
    p.add_argument("--manifest",type=Path,default=ROOT/"SHA256SUMS")
    p.add_argument("--write",action="store_true",help="release maintainer: hash the staged tree")
    args=p.parse_args()
    if args.write:
        files=subprocess.check_output(["git","ls-files","-z"],cwd=ROOT).decode().rstrip("\0").split("\0")
        files=sorted(n for n in files if n and n!="SHA256SUMS")
        listing="".join(f"{checksum((ROOT/n).read_bytes())}  {n}\n" for n in files).encode()
        parsed(listing)
        args.manifest.write_bytes(listing)
    content=args.manifest.read_bytes()
    if args.zip:
        n,prefix=verify_zip(args.zip,content)
        print(f"ZIP verified: {n} files including the matching manifest; root: {prefix}")
    else:
        expected=parsed(content)
        for n,digest in expected.items():
            if checksum((ROOT/n).read_bytes())!=digest:
                raise ValueError(f"working tree mismatch: {n}")
        print(f"Verified {len(expected)} payload files plus SHA256SUMS.")


if __name__=="__main__":
    main()
