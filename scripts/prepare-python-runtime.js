#!/usr/bin/env node
'use strict';

/**
 * Download and stage a redistributable Python runtime into ./python-runtime
 * for shipping with electron-builder (extraResources).
 *
 * This script uses python-build-standalone (astral-sh) release assets.
 *
 * Resulting layout:
 *   python-runtime/<platform>-<arch>/python/bin/python3
 *
 * Usage:
 *   node scripts/prepare-python-runtime.js
 *   node scripts/prepare-python-runtime.js --platform darwin --arch arm64
 *   node scripts/prepare-python-runtime.js --platform darwin --arch x64 --also-arch arm64
 */

const fs = require('fs');
const path = require('path');
const https = require('https');
const { execFileSync } = require('child_process');

const REPO = 'astral-sh/python-build-standalone';
const DEFAULT_PY_MINOR = '3.11';

function parseArgs(argv) {
  const out = {
    platform: process.platform,
    arch: process.arch,
    alsoArch: null,
    pythonMinor: DEFAULT_PY_MINOR,
    releaseTag: 'latest',
    variant: 'install_only', // or install_only_stripped
    force: false
  };

  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--platform') out.platform = argv[++i];
    else if (a === '--arch') out.arch = argv[++i];
    else if (a === '--also-arch') out.alsoArch = argv[++i];
    else if (a === '--python') out.pythonMinor = argv[++i];
    else if (a === '--tag') out.releaseTag = argv[++i];
    else if (a === '--variant') out.variant = argv[++i];
    else if (a === '--force') out.force = true;
    else if (a === '--help' || a === '-h') out.help = true;
  }

  return out;
}

function usage() {
  console.log(`\nprepare-python-runtime\n\n` +
    `Options:\n` +
    `  --platform <darwin|win32|linux>\n` +
    `  --arch <arm64|x64>\n` +
    `  --also-arch <arm64|x64>    Also stage a 2nd arch (useful for universal builds)\n` +
    `  --python <3.11|3.10|...>   Python minor version (default ${DEFAULT_PY_MINOR})\n` +
    `  --tag <YYYYMMDD|latest>    python-build-standalone release tag (default latest)\n` +
    `  --variant <install_only|install_only_stripped> (default install_only)\n` +
    `  --force                    Re-download/re-extract even if already present\n`);
}

function mapTarget({ platform, arch }) {
  const plat = platform;
  const a = arch === 'arm64' ? 'aarch64' : arch === 'x64' ? 'x86_64' : null;
  if (!a) throw new Error(`Unsupported arch: ${arch}`);

  if (plat === 'darwin') return { triple: `${a}-apple-darwin`, outName: `darwin-${arch}` };
  if (plat === 'linux') return { triple: `${a}-unknown-linux-gnu`, outName: `linux-${arch}` };
  if (plat === 'win32') {
    // python-build-standalone uses x86_64-pc-windows-msvc and aarch64-pc-windows-msvc
    return { triple: `${a}-pc-windows-msvc`, outName: `win32-${arch}` };
  }

  throw new Error(`Unsupported platform: ${platform}`);
}

function httpsJson(url, headers = {}) {
  return new Promise((resolve, reject) => {
    const req = https.get(url, { headers }, (res) => {
      let data = '';
      res.on('data', (c) => (data += c));
      res.on('end', () => {
        if (res.statusCode && res.statusCode >= 400) {
          return reject(new Error(`HTTP ${res.statusCode} for ${url}: ${data.slice(0, 500)}`));
        }
        try {
          resolve(JSON.parse(data));
        } catch (e) {
          reject(e);
        }
      });
    });
    req.on('error', reject);
  });
}

/**
 * Download a file with redirect following and depth limiting.
 * @param {string} url - URL to download from
 * @param {string} destPath - Local file path to write to
 * @param {number} depth - Current redirect depth (default 0)
 * @returns {Promise<void>}
 */
function downloadFile(url, destPath, depth = 0) {
  const MAX_REDIRECTS = 5;
  if (depth > MAX_REDIRECTS) {
    return Promise.reject(new Error(`Too many redirects (>${MAX_REDIRECTS}) for ${url}`));
  }

  return new Promise((resolve, reject) => {
    let settled = false; // Guard against multiple resolve/reject calls

    fs.mkdirSync(path.dirname(destPath), { recursive: true });
    const file = fs.createWriteStream(destPath);

    https.get(url, { headers: { 'User-Agent': 'bluesky-notifications-dashboard' } }, (res) => {
      // Handle redirects: close stream, cleanup partial file, follow redirect
      if (res.statusCode && res.statusCode >= 300 && res.statusCode < 400 && res.headers.location) {
        const newUrl = res.headers.location;
        res.destroy(); // Stop piping
        file.close(() => {
          // Wait for file close before unlinking and recursing
          fs.unlink(destPath, (unlinkErr) => {
            if (unlinkErr && unlinkErr.code !== 'ENOENT') {
              console.warn(`[downloadFile] Warning: failed to unlink partial file: ${unlinkErr.message}`);
            }
            if (!settled) {
              settled = true;
              resolve(downloadFile(newUrl, destPath, depth + 1));
            }
          });
        });
        return;
      }

      if (res.statusCode !== 200) {
        // Non-200 response: ensure we don't leave a partially written file on disk.
        // Drain response to allow the underlying socket to be reused/closed cleanly.
        res.resume?.();

        file.close(() => {
          fs.unlink(destPath, (unlinkErr) => {
            if (unlinkErr && unlinkErr.code !== 'ENOENT') {
              console.warn(`[downloadFile] Warning: failed to unlink partial file: ${unlinkErr.message}`);
            }
            if (!settled) {
              settled = true;
              reject(new Error(`Download failed HTTP ${res.statusCode}: ${url}`));
            }
          });
        });
        return;
      }
      res.pipe(file);
      file.on('finish', () => file.close(() => { if (!settled) { settled = true; resolve(); } }));
    }).on('error', (err) => {
      try { fs.unlinkSync(destPath); } catch (_) {}
      reject(err);
    });
  });
}

function extractTarGz(archivePath, destDir) {
  fs.mkdirSync(destDir, { recursive: true });
  execFileSync('tar', ['-xzf', archivePath, '-C', destDir], { stdio: 'inherit' });
}

function chmodX(p) {
  try {
    const st = fs.statSync(p);
    // add u+x
    fs.chmodSync(p, st.mode | 0o100);
  } catch (_) {}
}

async function stageOne({ platform, arch, pythonMinor, releaseTag, variant, force }) {
  const { triple, outName } = mapTarget({ platform, arch });
  const root = path.join(process.cwd(), 'python-runtime', outName);
  const pythonBin = platform === 'win32'
    ? path.join(root, 'python', 'python.exe')
    : path.join(root, 'python', 'bin', 'python3');

  if (!force && fs.existsSync(pythonBin)) {
    console.log(`[python-runtime] Already present: ${pythonBin}`);
    return { root, pythonBin };
  }

  // ensure clean dir if force
  if (force && fs.existsSync(root)) {
    fs.rmSync(root, { recursive: true, force: true });
  }

  const ghHeaders = {
    'User-Agent': 'bluesky-notifications-dashboard',
    'Accept': 'application/vnd.github+json'
  };

  let release;
  if (releaseTag === 'latest') {
    release = await httpsJson(`https://api.github.com/repos/${REPO}/releases/latest`, ghHeaders);
  } else {
    release = await httpsJson(`https://api.github.com/repos/${REPO}/releases/tags/${releaseTag}`, ghHeaders);
  }

  const prefix = `cpython-${pythonMinor}.`;
  const suffix = `${triple}-${variant}.tar.gz`;
  const asset = (release.assets || []).find((a) => typeof a.name === 'string' && a.name.startsWith(prefix) && a.name.endsWith(suffix));

  if (!asset) {
    const examples = (release.assets || []).slice(0, 25).map((a) => a.name).join('\n  ');
    throw new Error(
      `Could not find python-build-standalone asset for ${platform}/${arch} ${pythonMinor} (${variant}).\n` +
      `Wanted suffix: ${suffix}\n` +
      `Release: ${release.tag_name}\n` +
      `First assets:\n  ${examples}`
    );
  }

  const cacheDir = path.join(process.cwd(), '.cache', 'python-runtime');
  const archivePath = path.join(cacheDir, `${asset.name}`);

  console.log(`[python-runtime] Downloading ${asset.name}`);
  if (!fs.existsSync(archivePath) || force) {
    await downloadFile(asset.browser_download_url, archivePath);
  } else {
    console.log(`[python-runtime] Using cached archive: ${archivePath}`);
  }

  console.log(`[python-runtime] Extracting to ${root}`);
  extractTarGz(archivePath, root);

  chmodX(pythonBin);

  // quick sanity check
  try {
    const cmd = pythonBin;
    const args = ['--version'];
    const out = execFileSync(cmd, args, { encoding: 'utf8' });
    console.log(`[python-runtime] Staged interpreter OK: ${out.trim()}`);
  } catch (e) {
    console.warn('[python-runtime] Warning: could not run staged python to verify:', e.message);
  }

  return { root, pythonBin };
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  if (args.help) return usage();

  // Stage primary
  await stageOne(args);

  // Optional 2nd arch
  if (args.alsoArch) {
    await stageOne({ ...args, arch: args.alsoArch });
  }

  console.log('[python-runtime] Done.');
  console.log('Next: run `npm run build:<target>` to package the runtime into the app.');
}

main().catch((err) => {
  console.error('[python-runtime] Failed:', err);
  process.exit(1);
});
