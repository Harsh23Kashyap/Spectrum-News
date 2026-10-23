/* Per-answer citation snapshots. Old links must never resolve from a newer answer. */
(function (root) {
    'use strict';
    const prefix = 'newsnerd.references.v1.';
    const validId = /^[A-Za-z0-9_-]{1,100}$/;
    function save(storage, main, google) {
        const id = root.crypto && typeof root.crypto.randomUUID === 'function'
            ? root.crypto.randomUUID()
            : Date.now().toString(36) + '_' + Math.random().toString(36).slice(2);
        try {
            // Each write uses its own key, so parallel tabs do not overwrite one another.
            storage.setItem(prefix + id, JSON.stringify({
                main: Array.isArray(main) ? main : [],
                google: Array.isArray(google) ? google : []
            }));
            return id;
        } catch (error) {
            console.warn('Citation snapshot could not be saved:', error);
            return null;
        }
    }
    function load(storage, id, group) {
        if (!validId.test(String(id || '')) || !['main', 'google'].includes(group)) return null;
        try {
            const value = JSON.parse(storage.getItem(prefix + id));
            return value && Array.isArray(value[group]) ? value[group] : null;
        } catch (error) { return null; }
    }
    root.NewsReferenceSnapshots = { save, load };
})(typeof window !== 'undefined' ? window : globalThis);
