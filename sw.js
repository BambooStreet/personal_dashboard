// 오프라인용 캐시. 온라인이면 늘 새 파일을 받고, 끊겼을 때만 저장본을 쓴다.
// 같은 주소의 블로그 서비스 워커가 다른 캐시를 지우므로, 열 때마다 다시 채우고 이 캐시만 읽는다.
// shortcut: 연결이 아주 느리면 저장본 대신 응답을 기다린다, 불편해지면 제한 시간을 둔다
const CACHE = 'my-desk';
const FILES = ['./', 'tokens.css', 'rank.js', 'feed.json', 'manifest.webmanifest',
  ...['mac', 'cat', 'save', 'settings', 'icon-192'].map(name => `assets/${name}.png`)];

addEventListener('install', e => {
  skipWaiting();
  e.waitUntil(caches.open(CACHE).then(cache => cache.addAll(FILES.map(url => new Request(url, { cache: 'reload' })))));
});
addEventListener('activate', e => e.waitUntil(clients.claim()));

addEventListener('fetch', e => {
  const { request } = e, { href, hostname } = new URL(request.url);
  const font = hostname === 'fonts.googleapis.com' || hostname === 'fonts.gstatic.com';
  if (request.method === 'GET' && (font || href.startsWith(registration.scope))) e.respondWith(answer(e, font));
});

async function answer(e, font) {
  const { request } = e, cache = await caches.open(CACHE);
  try {
    // GitHub Pages가 10분간 저장하게 하므로, 배포 직후 새 파일과 옛 파일이 섞이지 않게 매번 확인한다
    const response = await fetch(request, font ? {} : { cache: 'no-cache' });
    if (response.status === 200) e.waitUntil(cache.put(request, response.clone()));
    return response;
  } catch {
    return await cache.match(request.mode === 'navigate' ? './' : request) ?? Response.error();
  }
}
