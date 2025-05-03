const { execSync } = require('child_process');

console.log('Testing architecture detection:');
console.log(`Platform: ${process.platform}`);
console.log(`Architecture: ${process.arch}`);
console.log(`Is ARM Mac: ${process.platform === 'darwin' && process.arch === 'arm64'}`);

// Check if electron-builder is installed
try {
  const version = execSync('npx electron-builder --version').toString().trim();
  console.log(`Electron Builder version: ${version}`);
} catch (err) {
  console.error('Error checking electron-builder version:', err.message);
}

console.log('\nIcon paths that will be used:');
const path = require('path');
const fs = require('fs');

const iconPaths = {
  win: path.join(__dirname, 'electron', 'assets', 'icons', 'win', 'icon.ico'),
  mac: path.join(__dirname, 'electron', 'assets', 'icons', 'mac', 'icon.png')
};

console.log(`Windows icon path: ${iconPaths.win}`);
console.log(`Windows icon exists: ${fs.existsSync(iconPaths.win)}`);
console.log(`macOS icon path: ${iconPaths.mac}`);
console.log(`macOS icon exists: ${fs.existsSync(iconPaths.mac)}`);

console.log('\nTest completed. Run "npm run build" to start the build process.'); 