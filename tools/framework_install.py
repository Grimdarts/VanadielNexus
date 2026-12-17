"""Install the GearSwap framework and one disposable profile (B2), for the joint Slice 1 live check.

Dry run by default: prints what GearSwap loads today for the character and job, whether a Nexus entry may be
created, and every file the install would create. Nothing is written without --apply. There is no Setup UI yet
(Phase C), so this is the only way to start an install; it must only be run on the owner's Windower with his OK.

    py tools/framework_install.py --character Name --server 28 [--profile rdm_live] [--source DIR] [--apply]

The install record goes to the app's data folder (VN_DATA_DIR, else VN-app/data next to the test exe), which is what
grants the test build write access to the profile. Never overwrites, renames or deletes a file.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from vanadiel_nexus.core import framework_install, paths  # noqa: E402


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--windower', default=os.path.join(os.path.expanduser('~'), 'Games', 'Windower4'))
    parser.add_argument('--character', required=True)
    parser.add_argument('--server', type=int, required=True)
    parser.add_argument('--job', default='RDM')
    parser.add_argument('--profile', default='rdm_live')
    parser.add_argument('--source', default=None, help='folder with Equipment/Settings/Hotkeys.lua and Sets/<JOB>.lua')
    parser.add_argument('--apply', action='store_true', help='actually install (default: dry run)')
    parser.add_argument('--update', action='store_true',
                        help='update an installed PlayerSystem instead (with --apply; the old one goes to '
                             'PlayerSystem.backups/)')
    args = parser.parse_args(argv)

    if args.update:
        status = framework_install.framework_status(args.windower)
        print(f"Framework installed: {status['installed'] or 'unknown version'} ({status['state']}); "
              f"bundled: {status['bundled']}")
        if not args.apply:
            print('Dry run: nothing was written. Add --apply to update.')
            return 0
        try:
            result = framework_install.update(args.windower, paths.data_dir())
        except framework_install.InstallError as error:
            print(f'Not updated: {error}')
            return 1
        if result.up_to_date:
            print('Already up to date.')
        else:
            print(f'Updated to {result.to_version}. The previous framework is in {result.backup_dir}')
            for rel in result.local_changes:
                print(f'  kept in the backup, not carried over: {rel}')
        return 0

    manifest = framework_install.verify_payload()
    root = framework_install.data_root(args.windower)
    plan = framework_install.plan_entry(args.windower, args.character, args.job)
    source = args.source or framework_install.examples_dir()
    print(f'Framework {manifest.framework_version} (bundled files verified)')
    print(f'GearSwap data folder: {root}')
    print(f'GearSwap loads today for {args.character} {args.job}: {plan.current_winner or "nothing"}')
    print(f'Entry {plan.path}: ' + ('can be created' if plan.ok else f'blocked. {plan.reason}'))
    profile = os.path.join(root, 'PlayerProfiles', args.profile)
    print(f'Profile folder {profile}: ' + ('already exists (blocked)' if os.path.lexists(profile) else 'new'))
    installed = os.path.join(root, 'PlayerSystem')
    if os.path.lexists(installed):
        problems = framework_install.check_installed(root, manifest)
        print('PlayerSystem: ' + ('already installed, identical (kept)' if not problems else
                                  'a different one is installed (blocked): ' + '; '.join(problems[:3])))
    else:
        print(f'PlayerSystem: will copy {len(manifest.files) + 1} files')
    print(f'Starter files from: {source}')
    print(f'Install record: {framework_install.record_path(paths.data_dir())}')
    if not args.apply:
        print('Dry run: nothing was written. Add --apply to install.')
        return 0 if plan.ok else 1
    try:
        result = framework_install.install(args.windower, paths.data_dir(), profile_id=args.profile,
                                           character=args.character, server=args.server, jobs=(args.job,),
                                           source_dir=args.source)
    except framework_install.InstallError as error:
        print(f'Not installed: {error}')
        return 1
    print('Installed. Created:')
    for item in result.record['files']:
        print(f"  {item['path']}  ({item['kind']})")
    print('To undo after the check: delete the files above (entry, profile folder, and PlayerSystem if it was new).')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
