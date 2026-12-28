// Offline test runner. No installs, network calls or device access.
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {spawnSync} = require('node:child_process');
const root = path.resolve(__dirname, '..');
const build = path.join(root, 'build');
const suffix = process.platform === 'win32' ? '.exe' : '';
const zig = path.join(build, 'ziglang', 'zig' + suffix);
const bundled = !process.env.CC && fs.existsSync(zig);
const compiler = bundled ? zig : process.env.CC || 'cc';
const env = {...process.env,
    ZIG_GLOBAL_CACHE_DIR: path.join(build, 'zig-global'),
    ZIG_LOCAL_CACHE_DIR: path.join(build, 'zig-local'),
    TMP: build, TEMP: build, TMPDIR: build,
};
fs.mkdirSync(build, {recursive: true});
// Prefer normal Node resolution. Include the existing Codex runtime if present.
const runtime = path.join(os.homedir(), '.cache', 'codex-runtimes',
    'codex-primary-runtime', 'dependencies', 'node', 'node_modules');
if (fs.existsSync(runtime)) {
    env.NODE_PATH = [env.NODE_PATH, runtime].filter(Boolean).join(path.delimiter);
}

function run(command, args) {
    const r = spawnSync(command, args, {cwd: root, env, stdio: 'inherit'});
    if (r.error) throw r.error;
    if (r.status !== 0) process.exit(r.status || 1);
}

function compile(name) {
    const batch = process.argv.includes('--batch') && ['test_c1_panel','test_c1_pixels'].includes(name);
    const minute = process.argv.includes('--minute');
    if (minute && process.argv.includes('--batch')) throw Error('Separate C1 build profiles required');
    const out = path.join(build, name + (minute ? '_minute' : batch ? '_batch' : '') + suffix);
    const modules = ['core', 'font', 'hourglass', 'ui', 'refresh', 'app', 'editor'].map(m => 'firmware/' + m + '.c');
    if (name === 'test_c1_pixels' || name === 'test_c1_panel') modules.push('firmware/c1_pixels.c');
    if (name === 'test_c1_panel') modules.push('-Itests/c1_mock');
    run(compiler, [...(bundled ? ['cc'] : []), '-std=c99', '-Wall', '-Wextra', '-Werror',
        '-pedantic', '-Wshadow', '-Wconversion',
        ...(process.argv.includes('--optimized') ? ['-O2'] : []), '-UNDEBUG',
        ...(batch ? ['-DPH_C1_BATCH'] : []),
        ...(minute ? ['-DPH_C1_MINUTE'] : []),
        ...modules, 'tests/' + name + '.c', '-o', out]);
    return out;
}

run(compile('test_c1_pixels'), []);
if (process.argv.includes('--c1-pixels')) process.exit(0);
run(compile('test_c1_panel'), []);
run(compile('test_c1_wait'), []);
run(compile('test_editor'), []);
run(compile('test_core'), []);
run(compile('test_refresh'), []);
run(compile('test_app'), []);
if (!process.argv.includes('--core-only')) {
    run(process.execPath, ['tests/compare.cjs', compile('render')]);
}
