#!/usr/bin/env python3
"""Read-only Xiaomi/Android app inventory collector via adb.

Gathers package metadata (pm + dumpsys package), usage stats
(dumpsys usagestats), launcher activities, APK size and application
labels (extracted from AndroidManifest.xml + resources.arsc).

Writes raw dumps plus apps.json / apps.csv. Does not modify the device.
"""
import argparse
import csv
import datetime as dt
import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import axml_arsc  # noqa: E402


def adb(serial, *args, timeout=300, binary=False):
    cmd = ['adb', '-s', serial] + list(args)
    p = subprocess.run(cmd, capture_output=True, timeout=timeout)
    if binary:
        return p.stdout
    return p.stdout.decode('utf-8', 'replace')


def shell(serial, command, timeout=300):
    return adb(serial, 'shell', command, timeout=timeout)


def exec_out(serial, command, timeout=300):
    return adb(serial, 'exec-out', command, timeout=timeout, binary=True)


def parse_duration(value):
    """'26:41' -> 26m41s, '1:08:40' -> 1h8m40s."""
    if not value:
        return 0
    parts = [int(x) for x in value.split(':')]
    if len(parts) == 2:
        return parts[0] * 60 + parts[1]
    if len(parts) == 3:
        return parts[0] * 3600 + parts[1] * 60 + parts[2]
    return 0


def parse_pm_list(text):
    recs = {}
    # greedy path: package names contain no '=', and apk paths often contain '=='
    pat = re.compile(r'^package:(?P<path>.+)=(?P<pkg>[^ =]+)\s+versionCode:(?P<vc>\d+)\s+'
                     r'installer=(?P<installer>\S+)\s+uid:(?P<uid>\d+)')
    for line in text.splitlines():
        m = pat.match(line.strip())
        if not m:
            continue
        recs[m.group('pkg')] = {
            'apk_path': m.group('path'),
            'version_code_pm': int(m.group('vc')),
            'installer_pm': None if m.group('installer') == 'null' else m.group('installer'),
            'uid': int(m.group('uid')),
        }
    return recs


def parse_pkg_dump(text):
    """Parse `dumpsys package` output into per-package metadata."""
    recs = {}
    blocks = re.split(r'(?m)^  Package \[', text)[1:]
    for block in blocks:
        m = re.match(r'([^\]]+)\]', block)
        if not m:
            continue
        pkg = m.group(1)
        rec = {}

        def grab(key, pattern, group=1):
            mm = re.search(pattern, block, re.M)
            if mm:
                rec[key] = mm.group(group).strip()

        grab('version_name', r'^\s*versionName=(.+)$')
        mm = re.search(r'^\s*versionCode=(\d+) minSdk=(\d+) targetSdk=(\d+)', block, re.M)
        if mm:
            rec['version_code'] = int(mm.group(1))
            rec['min_sdk'] = int(mm.group(2))
            rec['target_sdk'] = int(mm.group(3))
        grab('app_id', r'^\s*appId=(\d+)')
        grab('code_path', r'^\s*codePath=(.+)$')
        grab('installer', r'^\s*installerPackageName=(.+)$')
        grab('last_update', r'^\s*lastUpdateTime=(.+)$')
        grab('first_install', r'^\s*firstInstallTime=(.+)$')
        grab('splits_raw', r'^\s*splits=\[(.*?)\]')
        mm = re.search(r'^\s*flags=\[([^\]]*)\]', block, re.M)
        if mm:
            rec['flags'] = [x for x in mm.group(1).split() if x]
        mm = re.search(r'^\s*privateFlags=\[([^\]]*)\]', block, re.M)
        if mm:
            rec['private_flags'] = [x for x in mm.group(1).split() if x]

        user = re.search(r'^\s*User 0: (.*)$', block, re.M)
        if user:
            ul = user.group(1)
            rec['installed'] = 'installed=true' in ul
            rec['hidden'] = 'hidden=true' in ul
            rec['suspended'] = 'suspended=true' in ul
            rec['stopped'] = 'stopped=true' in ul
            rec['not_launched'] = 'notLaunched=true' in ul
            em = re.search(r'enabled=(\d+)', ul)
            rec['enabled_state'] = int(em.group(1)) if em else None
            dm = re.search(r'dataDir=(\S+)', block[block.find('User 0:'):])
            if dm:
                rec['data_dir'] = dm.group(1)

        perms_granted, perms_denied = [], []
        for line in block.splitlines():
            pm = re.match(r'\s+([\w.]+): granted=(true|false)', line)
            if pm:
                (perms_granted if pm.group(2) == 'true' else perms_denied).append(pm.group(1))
        rec['permissions_granted'] = sorted(set(perms_granted))
        rec['permissions_denied'] = sorted(set(perms_denied))

        if 'splits_raw' in rec:
            rec['splits'] = [x for x in rec.pop('splits_raw').split(',') if x]
        recs[pkg] = rec
    return recs


def parse_usage(text):
    """Parse `dumpsys usagestats` in-memory aggregate sections for user 0."""
    text = text.replace('\r\n', '\n').replace('\r', '\n')
    # isolate user=0 section
    m = re.search(r'(?m)^user=0\s*$', text)
    if not m:
        return {}
    start = m.end()
    m2 = re.search(r'(?m)^user=\d+\s*$', text[start:])
    section = text[start:start + m2.start()] if m2 else text[start:]

    out = {}
    # each section: header line, timeRange line, packages...
    pat = re.compile(r'^  In-memory (daily|weekly|monthly|yearly) stats[ \t]*\n'
                     r'(?:[ \t]*\n)*  timeRange="([^"]*)"[ \t]*\n'
                     r'(?:[ \t]*\n)*    packages', re.M)
    matches = list(pat.finditer(section))
    for idx, mm in enumerate(matches):
        kind = mm.group(1)
        time_range = mm.group(2)
        body_end = matches[idx + 1].start() if idx + 1 < len(matches) else len(section)
        body = section[mm.end():body_end]
        stats = {}
        line_pat = re.compile(
            r'^      package=(\S+) totalTimeUsed="([^"]*)" lastTimeUsed="([^"]*)" '
            r'totalTimeVisible="([^"]*)" lastTimeVisible="([^"]*)" '
            r'lastTimeComponentUsed="([^"]*)" totalTimeFS="([^"]*)" '
            r'lastTimeFS="([^"]*)" appLaunchCount=(\d+)', re.M)
        for lm in line_pat.finditer(body):
            stats[lm.group(1)] = {
                'total_time_used_s': parse_duration(lm.group(2)),
                'last_time_used': lm.group(3),
                'total_time_visible_s': parse_duration(lm.group(4)),
                'last_time_visible': lm.group(5),
                'last_component_used': lm.group(6),
                'total_time_fs_s': parse_duration(lm.group(7)),
                'last_time_fs': lm.group(8),
                'app_launch_count': int(lm.group(9)),
            }
        out[kind] = {'time_range': time_range, 'packages': stats}
    return out


def parse_launcher(text):
    """Return list of launcher components and set of packages."""
    comps = []
    for line in text.splitlines():
        mm = re.match(r'^\s+([A-Za-z0-9_.]+)/([A-Za-z0-9_.$]+)\s*$', line)
        if mm:
            comps.append(mm.group(1) + '/' + mm.group(2))
    return comps, {c.split('/', 1)[0] for c in comps}


def collect_labels(serial, targets, jobs, tmpdir):
    """Fetch application label from base APK for each (pkg, path)."""
    def one(pkg, path):
        quote = "'" + path.replace("'", "'\\''") + "'"
        man = exec_out(serial, "unzip -p %s AndroidManifest.xml" % quote)
        arsc = exec_out(serial, "unzip -p %s resources.arsc" % quote)
        size_out = shell(serial, "stat -c %%s %s 2>/dev/null" % quote)
        label = None
        try:
            if man and len(man) > 8 and arsc and len(arsc) > 8:
                label = axml_arsc.get_application_label(man, arsc)
        except Exception:
            label = None
        size = None
        mm = re.search(r'(\d+)', size_out or '')
        if mm:
            size = int(mm.group(1))
        return pkg, label, size

    results = {}
    done = 0
    with ThreadPoolExecutor(max_workers=jobs) as ex:
        futs = {ex.submit(one, pkg, path): pkg for pkg, path in targets}
        for fut in as_completed(futs):
            done += 1
            try:
                pkg, label, size = fut.result()
                results[pkg] = (label, size)
            except Exception as e:
                results[futs[fut]] = (None, None)
            if done % 25 == 0:
                print('  labels %d/%d' % (done, len(targets)), file=sys.stderr)
    return results


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--serial', required=True)
    ap.add_argument('--outdir', required=True)
    ap.add_argument('--jobs', type=int, default=6)
    ap.add_argument('--skip-labels', action='store_true')
    args = ap.parse_args()

    os.makedirs(args.outdir, exist_ok=True)
    raw = os.path.join(args.outdir, 'raw')
    os.makedirs(raw, exist_ok=True)

    serial = args.serial
    print('collecting device props...', file=sys.stderr)
    props_out = shell(serial, "getprop ro.product.model; getprop ro.product.brand; "
                              "getprop ro.build.version.release; getprop ro.build.version.sdk; "
                              "getprop ro.mi.os.version.name; getprop ro.miui.ui.version.name; "
                              "getprop ro.product.device")
    props = props_out.splitlines()
    device = {
        'model': props[0].strip() if len(props) > 0 else '',
        'brand': props[1].strip() if len(props) > 1 else '',
        'android_version': props[2].strip() if len(props) > 2 else '',
        'sdk': props[3].strip() if len(props) > 3 else '',
        'hyperos': props[4].strip() if len(props) > 4 else '',
        'miui': props[5].strip() if len(props) > 5 else '',
        'device_code': props[6].strip() if len(props) > 6 else '',
        'serial': serial,
    }

    print('listing packages...', file=sys.stderr)
    pm_out = shell(serial, 'pm list packages -f -U -i --show-versioncode')
    open(os.path.join(raw, 'pm_list.txt'), 'w', encoding='utf-8').write(pm_out)
    pm = parse_pm_list(pm_out)
    system = set(x.strip() for x in shell(serial, 'pm list packages -s').splitlines())
    third = set(x.strip() for x in shell(serial, 'pm list packages -3').splitlines())
    disabled = set(x.strip() for x in shell(serial, 'pm list packages -d').splitlines())
    system = {s.split(':', 1)[1] for s in system if s.startswith('package:')}
    third = {s.split(':', 1)[1] for s in third if s.startswith('package:')}
    disabled = {s.split(':', 1)[1] for s in disabled if s.startswith('package:')}

    print('dumping package metadata...', file=sys.stderr)
    pkg_path = os.path.join(raw, 'dumpsys_package.txt')
    if not os.path.exists(pkg_path) or os.path.getsize(pkg_path) < 1000:
        pkg_text = exec_out(serial, 'dumpsys package').decode('utf-8', 'replace')
        open(pkg_path, 'w', encoding='utf-8').write(pkg_text)
    else:
        pkg_text = open(pkg_path, encoding='utf-8').read()
    pkgmeta = parse_pkg_dump(pkg_text)

    print('dumping usage stats...', file=sys.stderr)
    usage_text = shell(serial, 'dumpsys usagestats')
    open(os.path.join(raw, 'usagestats.txt'), 'w', encoding='utf-8').write(usage_text)
    usage = parse_usage(usage_text)

    print('querying launcher activities...', file=sys.stderr)
    launcher_text = shell(serial, 'cmd package query-activities --brief '
                                  '-a android.intent.action.MAIN -c android.intent.category.LAUNCHER')
    open(os.path.join(raw, 'launcher_activities.txt'), 'w', encoding='utf-8').write(launcher_text)
    launcher_comps, launcher_pkgs = parse_launcher(launcher_text)

    # label targets: launcher-visible or third-party apps
    targets = []
    for pkg, rec in pm.items():
        if pkg in launcher_pkgs or pkg in third:
            targets.append((pkg, rec['apk_path']))
    labels = {}
    if not args.skip_labels:
        print('extracting labels for %d packages...' % len(targets), file=sys.stderr)
        labels = collect_labels(serial, targets, args.jobs, raw)
    else:
        print('skipping labels (%d targets)' % len(targets), file=sys.stderr)

    apps = []
    for pkg, rec in sorted(pm.items()):
        meta = pkgmeta.get(pkg, {})
        label, apk_size = labels.get(pkg, (None, None))
        d = {
            'package': pkg,
            'label': label,
            'version_name': meta.get('version_name'),
            'version_code': meta.get('version_code', rec.get('version_code_pm')),
            'target_sdk': meta.get('target_sdk'),
            'min_sdk': meta.get('min_sdk'),
            'uid': rec.get('uid'),
            'is_system': pkg in system,
            'is_third_party': pkg in third,
            'is_disabled': pkg in disabled,
            'is_launcher': pkg in launcher_pkgs,
            'installer': meta.get('installer', rec.get('installer_pm')),
            'first_install_time': meta.get('first_install'),
            'last_update_time': meta.get('last_update'),
            'enabled_state': meta.get('enabled_state'),
            'stopped': meta.get('stopped'),
            'suspended': meta.get('suspended'),
            'not_launched': meta.get('not_launched'),
            'apk_path': rec.get('apk_path'),
            'apk_size_bytes': apk_size,
            'splits': meta.get('splits'),
            'code_path': meta.get('code_path'),
            'data_dir': meta.get('data_dir'),
            'flags': meta.get('flags'),
            'permissions_granted': meta.get('permissions_granted', []),
            'permissions_denied': meta.get('permissions_denied', []),
            'usage': {},
        }
        for kind in ('daily', 'weekly', 'monthly', 'yearly'):
            sec = usage.get(kind)
            if sec and pkg in sec['packages']:
                d['usage'][kind] = sec['packages'][pkg]
        apps.append(d)

    out = {
        'device': device,
        'collected_at': dt.datetime.now().astimezone().isoformat(),
        'usage_time_range': {k: v['time_range'] for k, v in usage.items()},
        'launcher_activity_count': len(launcher_comps),
        'apps': apps,
    }
    json_path = os.path.join(args.outdir, 'apps.json')
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    csv_path = os.path.join(args.outdir, 'apps.csv')
    with open(csv_path, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f)
        w.writerow(['package', 'label', 'version_name', 'version_code', 'is_system',
                    'is_third_party', 'is_launcher', 'is_disabled', 'installer',
                    'first_install_time', 'last_update_time', 'apk_size_mb',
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
                round(a['apk_size_bytes'] / 1048576, 1) if a['apk_size_bytes'] else '',
                round(daily.get('total_time_used_s', 0) / 60, 1),
                round(daily.get('total_time_visible_s', 0) / 60, 1),
                round(yearly.get('total_time_used_s', 0) / 3600, 1),
                daily.get('app_launch_count', 0),
                daily.get('last_time_used', ''),
                len(a['permissions_granted']),
            ])

    print('wrote %s (%d apps)' % (json_path, len(apps)), file=sys.stderr)
    print('wrote %s' % csv_path, file=sys.stderr)


if __name__ == '__main__':
    main()
