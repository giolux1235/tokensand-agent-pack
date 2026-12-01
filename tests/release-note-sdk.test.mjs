import assert from 'node:assert/strict';
import { execFileSync, spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import test from 'node:test';

const packages = fileURLToPath(new URL('../packages/', import.meta.url));
const archive = version => join(packages, `tokensand-workflow-check-${version}.tgz`);
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const contents = (file, name) => execFileSync('tar', ['-xOzf', file, 'package/' + name]);
const existing = archive('0.1.31');
const candidate = archive('0.1.32');

test('reviewer update preserves every unmodified product byte and the private distribution boundary', () => {
  assert.equal(sha(readFileSync(existing)), 'aef7c2231a156b36d9e79caf999c9493346d25f5b66ecc6e1d15744a144b2615');
  const files = file => execFileSync('tar', ['-tzf', file], { encoding: 'utf8' }).trim().split('\n');
  assert.deepEqual(files(candidate), files(existing));
  const changed = files(existing).map(path => path.slice('package/'.length))
    .filter(name => !contents(existing, name).equals(contents(candidate, name)));
  assert.deepEqual(changed.sort(), ['package.json', 'release-note.mjs', 'review-release-reference-v2.mjs']);
  assert.deepEqual(contents(candidate, 'review-release-reference-v2.mjs'), readFileSync(join(packages, 'review-release-reference-v2.mjs')));
});

// The optional inputs come from the account-gated SDK release. Unit CI never downloads them.
const archives = {
  '0.7.7': ['TOKENSAND_TEST_SDK_077', '23102263c8c664dd255a76fb046250aa39872d1cf5c0cd2f32dcfae6cda6b196'],
  '0.7.8': ['TOKENSAND_TEST_SDK_078', '8e9b280f804fe9e7a1dfb07af985b09c2cadb653e9aea0574314b4c04f6a0796'],
  '0.7.9': ['TOKENSAND_TEST_SDK_079', 'e9b5f320dd62a0d83190963d81050a568d68b65dfb0df8113cf32e48d5e1eaee'],
};

for (const [version, [variable, sdkSha]] of Object.entries(archives)) {
  const asset = process.env[variable];
  test(`private ${version} journals produce a release note only under their original checks`, { skip: asset ? false : `requires ${variable}` }, t => {
    assert.equal(sha(readFileSync(asset)), sdkSha);
    const dir = mkdtempSync(join(tmpdir(), 'tokensand-review-sdk-'));
    t.after(() => rmSync(dir, { recursive: true, force: true }));
    const repo = join(dir, 'repo'), installed = join(repo, 'node_modules/@tokensand/observability');
    mkdirSync(installed, { recursive: true });
    const env = { PATH: process.env.PATH, HOME: dir, TMPDIR: dir, GIT_CONFIG_NOSYSTEM: '1', GIT_TERMINAL_PROMPT: '0' };
    function run(program, args, expected = 0) {
      const proc = spawnSync(program, args, { cwd: repo, env, encoding: 'utf8', timeout: 30_000 });
      assert.ifError(proc.error);
      assert.equal(proc.status, expected, proc.stderr + proc.stdout);
      return proc.stdout.trim();
    }
    const git = (...args) => run('git', args);
    const node = (args, expected = 0) => run(process.execPath, args, expected);
    run('tar', ['-xzf', candidate, '-C', dir]);
    run('tar', ['-xzf', asset, '-C', installed, '--strip-components', '1']);
    git('init', '--quiet');
    writeFileSync(join(repo, '.gitignore'), 'node_modules/\n');
    writeFileSync(join(repo, 'observe.workflow.mjs'), `import {lookup} from './app.mjs';
      export default {id:'lookup',title:'Fact lookup',scope:'synthetic',checksVersion:'1',
        captureGitCommit:true,sourceFiles:['app.mjs'],evaluatorSourceFiles:[],repetitions:3,timeoutMs:1000,
        maxCallsPerRun:{baseline:0,candidate:0},cases:[{id:'corrected',input:['old','new']}],
        checks:[{id:'current',label:'Current fact'}],baseline:()=> 'new',
        candidate:lookup,evaluate:({output})=>({current:output==='new'})};`);
    function record(stage, index, expected) {
      writeFileSync(join(repo, 'app.mjs'), `export const lookup = rows => rows.at(${index}); // ${stage}\n`);
      git('add', '.');
      git('-c', 'user.name=SDK Test Fixture', '-c', 'user.email=fixture@example.invalid',
        '-c', 'commit.gpgsign=false', 'commit', '-qm', stage);
      const out = join(dir, stage), cli = join(installed, 'cli.mjs');
      node([cli, 'plan', './observe.workflow.mjs', '--out', out]);
      node([cli, 'run', join(out, 'plan.json'), out, '--local'], expected);
    }
    record('reference', -1, 0);
    const reference = git('rev-parse', 'HEAD');
    const publicCli = join(dir, 'package/cli.mjs');
    function review(stage, label, expected) {
      const note = join(dir, label + '.json');
      const output = node([publicCli, '--review-release', join(dir, 'reference'), join(dir, stage),
        '--reference', reference, '--all-cases', '--note', note], expected);
      assert.equal(existsSync(note), expected !== 2);
      return output;
    }
    record('broken', 0, 100);
    assert.match(review('broken', 'hold', 100), /regressed\s+3\/3 → 0\/3/);
    record('repaired', -1, 0);
    assert.match(review('repaired', 'pass', 0), /still passing\s+3\/3 → 3\/3/);
    if (version === '0.7.9') {
      const operation = join(installed, 'operation.mjs');
      const original = readFileSync(operation);
      writeFileSync(operation, Buffer.concat([original, Buffer.from('\n// modified\n')]));
      review('repaired', 'altered-package', 2);
      writeFileSync(operation, original);
      const frozenFile = join(dir, 'repaired/plan.json');
      const plan = JSON.parse(readFileSync(frozenFile));
      const originalRows = plan.sources.length;
      plan.sources = plan.sources.filter(({ path }) => !path.endsWith('/dist/v2/outbox.js'));
      assert.equal(plan.sources.length, originalRows - 1);
      writeFileSync(frozenFile, JSON.stringify(plan));
      review('repaired', 'missing-frozen-outbox', 2);
    }
  });
}
