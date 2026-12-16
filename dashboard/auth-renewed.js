'use strict';
try { new BroadcastChannel('resumeops-auth').postMessage('renewed'); } catch {}
try { localStorage.setItem('resumeops.authRenewed', String(Date.now())); } catch {}
try { window.opener?.postMessage('resumeops-auth-renewed', location.origin); } catch {}
if (window.opener) setTimeout(() => window.close(), 600);
// Signed in again in this same tab (pop-ups blocked): back to the dashboard, which continues the saved work. Any
// value returns there, including those sent by pages opened before the legacy pages were removed (Dec 2026).
if (new URLSearchParams(location.search).has('return')) location.replace('/');
