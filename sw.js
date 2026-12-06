/* Sitting — service worker. Bump CACHE when shipping changes so clients refresh. */
var CACHE = "sitting-v32";
var SHELL = [
  "./",
  "index.html",
  "manifest.webmanifest",
  "bell.mp3",
  "icons/icon-192.png",
  "icons/icon-512.png",
  "icons/icon-maskable-512.png",
  "icons/apple-touch-icon.png"
];

// Fill the new cache straight from the network. {cache:"reload"} bypasses the browser's
// HTTP cache: GitHub Pages sends max-age=600, so a plain addAll() could store the
// previous version's files under the new cache name and keep serving them.
self.addEventListener("install", function(event){
  event.waitUntil(
    caches.open(CACHE).then(function(cache){
      return cache.addAll(SHELL.map(function(u){ return new Request(u, {cache: "reload"}); }));
    })
  );
  self.skipWaiting();
});

self.addEventListener("activate", function(event){
  event.waitUntil(
    caches.keys().then(function(keys){
      return Promise.all(keys.map(function(k){
        if(k !== CACHE) return caches.delete(k);
      }));
    }).then(function(){ return self.clients.claim(); })
  );
});

// The page itself (navigations): network-first, so a new version shows up on the next
// open whenever the phone is online; if the network is absent or slow (3 s), the
// cached page is used, so the app still opens offline.
// Everything else: cache-first with network fallback.
self.addEventListener("fetch", function(event){
  var req = event.request;
  if(req.method !== "GET") return;

  if(req.mode === "navigate"){
    event.respondWith(new Promise(function(resolve){
      var done = false;
      function fromCache(){
        if(done) return; done = true;
        caches.match("index.html").then(function(hit){
          resolve(hit || fetch(req));
        });
      }
      var t = setTimeout(fromCache, 3000);
      fetch(req, {cache: "no-store"}).then(function(resp){
        if(!resp || !resp.ok){ clearTimeout(t); fromCache(); return; }
        var copy = resp.clone();
        caches.open(CACHE).then(function(c){ c.put("index.html", copy); }).catch(function(){});
        if(done) return; done = true; clearTimeout(t);
        resolve(resp);
      }).catch(function(){ clearTimeout(t); fromCache(); });
    }));
    return;
  }

  event.respondWith(
    caches.match(req).then(function(hit){
      if(hit) return hit;
      return fetch(req).then(function(resp){
        var copy = resp.clone();
        caches.open(CACHE).then(function(cache){ cache.put(req, copy); }).catch(function(){});
        return resp;
      });
    })
  );
});
