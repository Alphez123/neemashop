/**
 * Neema Shop Desktop Application Launcher
 * Facilitates starting the Python desktop application via standard npm workflows.
 */

const { spawn, execSync } = require('child_process');
const path = require('path');
const fs = require('fs');

console.log('\x1b[36m%s\x1b[0m', '=======================================================');
console.log('\x1b[32m%s\x1b[0m', '      🛍️   NEEMA SHOP DESKTOP APPLICATION LAUNCHER       ');
console.log('\x1b[36m%s\x1b[0m', '=======================================================');

function findPython() {
    // Check local virtual environment if present
    const venvPythonWin = path.join(__dirname, '.venv', 'Scripts', 'python.exe');
    if (fs.existsSync(venvPythonWin)) {
        return venvPythonWin;
    }

    const candidates = ['python', 'py', 'python3'];
    for (const cmd of candidates) {
        try {
            execSync(`${cmd} --version`, { stdio: 'ignore' });
            return cmd;
        } catch (e) {
            // continue checking
        }
    }
    return 'python';
}

const pythonCmd = findPython();
const mainScript = path.join(__dirname, 'main.py');

console.log(`\x1b[90m[*] Using Python Runtime: ${pythonCmd}\x1b[0m`);
console.log(`\x1b[90m[*] Target Application:   ${mainScript}\x1b[0m`);
console.log('\x1b[33m[*] Initializing hovering splash screen & local security...\x1b[0m');

const appProcess = spawn(pythonCmd, [mainScript], {
    cwd: __dirname,
    stdio: 'inherit',
    windowsHide: false
});

appProcess.on('error', (err) => {
    console.error('\x1b[31m[!] Failed to launch Neema Shop Desktop:\x1b[0m', err.message);
    console.log('\x1b[33m[i] Please ensure Python 3.10+ and required packages are installed:\x1b[0m');
    console.log('    pip install -r requirements.txt');
    process.exit(1);
});

appProcess.on('close', (code) => {
    if (code === 0) {
        console.log('\x1b[32m[✓] Neema Shop closed cleanly.\x1b[0m');
    } else {
        console.log(`\x1b[90m[*] Application session ended with exit code: ${code}\x1b[0m`);
    }
});
