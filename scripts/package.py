"""Package only published manifest entries and check every archived file."""
from zipfile import ZIP_DEFLATED, ZipFile
from verify_release import ROOT, parsed, verify_zip


def main():
    manifest=(ROOT/"SHA256SUMS").read_bytes()
    paths=sorted([*parsed(manifest),"SHA256SUMS"])
    dest=ROOT/"jitter-buckets-artifact.zip"
    with ZipFile(dest,"w",compression=ZIP_DEFLATED,compresslevel=6) as archive:
        for name in paths:
            archive.write(ROOT/name,"14-jitter-buckets/"+name)
    count,_=verify_zip(dest,manifest)
    print(f"Packaged and verified {count} files, {dest.stat().st_size} bytes.")


if __name__=="__main__":
    main()
