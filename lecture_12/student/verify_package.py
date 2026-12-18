#!/usr/bin/env python3
"""Compare an existing course folder with the manifest inside the supplied ZIP."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import zipfile

p = argparse.ArgumentParser(description='현재 배포 ZIP과 강의 폴더의 파일을 비교합니다. 파일은 수정하지 않습니다.')
p.add_argument('archive', type=Path, help='현재 받은 학생 ZIP')
p.add_argument('--folder', type=Path, default=Path(__file__).resolve().parents[1])
a = p.parse_args()
try:
    with zipfile.ZipFile(a.archive) as z:
        names = z.namelist()
        manifests = [n for n in names if n.endswith('/FILE_MANIFEST.json')]
        if len(manifests) != 1:
            raise ValueError('ZIP의 파일 목록을 확인할 수 없습니다.')
        prefix = manifests[0].split('/')[0] + '/'
        entries = json.loads(z.read(manifests[0]))
        expected = {prefix + x['path'] for x in entries} | {manifests[0]}
        if set(names) != expected or len(names) != len(expected):
            raise ValueError('ZIP의 파일 목록이 맞지 않습니다.')
        differences = []
        for item in entries:
            rel = PurePosixPath(item['path'])
            if rel.is_absolute() or '..' in rel.parts:
                raise ValueError('ZIP에 올바르지 않은 경로가 있습니다.')
            expected_hash = item['sha256']
            supplied = z.read(prefix + item['path'])
            if len(supplied) != item['bytes'] or hashlib.sha256(supplied).hexdigest() != expected_hash:
                raise ValueError('ZIP 파일 내용과 목록이 맞지 않습니다.')
            target = a.folder / item['path']
            if not target.is_file() or target.stat().st_size != item['bytes'] or hashlib.sha256(target.read_bytes()).hexdigest() != expected_hash:
                differences.append(item['path'])
    if differences:
        print('배포본 불일치: 실행과 압축 해제를 멈추고 기존 결과를 보관하세요.')
        print('다른 빈 상위 폴더에 현재 배포 ZIP을 준비하세요.')
        for name in differences:
            print(' - ' + name)
        raise SystemExit(1)
    print(f'같은 배포본: {len(entries)}개 파일의 크기와 SHA256이 일치합니다. 기존 폴더를 재사용할 수 있습니다.')
except (OSError, ValueError, KeyError, zipfile.BadZipFile) as error:
    print('배포본 확인 실패:', error)
    print('실행하지 말고 ZIP과 폴더 위치를 확인하세요.')
    raise SystemExit(2)
