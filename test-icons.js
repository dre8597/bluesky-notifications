const { execSync } = require('child_process');
const fs = require('fs');
const path = require('path');

console.log('Testing icon download...');

// Create directories
const winIconDir = path.join(__dirname, 'electron', 'assets', 'icons', 'win');
const macIconDir = path.join(__dirname, 'electron', 'assets', 'icons', 'mac');

if (!fs.existsSync(winIconDir)) {
  fs.mkdirSync(winIconDir, { recursive: true });
}

if (!fs.existsSync(macIconDir)) {
  fs.mkdirSync(macIconDir, { recursive: true });
}

// Define icon paths
const winIconPath = path.join(winIconDir, 'icon.ico');
const macIconPath = path.join(macIconDir, 'icon.png');

try {
  // Download Windows icon
  console.log('Downloading Windows icon...');
  execSync(`curl -L -o "${winIconPath}" https://github.com/electron/electron/raw/main/shell/browser/resources/win/electron.ico`, { stdio: 'inherit' });
  console.log('Windows icon downloaded successfully.');
  
  // Download Mac icon
  console.log('Downloading Mac icon...');
  execSync(`curl -L -o "${macIconPath}" https://github.com/electron/electron/raw/main/shell/common/resources/electron.png`, { stdio: 'inherit' });
  console.log('Mac icon downloaded successfully.');
  
  console.log('Icon download test completed successfully.');
} catch (error) {
  console.error('Error during icon test:', error.message);
} 