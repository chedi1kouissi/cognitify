const SESSION_ID = "mock_session_" + Math.random().toString(36).substr(2, 9);
let eventBatch = [];
let lastScrollY = window.scrollY;
let lastScrollTime = Date.now();
let dwellTimer = null;
let currentDwellElement = null;
let dwellStartTime = Date.now();

const statusEl = document.getElementById('status');

// 1. Scroll Tracking (Velocity)
window.addEventListener('scroll', () => {
    clearTimeout(dwellTimer);
    
    const now = Date.now();
    const currentScrollY = window.scrollY;
    
    const distance = Math.abs(currentScrollY - lastScrollY);
    const timeDelta = now - lastScrollTime;
    
    if (timeDelta > 50) { // Debounce extremely rapid events
        const velocity = distance / (timeDelta / 1000); // pixels per second
        
        eventBatch.push({
            type: 'scroll',
            timestamp: now,
            velocity: velocity,
            positionY: currentScrollY
        });
        
        lastScrollY = currentScrollY;
        lastScrollTime = now;
        updateStatus();
    }

    // Reset dwell timer
    dwellTimer = setTimeout(() => {
        logDwell();
    }, 1000);
});

// 2. Dwell Tracking (Time looking at same spot)
function logDwell() {
    eventBatch.push({
        type: 'dwell',
        timestamp: Date.now(),
        duration_ms: Date.now() - dwellStartTime,
        positionY: window.scrollY
    });
    dwellStartTime = Date.now();
    updateStatus();
}

// Start initial dwell timer
dwellTimer = setTimeout(logDwell, 1000);

// 3. Tab Visibility (Blur)
document.addEventListener('visibilitychange', () => {
    eventBatch.push({
        type: 'visibility_change',
        timestamp: Date.now(),
        status: document.visibilityState // 'hidden' or 'visible'
    });
    updateStatus();
});

// 4. Mouse Movement (Erratic/Rapid tracking)
let lastMouseX = 0;
let lastMouseY = 0;
let lastMouseTime = Date.now();

document.addEventListener('mousemove', (e) => {
    const now = Date.now();
    const timeDelta = now - lastMouseTime;

    if (timeDelta > 100) { // Check every 100ms
        const distance = Math.sqrt(Math.pow(e.clientX - lastMouseX, 2) + Math.pow(e.clientY - lastMouseY, 2));
        const velocity = distance / (timeDelta / 1000); // pixels per second

        if (velocity > 1000) { // Threshold for "rapid" or erratic movement
            eventBatch.push({
                type: 'rapid_mouse',
                timestamp: now,
                velocity: velocity
            });
            updateStatus();
        }

        lastMouseX = e.clientX;
        lastMouseY = e.clientY;
        lastMouseTime = now;
    }
});

function updateStatus() {
    statusEl.textContent = `Events batched: ${eventBatch.length}`;
}

// 4. Batch sender (Every 5 seconds)
setInterval(async () => {
    if (eventBatch.length === 0) return;

    const payload = {
        session_id: SESSION_ID,
        events: eventBatch
    };

    const count = eventBatch.length;
    eventBatch = []; // Clear batch
    updateStatus();

    try {
        await fetch('http://127.0.0.1:5000/api/events/batch', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        console.log(`Sent ${count} events.`);
    } catch (e) {
        console.error("Failed to send batch", e);
        // Optional: Push events back onto batch if failed
    }
}, 5000);
