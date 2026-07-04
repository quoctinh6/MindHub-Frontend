import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const distDir = path.join(__dirname, 'dist');
const htmlPath = path.join(distDir, 'index.html');

console.log('Post-build script running...');
if (fs.existsSync(htmlPath)) {
  let html = fs.readFileSync(htmlPath, 'utf8');

  // Match Vite's injected script tag: <script type="module" crossorigin src="/assets/index-XXXX.js"></script>
  const scriptRegex = /<script type="module" crossorigin src="([^"]+)"><\/script>/;
  const match = html.match(scriptRegex);

  if (match) {
    const jsUrl = match[1];
    console.log(`Found main JS bundle URL: ${jsUrl}`);

    // Get the exact file size on disk (Vite outputs under dist directory)
    const localJsPath = path.join(distDir, jsUrl.replace(/^\//, ''));
    let fileSize = 1000000; // fallback 1MB
    if (fs.existsSync(localJsPath)) {
      const stats = fs.statSync(localJsPath);
      fileSize = stats.size;
      console.log(`JS Bundle file size: ${fileSize} bytes`);
    } else {
      console.log(`WARNING: Local JS file not found at ${localJsPath}`);
    }

    // Replace the script tag with our custom XHR progress loader
    const loaderCode = `
      <script>
        (function() {
          // Global error catcher to display any execution errors on screen for debugging
          window.addEventListener('error', function(e) {
            const text = document.getElementById('preloader-text');
            if (text) {
              text.textContent = 'Lỗi hệ thống: ' + e.message + ' (Dòng ' + e.lineno + ')';
              text.style.color = '#ef4444';
            }
          });
          
          // Poll for DOM readiness of preloader elements since script runs in <head>
          const initInterval = setInterval(function() {
            const text = document.getElementById('preloader-text');
            if (text) {
              text.textContent = 'Đang kết nối máy chủ...';
              clearInterval(initInterval);
            }
          }, 10);
          
          // Simulated progress for the connection phase (TTFB) so it doesn't look frozen
          let connProgress = 0;
          const connInterval = setInterval(function() {
            const bar = document.getElementById('preloader-bar');
            const text = document.getElementById('preloader-text');
            if (connProgress < 25) {
              connProgress += 1;
              if (bar) bar.style.width = connProgress + '%';
              if (text) text.textContent = 'Đang kết nối máy chủ: ' + connProgress + '%';
            } else {
              clearInterval(connInterval);
            }
          }, 150);
          
          const xhr = new XMLHttpRequest();
          xhr.open('GET', '${jsUrl}', true);
          
          let hasStartedLoading = false;
          function startRealProgress() {
            if (!hasStartedLoading) {
              hasStartedLoading = true;
              clearInterval(connInterval);
              clearInterval(initInterval);
            }
          }
          
          const totalSize = ${fileSize}; // Hardcoded bundle size in bytes
          
          xhr.onprogress = function(event) {
            startRealProgress();
            const bar = document.getElementById('preloader-bar');
            const text = document.getElementById('preloader-text');
            const loaded = event.loaded;
            const total = event.lengthComputable ? event.total : totalSize;
            const percent = Math.round((loaded / total) * 100);
            const displayPercent = Math.min(Math.max(percent, connProgress), 99);
            if (bar) bar.style.width = displayPercent + '%';
            if (text) text.textContent = 'Đang tải tài nguyên: ' + displayPercent + '%';
          };
          
          xhr.onload = function() {
            startRealProgress();
            const bar = document.getElementById('preloader-bar');
            const text = document.getElementById('preloader-text');
            if (xhr.status === 200) {
              if (text) text.textContent = 'Đang khởi chạy...';
              if (bar) bar.style.width = '100%';
              
              setTimeout(function() {
                // Execute code directly via inline script tag to avoid blob: CSP restrictions
                const script = document.createElement('script');
                script.type = 'module';
                script.textContent = xhr.responseText;
                document.body.appendChild(script);
              }, 50);
            } else {
              if (text) text.textContent = 'Lỗi tải tài nguyên hệ thống (Mã: ' + xhr.status + ')';
            }
          };
          
          xhr.onerror = function() {
            clearInterval(connInterval);
            clearInterval(initInterval);
            const text = document.getElementById('preloader-text');
            if (text) text.textContent = 'Lỗi kết nối máy chủ. Vui lòng tải lại trang!';
          };
          
          xhr.send();
        })();
      </script>
    `;

    // Replace the original script tag
    html = html.replace(scriptRegex, loaderCode);
    fs.writeFileSync(htmlPath, html, 'utf8');
    console.log('Successfully injected real progress loader into dist/index.html!');
  } else {
    console.log('Main JS bundle script tag not found in dist/index.html');
  }
} else {
  console.log('dist/index.html does not exist');
}
