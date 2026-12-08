#!/usr/bin/env python3
"""Second pass: resolve missing labels via split APKs and compute total APK size."""
import argparse
import csv
import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import axml_arsc  # noqa: E402


def adb(serial, *args, timeout=180, binary=False):
    p = subprocess.run(['adb', '-s', serial] + list(args), capture_output=True, timeout=timeout)
    return p.stdout if binary else p.stdout.decode('utf-8', 'replace')


def shell(serial, cmd):
    return adb(serial, 'shell', cmd)


def exec_out(serial, cmd):
    return adb(serial, 'exec-out', cmd, binary=True)


def one(serial, pkg):
    out = shell(serial, 'pm path ' + pkg)
    paths = [l.split(':', 1)[1].strip() for l in out.splitlines() if l.startswith('package:')]
    if not paths:
        return pkg, None, None, [], 0
    sizes = []
    for p in paths:
        q = "'" + p.replace("'", "'\\''") + "'"
        so = shell(serial, 'stat -c %%s %s 2>/dev/null' % q)
        mm = re.search(r'(\d+)', so or '')
        sizes.append(int(mm.group(1)) if mm else 0)
    label = None
    if any(p.endswith('base.apk') for p in paths):
        base = next(p for p in paths if p.endswith('base.apk'))
    else:
        base = paths[0]
    q = "'" + base.replace("'", "'\\''") + "'"
    man = exec_out(serial, 'unzip -p %s AndroidManifest.xml' % q)
    if man and len(man) > 8:
        for p in paths:
            q2 = "'" + p.replace("'", "'\\''") + "'"
            arsc = exec_out(serial, 'unzip -p %s resources.arsc' % q2)
            if not arsc or len(arsc) < 8:
                continue
            try:
                label = axml_arsc.get_application_label(man, arsc)
            except Exception:
                label = None
            if label:
                break
    return pkg, label, base, paths, sum(sizes)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--serial', required=True)
    ap.add_argument('--outdir', required=True)
    ap.add_argument('--jobs', type=int, default=6)
    args = ap.parse_args()

    jpath = os.path.join(args.outdir, 'apps.json')
    data = json.load(open(jpath, encoding='utf-8'))
    apps = data['apps']

    targets = [a['package'] for a in apps
               if a['is_launcher'] or a['is_third_party']]
    print('resolving %d packages...' % len(targets), file=sys.stderr)
    results = {}
    done = 0
    with ThreadPoolExecutor(max_workers=args.jobs) as ex:
        futs = {ex.submit(one, args.serial, p): p for p in targets}
        for f in as_completed(futs):
            done += 1
            try:
                results[futs[f]] = f.result()
            except Exception:
                results[futs[f]] = (futs[f], None, None, [], 0)
            if done % 50 == 0:
                print('  %d/%d' % (done, len(targets)), file=sys.stderr)

    for a in apps:
        if a['package'] not in results:
            continue
        pkg, label, base, paths, total = results[a['package']]
        if label and not a['label']:
            a['label'] = label
            a['label_source'] = 'apk_split'
        if paths:
            a['apk_paths'] = paths
            a['split_count'] = len(paths)
            a['apk_size_bytes'] = total

    with open(jpath, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    csv_path = os.path.join(args.outdir, 'apps.csv')
    with open(csv_path, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f)
        w.writerow(['package', 'label', 'version_name', 'version_code', 'is_system',
                    'is_third_party', 'is_launcher', 'is_disabled', 'installer',
                    'first_install_time', 'last_update_time', 'apk_size_mb', 'split_count',
                    'daily_used_min', 'daily_visible_min', 'yearly_used_h',
                    'daily_launches', 'last_used', 'permissions_granted_count'])
        for a in apps:
            daily = a['usage'].get('daily', {})
            yearly = a['usage'].get('yearly', {})
            w.writerow([
                a['package'], a['label'] or '', a['version_name'] or '', a['version_code'] or '',
                'Y' if a['is_system'] else '', 'Y' if a['is_third_party'] else '',
                'Y' if a['is_launcher'] else '', 'Y' if a['is_disabled'] else '',
                a['installer'] or '', a['first_install_time'] or '', a['last_update_time'] or '',
                round(a['apk_size_bytes'] / 1048576, 1) if a.get('apk_size_bytes') else '',
                a.get('split_count', 1),
                round(daily.get('total_time_used_s', 0) / 60, 1),
                round(daily.get('total_time_visible_s', 0) / 60, 1),
                round(yearly.get('total_time_used_s', 0) / 3600, 1),
                daily.get('app_launch_count', 0),
                daily.get('last_time_used', ''),
                len(a['permissions_granted']),
            ])
    print('labels now: %d/%d' % (sum(1 for a in apps if a['label']), len(apps)), file=sys.stderr)
    print('wrote %s' % csv_path, file=sys.stderr)


if __name__ == '__main__':
    main()
