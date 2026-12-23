import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import tomllib
import unittest
import zipfile
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / 'steam-frame-install.sh'
TEXT = SCRIPT.read_text()
CODE = TEXT.split("<<'FRAME_FILES_PY'\n", 1)[1].split('\nFRAME_FILES_PY', 1)[0]
OPERATIONS = {'__name__': 'frame_tests'}
exec(compile(CODE, str(SCRIPT), 'exec'), OPERATIONS)


class FrameInstallerTests(unittest.TestCase):
    def test_source_membership_preserves_user_data_and_unchanged_timestamps(self):
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            source, live = root / 'source', root / 'live'
            source.mkdir()
            live.mkdir()
            (source / 'keep.cpp').write_text('same')
            (live / 'keep.cpp').write_text('same')
            os.utime(live / 'keep.cpp', (100, 100))
            (live / 'removed.cpp').write_text('old')
            (live / '.release-files').write_text('keep.cpp\nremoved.cpp\n')
            (live / 'Assets').mkdir()
            (live / 'Assets/main.dol').write_text('disc')
            (live / 'native-build').mkdir()
            (live / 'native-build/cache').write_text('cache')
            OPERATIONS['sync_source'](source, live)
            self.assertFalse((live / 'removed.cpp').exists())
            self.assertEqual(100, (live / 'keep.cpp').stat().st_mtime)
            self.assertEqual('disc', (live / 'Assets/main.dol').read_text())
            self.assertEqual('cache', (live / 'native-build/cache').read_text())

    def test_paths_replace_only_the_right_section_and_escape_values(self):
        with tempfile.TemporaryDirectory() as home, patch.dict(os.environ, HOME=home):
            config = Path(home) / '.local/share/WiiCompiled/Config.toml'
            config.parent.mkdir(parents=True)
            config.write_text('[other]\ndvd_root = "untouched"\n[ "paths" ] # paths\n"dvd_root" = "old"\n[video]\nscale = 2')
            value = '/media/My Games/a"b\\c\nfolder'
            OPERATIONS['set_path']('dvd_root', value)
            parsed = tomllib.loads(config.read_text())
            self.assertEqual(value, parsed['paths']['dvd_root'])
            self.assertEqual('untouched', parsed['other']['dvd_root'])
            self.assertEqual(2, parsed['video']['scale'])
            OPERATIONS['set_path']('retro_rewind_root', 'packs/My Pack')
            self.assertEqual(str(Path(home) / 'packs/My Pack'), tomllib.loads(config.read_text())['paths']['retro_rewind_root'])

    def test_ssh_keeps_argument_boundaries(self):
        function = TEXT.split('on_frame() {', 1)[1].split('\n}\n', 1)[0]
        script = 'ssh_opts=(); frame=remote\nssh() { bash -c "${@: -1}"; }\non_frame() {' + function + '\n}\non_frame "$@"'
        arguments = ['/media/My Games/disc', "quote'and$characters", '']
        result = subprocess.run(['bash', '-c', script, 'test', *arguments], input='printf "%s\\0" "$@"\n', capture_output=True, text=True, check=True)
        self.assertEqual('\0'.join(arguments) + '\0', result.stdout)

    def test_the_pack_waits_until_retro_rewind_is_closed(self):
        function = TEXT.split('wait_for_retro_rewind() {', 1)[1].split('\n}\n', 1)[0]
        # Closed at the third look; every wait is one line of output and one status.
        script = ('looks=$(mktemp); on_frame() { cat >/dev/null; echo >> "$looks"; (( $(wc -l < "$looks") < 3 )) && echo yes || true; }\n'
                  'note() { :; }; sleep() { :; }; status() { echo "$2"; }\n'
                  'wait_for_retro_rewind() {' + function + '\n}\nwait_for_retro_rewind; rm "$looks"')
        result = subprocess.run(['bash', '-euc', script], capture_output=True, text=True, check=True, timeout=10)
        self.assertEqual(['Close Retro Rewind to finish the update'] * 2, result.stdout.splitlines())

    def test_lock_blocks_a_second_installer(self):
        locking = TEXT.split('command -v flock >/dev/null || fail', 1)[1].split('\n', 1)[1].split('command -v python3', 1)[0]
        setup = 'work_dir=$1; fail() { echo "$*" >&2; exit 1; }\n'
        with tempfile.TemporaryDirectory() as root:
            holder = subprocess.Popen(['bash', '-c', setup + locking + '\necho ready; read -r', 'test', root], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
            try:
                self.assertEqual('ready\n', holder.stdout.readline())
                contender = subprocess.run(['bash', '-c', setup + locking, 'test', root], capture_output=True, text=True)
                self.assertEqual(1, contender.returncode)
                self.assertIn('Another install or update', contender.stderr)
            finally:
                holder.communicate('\n')
            self.assertEqual(0, subprocess.run(['bash', '-c', setup + locking, 'test', root]).returncode)

    def test_unsigned_payload_stops_before_translation(self):
        build = SCRIPT.with_name('local-build.sh').read_text()
        block = build.split('if (( builds_retro && !skip_retro_wfc_payload )); then', 1)[1].split('\nfi', 1)[0]
        setup = 'mkw_project_pin() { echo RMCE01; }; project=x; builds_retro=1; skip_retro_wfc_payload=0; retro_wfc_offline_dir="/payload folder"\n'
        check = 'translator() { [[ "$1" == validate-retro-wfc-payload && "$2" == --directory && "$3" == "/payload folder" && "$4 $5" == "--game-id RMCE01" ]] || exit 99; return 23; }\n'
        result = subprocess.run(['bash', '-e', '-c', setup + check + block + '\necho translated'], capture_output=True, text=True)
        self.assertEqual(23, result.returncode)
        self.assertNotIn('translated', result.stdout)

    def test_config_function_can_be_sent_to_remote_bash(self):
        function = TEXT.split('frame_files() {', 1)[1].split('\n}\n', 1)[0]
        with tempfile.TemporaryDirectory() as home:
            result = subprocess.run(['bash', '-s', '--', 'config', 'dvd_root', '/new disc'], input='frame_files() {' + function + '\n}\nframe_files "$@"\n', text=True, capture_output=True, env={**os.environ, 'HOME': home})
            self.assertEqual(0, result.returncode, result.stderr)
            config = Path(home) / '.local/share/WiiCompiled/Config.toml'
            self.assertEqual('/new disc', tomllib.loads(config.read_text())['paths']['dvd_root'])

    def test_steamvr_defaults_fill_in_only_what_the_player_left_unset(self):
        function = 'steamvr_defaults() {' + TEXT.split('steamvr_defaults() {', 1)[1].split('\n}\n', 1)[0] + '\n}\n'
        with tempfile.TemporaryDirectory() as home:
            shortcuts = Path(home) / '.steam/steam/userdata/1/config/shortcuts.vdf'
            shortcuts.parent.mkdir(parents=True)
            shortcuts.write_bytes(b''.join(b'\x02appid\x00' + app.to_bytes(4, 'little') + b'\x01AppName\x00' + name + b'\x00'
                                           for app, name in ((4000000010, b'WiiCompiled'), (7, b'Other'))))
            vrcmd, log = Path(home) / 'vrcmd', Path(home) / 'log'
            vrcmd.write_text(f'#!/bin/bash\ncase "$*" in\n"--settings-int steam.app.4000000010.preferredRefreshRate") echo x=90 ;;\n'
                             f'--set-*) echo "$*" >> "{log}" ;;\nesac\n')
            vrcmd.chmod(0o755)
            result = subprocess.run(['bash', '-s', '--', 'WiiCompiled'], input='set -euo pipefail\npgrep() { :; }\n' + function + 'steamvr_defaults "$@"\n',
                                    capture_output=True, text=True, env={**os.environ, 'HOME': home, 'STEAMVR_BIN': home})
            self.assertEqual((0, 'set\n'), (result.returncode, result.stdout), result.stderr)
            self.assertEqual('--set-settings-int steam.app.4000000010.resolutionOverride 2160\n', log.read_text())

    def test_only_frame_releases_are_offered(self):
        function = 'newest_release() {' + TEXT.split('newest_release() {', 1)[1].split('\n}\n', 1)[0] + '\n}\n'
        reply = '"tag_name": "v9.0.0",\n"tag_name": "frame-beta-5",\n"tag_name": "frame-beta-4",'
        result = subprocess.run(['bash', '-c', f"set -euo pipefail; repo=x; curl() {{ printf '%s\\n' '{reply}'; }}\n{function}newest_release"], capture_output=True, text=True, check=True)
        self.assertEqual('frame-beta-5\n', result.stdout)


class WholeInstallTests(unittest.TestCase):
    """The whole script, onto this machine as the Frame, with a fake disc and a fake container."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='frame install 100% ')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.home, self.work, self.source, tools = (self.root / name for name in ('home', 'work', 'source', 'tools'))
        for folder in (self.home, self.source / 'Launcher', tools):
            folder.mkdir(parents=True)
        for name in ('steam-frame-install.sh', 'build-cache.sh', 'local-build.sh'):
            (self.source / 'Launcher' / name).write_text(SCRIPT.with_name(name).read_text())
        for region, game in (('eu', 'RMCP01'), ('us', 'RMCE01')):
            project = self.source / 'projects' / region / 'recomp.yml'
            project.parent.mkdir(parents=True)
            dol, rel = (hashlib.sha256(f'{game} {kind}'.encode()).hexdigest() for kind in ('dol', 'rel'))
            project.write_text(f'project:\n  game_id: {game}\ninputs:\n  dol:\n    sha256: {dol}\n  rel:\n    sha256: {rel}\n'
                               f'mods:\n    retro_wfc_payload: https://rwfc.net/payload?g={game}\n')
        # Builds by leaving a game behind; --work-dir is what the real container mounts as /work.
        (tools / 'podman').write_text('#!/bin/bash\necho "$*" >> "$PODMAN_LOG"\ncase "$1 $*" in\n'
                                      '"run "*"uname -m") echo aarch64 ;;\n"container "*) exit 1 ;;\n'
                                      '"exec "*) [[ -z "${FAIL_BUILD:-}" ]] || exit 1; mkdir -p "$FAKE_WORK/out"{,-retro-rewind} && install -m755 /dev/null "$FAKE_WORK/out-retro-rewind/RetroRewind" && echo game > "$FAKE_WORK/out/WiiCompiled" && chmod +x "$FAKE_WORK/out/WiiCompiled" ;;\nesac\n')
        for name in ('systemctl', 'steam', 'pgrep'):
            (tools / name).write_text('#!/bin/bash\nexit 1\n')
        for tool in tools.iterdir():
            tool.chmod(0o755)
        self.status = self.root / 'status'
        self.podman_log = self.root / 'podman.log'
        self.podman_log.touch()
        self.environment = {**os.environ, 'HOME': str(self.home), 'PATH': f"{tools}:{os.environ['PATH']}",
                            'PODMAN_LOG': str(self.podman_log), 'FAKE_WORK': str(self.work),
                            'WIICOMPILED_UPDATE_STATUS': str(self.status)}
        self.environment.pop('XDG_DATA_HOME', None)

    def disc(self, game, code=None):
        disc = self.root / f'disc {game}'
        for name, content in (('sys/boot.bin', game), ('sys/main.dol', code or f'{game} dol'), ('files/rel/StaticR.rel', f'{game} rel')):
            (disc / name).parent.mkdir(parents=True, exist_ok=True)
            (disc / name).write_text(content)
        return disc

    def install(self, disc, *options):
        return subprocess.run(['bash', str(self.source / 'Launcher/steam-frame-install.sh'), '--frame', 'local', '--source', str(self.source),
                               '--work-dir', str(self.work), '--disc', str(disc), *options], env=self.environment, capture_output=True, text=True)

    def test_american_disc_installs_from_paths_with_spaces(self):
        disc = self.disc('RMCE01')
        result = self.install(disc)
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertIn('release: RMCE01', result.stdout)
        self.assertEqual('game\n', (self.home / 'devkit-game/WiiCompiled/WiiCompiled').read_text())
        config = tomllib.loads((self.home / '.local/share/WiiCompiled/Config.toml').read_text())
        self.assertEqual(str(disc), config['paths']['dvd_root'])
        self.assertTrue(self.status.read_text().startswith('done\t'))
        unit = (self.home / '.config/systemd/user/wiicompiled-update.service').read_text()
        self.assertIn('--work-dir "' + str(self.work).replace('%', '%%') + '"', unit)
        if shutil.which('systemd-analyze'):
            checked = subprocess.run(['systemd-analyze', '--user', 'verify', str(self.home / '.config/systemd/user/wiicompiled-update.service')], capture_output=True, text=True)
            self.assertNotIn('wiicompiled-update.service:', checked.stderr)

    def test_unsupported_and_changed_discs_stop_before_the_build(self):
        for disc, reason in ((self.disc('RMCK01'), 'game ID is RMCK01'), (self.disc('RMCP01', 'modded'), 'not a clean copy')):
            result = self.install(disc)
            self.assertEqual(1, result.returncode)
            self.assertIn(reason, result.stderr)
            self.assertTrue((disc / 'sys/main.dol').exists())
        self.assertNotIn('exec', self.podman_log.read_text())

    def test_another_release_on_the_frame_is_kept(self):
        theirs = self.disc('RMCP01')
        result = self.install(self.disc('RMCE01'), '--frame-disc', str(theirs))
        self.assertEqual(1, result.returncode)
        self.assertIn('is RMCP01, but this build is for RMCE01', result.stderr)
        self.assertEqual('RMCP01 dol', (theirs / 'sys/main.dol').read_text())
        self.assertNotIn('exec', self.podman_log.read_text())

    def test_an_install_that_stops_halfway_is_reported_and_not_stamped(self):
        (self.home / '.config').write_text('a file where the service folder goes')
        stamp = self.home / 'devkit-game/WiiCompiled/.release-tag'
        stamp.parent.mkdir(parents=True)
        stamp.write_text('frame-old\n')
        result = self.install(self.disc('RMCP01'))
        self.assertEqual(1, result.returncode)
        self.assertTrue(self.status.read_text().startswith('failed\t'), self.status.read_text())
        self.assertEqual('frame-old\n', stamp.read_text())

    def test_a_killed_update_is_reported_and_a_result_is_kept(self):
        command = ['bash', str(self.source / 'Launcher/steam-frame-install.sh'), '--report-stopped']
        for before, after in (('running\t1\tBuilding', 'failed\t'), (None, 'failed\t'), ('done\t1\tUpdated', 'done\t1\tUpdated')):
            self.status.unlink(missing_ok=True)
            if before:
                self.status.write_text(before)
            subprocess.run(command, env=self.environment, check=True)
            self.assertTrue(self.status.read_text().startswith(after), before)

    def test_a_failed_build_leaves_the_retro_rewind_pack_in_use_alone(self):
        pack = self.work / 'RetroRewind6'
        for name, content in (('Binaries/Code.pul', 'old code'), ('old.szs', 'old'), ('version.txt', '1.0')):
            (pack / name).parent.mkdir(parents=True, exist_ok=True)
            (pack / name).write_text(content)
        server = self.root / 'server'
        server.mkdir()
        with zipfile.ZipFile(server / 'update.zip', 'w') as update:
            update.writestr('RetroRewind6/Binaries/Code.pul', 'new code')
        (server / 'RetroRewindVersion.txt').write_text('1.0 https://x/a.zip / first\n1.1 https://x/update.zip / second\n')
        (server / 'RetroRewindDelete.txt').write_text('1.1 /RetroRewind6/old.szs\n1.1 /RetroRewind6/../../home\n')
        (server / 'payload?g=RMCP01').write_text('payload')
        curl = self.root / 'tools/curl'
        curl.write_text('#!/bin/bash\nout=/dev/stdout\nfor a; do [[ "$last" != -o ]] || out=$a; last=$a; [[ "$a" != http* ]] || url=$a; done\n'
                        'cat "$SERVER/${url##*/}" > "$out"\n')
        curl.chmod(0o755)
        self.environment['SERVER'] = str(server)

        self.environment['FAIL_BUILD'] = '1'
        result = self.install(self.disc('RMCP01'), '--retro-rewind')
        self.assertEqual(1, result.returncode)
        self.assertEqual(['old code', 'old', '1.0'], [(pack / name).read_text() for name in ('Binaries/Code.pul', 'old.szs', 'version.txt')])

        del self.environment['FAIL_BUILD']
        result = self.install(self.disc('RMCP01'), '--retro-rewind')
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        installed = self.root / 'RetroRewind6'  # beside the disc
        self.assertEqual(['new code', '1.1\n'], [(installed / name).read_text() for name in ('Binaries/Code.pul', 'version.txt')])
        self.assertFalse((installed / 'old.szs').exists())
        self.assertTrue(self.home.exists())
        self.assertEqual('1.1\n', (self.home / 'devkit-game/RetroRewind/.pack-version').read_text())
        self.assertEqual([], [path.name for path in self.work.glob('RetroRewind6.*')])


if __name__ == '__main__':
    unittest.main()
