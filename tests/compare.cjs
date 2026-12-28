// Run the original HTML script, then rasterize its SVG with librsvg via sharp.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { spawnSync } = require('node:child_process');
const sharp = require('sharp');

const root = path.resolve(__dirname, '..');
const html = fs.readFileSync(path.join(root, 'prototype/day-progress-v10.1.html'), 'utf8');
const nodes = { minute: { value: 1269 }, date: { value: '2026-12-11' },
    screen: {}, clock: {}, info: {}, quick: { append() {} }, scale: {} };
const page = vm.createContext({document: {
    getElementById: id => nodes[id], createElement: () => ({}),
}});
vm.runInContext(html.match(/<script>([\s\S]+?)<\/script>/)[1], page);
assert.equal(nodes.clock.textContent, '21:09');
assert.equal(nodes.info.textContent, '上方 3 颗 · 下方 21 颗');
const frameSize = 400 * 200 / 8;

function samples() {
    const list = [];
    for (let m = 0; m < 1440; m++) list.push(['2026-12-11', m]);
    for (const date of ['2000-01-01', '2000-02-29', '2026-12-12', '2026-12-13',
        '2026-12-14', '2026-12-15', '2026-12-16', '2026-12-17', '2026-12-31',
        '2027-01-01', '2028-02-29', '2028-03-01', '2028-12-31', '2099-12-31']) {
        for (const m of [0, 360, 720, 1269, 1439]) list.push([date, m]);
    }
    return list;
}

async function compare(exe) {
    const cases = samples();
    const input = cases.map(([date, m]) =>
        [date.replaceAll('-', ' '), Math.floor(m / 60), m % 60].join(' ')).join('\n') + '\n';
    const result = spawnSync(exe, [], {input, maxBuffer: frameSize * (cases.length + 1)});
    if (result.error) throw result.error;
    assert.equal(result.status, 0, result.stderr.toString());
    assert.equal(result.stdout.length, frameSize * cases.length);
    const raw = {width: 400, height: 200, channels: 1};
    let preview;
    const pixels = Buffer.alloc(400 * 200);
    for (const [index, [date, m]] of cases.entries()) {
        nodes.date.value = date;
        nodes.minute.value = m;
        nodes.minute.oninput();
        // Only the rounded preview frame is excluded. Leave SVG transforms intact.
        const content = nodes.screen.innerHTML.replace(/^<rect [^>]*rx="12"[^>]*\/>/, '');
        assert.notEqual(content, nodes.screen.innerHTML);
        const svg = '<svg xmlns="http://www.w3.org/2000/svg" width="400" height="200">' +
            '<rect width="400" height="200" fill="#F2F2EE"/>' + content + '</svg>';
        const expected = await sharp(Buffer.from(svg)).removeAlpha().raw().toBuffer();
        assert.equal(expected.length, pixels.length * 3);
        let different = 0;
        for (let i = 0; i < pixels.length; ++i) {
            const byte = result.stdout[index * frameSize + (i >> 3)];
            const ink = (byte & (128 >> (i % 8))) !== 0;
            pixels[i] = ink ? 0 : 255;
            const r = ink ? 17 : 242;
            if (expected[3*i] !== r || expected[3*i+1] !== r ||
                expected[3*i+2] !== (ink ? 17 : 238)) different++;
        }
        if (different) throw new Error(date + ' ' + nodes.clock.textContent +
            ': ' + different + ' differing pixels');
        if (index === 1269) preview = Buffer.from(pixels);
    }
    await sharp(preview, {raw}).png().toFile(path.join(root, 'build', 'preview.png'));
    console.log('V10.1 comparison passed: ' + cases.length + ' frames, 0 differing pixels');
}

compare(process.argv[2]).catch(e => { console.error(e); process.exitCode = 1; });
