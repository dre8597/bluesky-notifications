const fs = require('fs');
const path = require('path');
const { createCanvas } = require('canvas');
const pngToIco = require('png-to-ico');
const { execSync } = require('child_process');

// File paths
const macIconPath = path.join(__dirname, 'electron', 'assets', 'icons', 'mac', 'icon.png');
const winIconPath = path.join(__dirname, 'electron', 'assets', 'icons', 'win', 'icon.ico');
const tempPngPath = path.join(__dirname, 'electron', 'assets', 'icons', 'win', 'icon.png');

// Ensure directories exist
function ensureIconDirectories() {
  const iconDirs = [
    path.join(__dirname, 'electron', 'assets', 'icons', 'mac'),
    path.join(__dirname, 'electron', 'assets', 'icons', 'win')
  ];

  for (const dir of iconDirs) {
    if (!fs.existsSync(dir)) {
      console.log(`Creating icon directory: ${dir}`);
      fs.mkdirSync(dir, { recursive: true });
    }
  }
}

// Create a valid PNG icon
async function createValidPngIcon(targetPath, size = 1024) {
  console.log(`Creating valid PNG icon at ${targetPath}`);
  
  // Create a canvas with the specified size
  const canvas = createCanvas(size, size);
  const ctx = canvas.getContext('2d');
  
  // Fill with a gradient (more interesting than a solid color)
  const gradient = ctx.createLinearGradient(0, 0, size, size);
  gradient.addColorStop(0, '#3498db');
  gradient.addColorStop(1, '#9b59b6');
  ctx.fillStyle = gradient;
  ctx.fillRect(0, 0, size, size);
  
  // Draw a simple icon shape
  ctx.beginPath();
  ctx.arc(size/2, size/2, size/3, 0, Math.PI * 2);
  ctx.fillStyle = 'white';
  ctx.fill();
  
  // Add a letter in the center
  ctx.font = `bold ${size/2}px Arial`;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillStyle = '#34495e';
  ctx.fillText('B', size/2, size/2);
  
  // Save to file
  const buffer = canvas.toBuffer('image/png');
  fs.writeFileSync(targetPath, buffer);
  console.log(`Created PNG icon at ${targetPath}`);
  return targetPath;
}

// Convert PNG to ICO format
async function createIcoFromPng(pngPath, icoPath) {
  console.log(`Converting PNG to ICO: ${pngPath} -> ${icoPath}`);
  try {
    const buffer = await pngToIco([pngPath]);
    fs.writeFileSync(icoPath, buffer);
    console.log(`Created ICO file at ${icoPath}`);
  } catch (err) {
    console.error(`Error converting PNG to ICO: ${err.message}`);
    throw err;
  }
}

// Main function
async function main() {
  try {
    console.log('Starting icon fix process...');
    
    // Ensure directories exist
    ensureIconDirectories();
    
    // Create valid PNG for Mac
    await createValidPngIcon(macIconPath);
    
    // Create valid PNG for Windows
    await createValidPngIcon(tempPngPath, 256);
    
    // Convert PNG to ICO for Windows
    await createIcoFromPng(tempPngPath, winIconPath);
    
    console.log('Icon fix completed successfully!');
    
    // Clean up temporary files
    if (fs.existsSync(tempPngPath)) {
      fs.unlinkSync(tempPngPath);
    }
    
  } catch (err) {
    console.error(`Error fixing icons: ${err.message}`);
    process.exit(1);
  }
}

// Run the main function
main(); 