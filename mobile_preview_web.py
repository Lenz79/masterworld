"""Read-only mounted phone sandbox. Exposes exact synthetic assets, never an API proxy."""
from __future__ import annotations
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit
from gzip import decompress
from io import BytesIO
from zipfile import ZipFile

BASE = '/mobile-preview'
SITE = 'https://metaphysics-masterworld.onrender.com'
ASSETS = frozenset(('index.html','bazi_view.html','ziwei_view.html','qimen_view.html','liuyao_view.html',
 'sandbox_session.js','sandbox_fixtures.js','customer_library.js','customer_library.css','customer_library_app.js',
 'liuyao_hexagram.js','liuyao_najia.js','liuyao_methods_app.js','liuyao_tabs_professional.js','liuyao_tabs_professional.css',
 'liuyao_classics_data.js','liuyao_line_explanations_384.js'))
MIME = {'html':'text/html','js':'application/javascript','css':'text/css'}


def is_preview(target):
    p=urlsplit(target).path
    return p==BASE or p.startswith(BASE+'/')


@lru_cache(maxsize=1)
def _read_assets():
    archive=Path(__file__).with_name('mobile_preview_assets.zip')
    with ZipFile(archive) as z:
        if len(z.namelist()) != len(ASSETS) or set(z.namelist())!=ASSETS:
            raise RuntimeError('invalid public preview manifest')
        return {n:z.read(n) for n in ASSETS}


def serve(handler,head=False):
    path=urlsplit(handler.path).path
    if path==BASE:
        handler.send_response(308);handler.send_header('Location',BASE+'/');handler.send_header('Content-Length','0')
        handler.send_header('Cache-Control','no-store');handler.end_headers();return
    n=path[len(BASE)+1:] or 'index.html'
    if n not in ASSETS:
        handler.send_error(404);return
    scope=SITE+BASE+'/'
    bind=handler.server.server_address
    # Only the explicitly bound loopback test instance can use a non-Render source origin.
    if bind[0]=='127.0.0.1' and handler.headers.get('Host')==f'127.0.0.1:{bind[1]}':
        scope=f'http://127.0.0.1:{bind[1]}{BASE}/'
    body=_read_assets()[n]
    kind=MIME[n.rsplit('.',1)[1]]
    handler.send_response(200)
    handler.send_header('Content-Type',kind+'; charset=utf-8')
    handler.send_header('Content-Length',str(len(body)))
    handler.send_header('Cache-Control','no-store')
    handler.send_header('Referrer-Policy','no-referrer')
    handler.send_header('X-Content-Type-Options','nosniff')
    handler.send_header('X-Robots-Tag','noindex, nofollow')
    handler.send_header('X-Frame-Options','DENY')
    handler.send_header('Cross-Origin-Opener-Policy','same-origin')
    handler.send_header('Permissions-Policy','camera=(), microphone=(), geolocation=(), payment=(), clipboard-read=()')
    if n.endswith('.html'):
        handler.send_header('Content-Security-Policy',
         "sandbox allow-scripts allow-downloads; default-src 'none'; script-src 'unsafe-inline' "+scope+
         "; style-src 'unsafe-inline' "+scope+"; img-src data: blob:; font-src data:; "+
         "connect-src 'none'; form-action 'none'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
    handler.end_headers()
    if not head:handler.wfile.write(body)
