/* Guarda os arquivos do app para abrir rápido e funcionar com sinal fraco (mesmo caminho do Caderno do Sensei).
   - icons/, fontes, ilustrações e bibliotecas (jspdf, supabase): saem direto do aparelho.
     Se mudar algum deles, troque o número do CACHE abaixo (ou o nome do arquivo).
   - o resto (página, nuvem.js, config.js, manifest, logo): tenta a internet primeiro e, se ela demorar
     mais de 3 segundos ou faltar, abre a cópia salva. A cópia nova fica guardada para a próxima abertura.
   - Supabase e qualquer outro domínio: nunca passam por aqui.
   Para publicar uma versão nova: edite os arquivos, aumente o número abaixo e faça o push. */
const CACHE = "caderno-al-v16";
const SHELL = [
  "./",
  "index.html",
  "manifest.webmanifest",
  "config.js",
  "nuvem.js",
  "supabase.js",
  "jspdf.umd.min.js",
  "manrope-latin-wght-normal.woff2",
  "newsreader-latin-wght-normal.woff2",
  "icons/favicon-48.png",
  "icons/icon-180.png",
  "icons/icon-192.png",
  "icons/icon-512.png",
  "icons/maskable-512.png",
  "logo-ana-luisa.png",
  "j1.jpg", "j2.jpg", "j3.jpg", "j4.jpg",
  "b1.jpg", "b2.jpg", "b3.jpg",
  "r1.jpg", "r2.jpg", "r3.jpg"
];
const STATIC = /(\/icons\/|\.woff2$|\.jpg$|\/jspdf\.umd\.min\.js$|\/supabase\.js$)/;
const ESPERA = 3000;

self.addEventListener("install", (e) => {
  // cache:"reload" ignora o cache HTTP (GitHub Pages guarda arquivos por ~10 min) e garante arquivos novos
  e.waitUntil(
    caches.open(CACHE)
      .then((c) => Promise.all(SHELL.map((u) =>
        fetch(new Request(u, { cache: "reload" })).then((r) => { if (!r.ok) throw new Error(u); return c.put(u, r); })
      )))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys()
      .then((ks) => Promise.all(ks.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

const guarda = (req, res) => {
  if (res && res.ok && !res.redirected) { const copia = res.clone(); caches.open(CACHE).then((c) => c.put(req, copia)); }
  return res;
};
const salvo = (req) => caches.match(req, { ignoreSearch: true })
  .then((m) => m || (req.mode === "navigate" ? caches.match("./") : undefined));

function novaOuSalva(req) {
  return new Promise((resolve) => {
    let feito = false;
    const fim = (r) => { if (!feito && r) { feito = true; resolve(r); } };
    const timer = setTimeout(() => { salvo(req).then(fim); }, ESPERA);
    // cache:"no-cache" pede ao servidor a versão atual (sem usar a cópia de ~10 min do navegador)
    const pedido = req.mode === "navigate"
      ? fetch(req.url, { cache: "no-cache", credentials: "same-origin" }).then((res) => (res.redirected ? fetch(req) : res))
      : fetch(new Request(req, { cache: "no-cache" }));
    pedido
      .then((res) => { clearTimeout(timer); guarda(req, res); fim(res); })
      .catch(() => { clearTimeout(timer); salvo(req).then((r) => { if (r) fim(r); else resolve(Response.error()); }); });
  });
}

self.addEventListener("fetch", (e) => {
  const req = e.request, url = new URL(req.url);
  if (req.method !== "GET" || url.origin !== self.location.origin) return;
  if (STATIC.test(url.pathname)) {
    e.respondWith(caches.match(req, { ignoreSearch: true }).then((m) => m || fetch(req).then((res) => guarda(req, res))));
    return;
  }
  e.respondWith(novaOuSalva(req));
});
