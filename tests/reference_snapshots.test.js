const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const root = 'newsnerd/customnerd-website/';
const store = () => { const data = new Map(); return {getItem: k => data.get(k) || null, setItem: (k,v) => data.set(k,v), removeItem: k => data.delete(k)}; };
function context(storage) {
    const target = {innerText: '', innerHTML: ''};
    // URL is needed by reference.js's safeHttpUrl (PR #5), as in a browser.
    const c = {console, localStorage: storage, URL, URLSearchParams, window: {location: {search: ''}}, document: {getElementById: () => target}};
    vm.createContext(c);
    vm.runInContext(fs.readFileSync(root+'reference_snapshots.js','utf8'),c);
    c.NewsReferenceSnapshots = c.window.NewsReferenceSnapshots;
    vm.runInContext(fs.readFileSync(root+'reference.js','utf8'),c);
    return {c,target};
}
const article = title => ({title, url: 'https://example.com/'+title, summary: 'Analysis '+title});
test('A -> B -> reload A stays A for both source groups', () => {
    const storage=store(), {c,target}=context(storage), snap=c.NewsReferenceSnapshots;
    const a=snap.save(storage,[article('A')],[article('GA')]);
    snap.save(storage,[article('B')],[article('GB')]);
    storage.setItem('referenceObject',JSON.stringify([article('B')]));
    storage.setItem('googleReferenceObject',JSON.stringify([article('GB')]));
    for (const [group,title] of [['main','A'],['google','GA']]) {
        c.window.location.search=`?ref=0&group=${group}&result=${a}`;
        c.loadReferenceContent();
        assert.match(target.innerHTML,new RegExp('Analysis '+title));
        assert.equal(storage.getItem('url'),'https://example.com/'+title);
    }
});
test('parallel page contexts preserve separate snapshots',()=>{
 const storage=store(), one=context(storage), two=context(storage);
 const a=one.c.NewsReferenceSnapshots.save(storage,[article('A')],[]);
 const b=two.c.NewsReferenceSnapshots.save(storage,[article('B')],[]);
 assert.notEqual(a,b);
 assert.equal(one.c.NewsReferenceSnapshots.load(storage,a,'main')[0].title,'A');
 assert.equal(two.c.NewsReferenceSnapshots.load(storage,b,'main')[0].title,'B');
});
test('legacy, missing, malformed and invalid links fail closed and clear stale article URL',()=>{
 for(const query of ['?ref=0','?ref=0&result=missing','?ref=0&result=../x','?ref=0&result=valid&group=other','?ref=0x&result=valid']) {
  const storage=store(), {c,target}=context(storage);
  storage.setItem('referenceObject',JSON.stringify([article('WRONG')]));
  storage.setItem('url','https://example.com/WRONG');
  storage.setItem('newsnerd.references.v1.valid',JSON.stringify({main:[article('A')]}));
  c.window.location.search=query;c.loadReferenceContent();
  assert.ok(target.innerText.includes('unavailable') || target.innerText==='Reference not found.');
  assert.equal(storage.getItem('url'),null);
  assert.equal(target.innerHTML,'');
 }
});
test('corrupt snapshot and full storage never fall back to newest arrays',()=>{
 const storage=store(), {c,target}=context(storage);
 storage.setItem('newsnerd.references.v1.bad','{');c.window.location.search='?ref=0&result=bad';
 c.loadReferenceContent();assert.match(target.innerText,/unavailable/);
 assert.equal(c.NewsReferenceSnapshots.save({setItem(){throw Error('quota')}},[],[]),null);
});
test('actual link formatter pins result identity and disables unsafe fallback',()=>{
 const storage=store(), {c}=context(storage);
 c.referenceResultId=c.NewsReferenceSnapshots.save(storage,[article('A')],[]);c.withCitationScopeNote=x=>x;
 const src=fs.readFileSync(root+'index.js','utf8');
 vm.runInContext(src.slice(src.indexOf('function formatReferencesFromData('),src.indexOf('const formatReferences =')),c);
 const first=c.formatReferencesFromData([article('A')],'','References:');
 assert.ok(first.includes('result='+c.referenceResultId));
 assert.match(c.formatReferencesFromData([article('B')],'','References:'),/\[1\] A</);
 assert.doesNotMatch(c.formatReferencesFromData([article('B')],'','References:'),/\[1\] B</);
 c.referenceResultId=null;
 assert.doesNotMatch(c.formatReferencesFromData([article('A')],'','References:'),/href=/);
});
