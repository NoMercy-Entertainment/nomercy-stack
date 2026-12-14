// image.nomercy.tv: NoMercy's own artwork from R2 (bucket "media"), everything else from TMDB.
// Path shape: /<size>/<file>, size = original | w92..w1280 | h632 (TMDB sizes).
const SIZE = /^(original|w\d{2,4}|h\d{2,4})$/;
const FILE = /^[A-Za-z0-9_-]+\.(jpg|jpeg|png|webp|svg)$/;
const CACHE = 'public, max-age=2592000, immutable';

export default {
  async fetch(request, env) {
    if (request.method !== 'GET' && request.method !== 'HEAD') {
      return new Response('Method not allowed', { status: 405 });
    }
    const [size, file, extra] = new URL(request.url).pathname.slice(1).split('/');
    if (extra !== undefined || !SIZE.test(size ?? '') || !FILE.test(file ?? '')) {
      return new Response('Not found', { status: 404 });
    }

    const own = await env.MEDIA.get(`original/${file}`);
    if (own) {
      const headers = new Headers({ 'Cache-Control': CACHE, 'Access-Control-Allow-Origin': '*' });
      own.writeHttpMetadata(headers);
      if (!headers.has('Content-Type')) headers.set('Content-Type', 'image/jpeg');
      return new Response(request.method === 'HEAD' ? null : own.body, { headers });
    }

    const tmdb = await fetch(`https://image.tmdb.org/t/p/${size}/${file}`, { cf: { cacheEverything: true, cacheTtl: 2592000 } });
    if (!tmdb.ok) return new Response('Not found', { status: tmdb.status === 404 ? 404 : 502 });
    const headers = new Headers({
      'Content-Type': tmdb.headers.get('Content-Type') ?? 'image/jpeg',
      'Cache-Control': CACHE,
      'Access-Control-Allow-Origin': '*',
    });
    return new Response(request.method === 'HEAD' ? null : tmdb.body, { headers });
  },
};
