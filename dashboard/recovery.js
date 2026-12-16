/* Recoverable work is bounded to the authenticated account and this browser. */
'use strict';
const ResumeRecovery = (() => {
  const TTL = 24 * 60 * 60 * 1000;
  let database;
  function db() {
    if (!database) database = new Promise((resolve,reject) => {
      const req = indexedDB.open('resumeops-recovery',1);
      req.onupgradeneeded = () => req.result.createObjectStore('work');
      req.onsuccess = () => {
        const connection = req.result;
        const tx = connection.transaction('work','readwrite');
        const cursor = tx.objectStore('work').openCursor();
        const cutoff = Date.now() - TTL;
        cursor.onsuccess = () => {
          const item = cursor.result;
          if (!item) return;
          if (item.value.saved < cutoff) item.delete();
          item.continue();
        };
        tx.oncomplete = () => resolve(connection);
        tx.onabort = () => reject(tx.error);
      };
      req.onerror = () => reject(req.error);
    });
    return database;
  }
  async function run(mode, action) {
    const owner = ResumeAuth.owner || (await ResumeAuth.ready()).owner;
    const connection = await db();
    return new Promise((resolve,reject) => {
      const tx = connection.transaction('work',mode);
      const req = action(tx.objectStore('work'),owner);
      tx.oncomplete = () => resolve(req.result);
      tx.onabort = tx.onerror = () => reject(tx.error || req.error);
    });
  }
  async function read(key) {
    const value=await run('readonly',(store,owner) => store.get(owner+':'+key));
    return value && Date.now()-value.saved<=TTL ? value.value : null;
  }
  const put = (key,value) => run('readwrite',(store,owner) => store.put({saved:Date.now(),value},owner+':'+key));
  const remove = key => run('readwrite',(store,owner) => store.delete(owner+':'+key));
  // A resume PDF is saved under the name the server gives it (Candidate_Name_Designation_vN.pdf, the same from every
  // page): the UTF-8 filename* of its Content-Disposition. Other files, and a PDF the server sends no such name
  // for, keep action.name.
  function serverName(response) {
    if (!/^application\/pdf/i.test(response.headers.get('Content-Type') || '')) return '';
    const header = response.headers.get('Content-Disposition') || '';
    const utf8 = /filename\*\s*=\s*UTF-8''([^;\s]+)/i.exec(header);
    if (!utf8) return '';  // a revision the server cannot name keeps the page's own name
    try { return decodeURIComponent(utf8[1]); } catch { /* malformed: use the ASCII name */ }
    const ascii = /filename\s*=\s*"([^"]+)"/i.exec(header);
    return ascii ? ascii[1] : '';
  }
  async function download(action, key = 'download') {
    const result = await ResumeAuth.call(action.url, {}, 120000);
    if (!result.ok) throw new Error('Download is unavailable. Try again after signing in.');
    const blob = await result.blob();
    if (!blob.size) throw new Error('The download was empty.');
    const url=URL.createObjectURL(blob);
    const link=document.createElement('a');
    link.href=url; link.download=serverName(result) || action.name;
    document.body.append(link);link.click();link.remove();
    setTimeout(() => URL.revokeObjectURL(url),15000);
    await remove(key);
  }
  return {read,put,remove,download};
})();
