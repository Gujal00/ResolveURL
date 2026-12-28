"""
    Plugin for ResolveURL
    Copyright (C) 2026 TempleLain

    This program is free software: you can redistribute it and/or modify
    it under the terms of the GNU General Public License as published by
    the Free Software Foundation, either version 3 of the License, or
    (at your option) any later version.

    This program is distributed in the hope that it will be useful,
    but WITHOUT ANY WARRANTY; without even the implied warranty of
    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
    GNU General Public License for more details.

    You should have received a copy of the GNU General Public License
    along with this program.  If not, see <http://www.gnu.org/licenses/>.
"""

import json
import random
import re
from six.moves import urllib_parse
from resolveurl import common
from resolveurl.lib import helpers
from resolveurl.resolver import ResolveUrl, ResolverError


class StreamOriginResolver(ResolveUrl):
    name = 'StreamOrigin'
    domains = ['streamorigin.cc', 'embedorigin.cc', 'ano.cx']
    pattern = r'(?://|\.)((?:(?:embed|stream)origin|ano)\.c[cx])/e/([0-9a-zA-Z]+(?:\$\$https?://\S+)?)'

    def get_media_url(self, host, media_id):
        # files can be locked to the site that embeds them, that site comes in as $$<referer>
        media_id, _, referer = media_id.partition('$$')
        web_url = self.get_url(host, media_id)
        rurl = urllib_parse.urljoin(web_url, '/')
        headers = {
            'User-Agent': common.RAND_UA,
            'Referer': urllib_parse.urljoin(referer, '/') if referer else rurl
        }
        data = self.get_play_data(web_url, headers)
        if data.get('ad') and not data.get('hls'):
            # the page starts without a link: its player checks in with the view token first,
            # only then the page hands out the signed link for the ad token
            beat_url = urllib_parse.urljoin(web_url, '/app/v1/play/{0}/beat'.format(media_id))
            beat = {'session': '%x' % random.getrandbits(64), 'view': data.get('view')}
            self.net.http_POST(beat_url, form_data=beat, headers=headers, jdata=True)
            query = {'ad': data.get('ad')}
            if data.get('f'):
                # the player sends the ad token run through the hash function in f as k,
                # without it the link counts as expired
                query['k'] = js_hash(data.get('f'), data.get('ad'))
            data = self.get_play_data(web_url + '?' + urllib_parse.urlencode(query), headers)
        # keep the master playlist: the audio is a separate rendition, the video playlist alone is silent
        src = data.get('hls')
        if src:
            headers.update({'Referer': rurl})
            return src + helpers.append_headers(headers)

        raise ResolverError('Video Link Not Found')

    def get_play_data(self, url, headers):
        html = self.net.http_GET(url, headers=headers).content
        r = re.search(r'id="so-play"[^>]*>(.+?)</script>', html, re.DOTALL)
        if not r:
            raise ResolverError('Video Link Not Found')
        play = json.loads(r.group(1))
        if play.get('error'):
            # e.g. 'No file' or 'Video embed restricted for this domain'
            raise ResolverError(play.get('error'))
        return play.get('data') or {}

    def get_url(self, host, media_id):
        if host == 'streamorigin.cc':
            # only redirects to the embed domain
            host = 'embedorigin.cc'
        return self._default_get_url(host, media_id, template='https://{host}/e/{media_id}')


def _u32(x):
    return int(x) & 0xFFFFFFFF


def _i32(x):
    return (_u32(x) ^ 0x80000000) - 0x80000000


def _to_base(num, base):
    num, base, out = int(num), int(base), ''
    if not 2 <= base <= 36:
        raise ValueError(base)
    sign, num = '-' if num < 0 else '', abs(num)
    while True:
        num, digit = divmod(num, base)
        out = '0123456789abcdefghijklmnopqrstuvwxyz'[digit] + out
        if not num:
            return sign + out


# JS operators on numbers: + - * work on doubles, the bitwise ones on 32 bit integers
_PREC = {'|': 1, '^': 2, '&': 3, '<': 4, '<<': 5, '>>': 5, '>>>': 5, '+': 6, '-': 6, '*': 7}
_OPS = {
    '+': lambda a, b: float(a) + b,
    '-': lambda a, b: float(a) - b,
    '*': lambda a, b: float(a) * b,
    '<': lambda a, b: a < b,
    '&': lambda a, b: _i32(a) & _i32(b),
    '|': lambda a, b: _i32(a) | _i32(b),
    '^': lambda a, b: _i32(a) ^ _i32(b),
    '<<': lambda a, b: _i32(_i32(a) << (_u32(b) & 31)),
    '>>': lambda a, b: _i32(a) >> (_u32(b) & 31),
    '>>>': lambda a, b: _u32(a) >> (_u32(b) & 31),
    'Math.imul': lambda a, b: _i32(_i32(a) * _i32(b)),
}


def js_hash(code, text):
    # f is the body of a small JS function over t (integer maths on its characters) that the page
    # builds anew for every visit, so it is evaluated here instead of matched
    toks = re.findall(r'\d+|[A-Za-z_$][\w$.]*|>>>|>>|<<|\+\+|\S', code) + ['']
    pos = [0]

    def take(want=None):
        tok = toks[pos[0]]
        if not tok or want not in (None, tok):
            raise ResolverError('Unable to sign the link')
        pos[0] += 1
        return tok

    def expr(level=1):
        tok = take()
        if tok == '(':
            node = expr()
            take(')')
        elif tok.isdigit():
            node = ('n', int(tok))
        elif tok in ('Math.imul', 't.charCodeAt') or tok.endswith('.toString'):
            take('(')
            node = [tok, expr()]
            while toks[pos[0]] == ',':
                take()
                node.append(expr())
            take(')')
        else:
            node = ('v', tok)
        while _PREC.get(toks[pos[0]], 0) >= level:
            op = take()
            node = (op, node, expr(_PREC[op] + 1))
        if level == 1 and toks[pos[0]] == '?':
            take()
            yes = expr()
            take(':')
            node = ('?', node, yes, expr())
        return node

    def block(end):
        stmts = []
        while toks[pos[0]] != end:
            tok = take()
            if tok == 'for':
                take('(')
                take(';')
                cond = expr()
                take(';')
                var = take()
                take('++')
                take(')')
                take('{')
                stmts.append(('for', cond, var, block('}')))
                take('}')
            elif tok == 'return':
                stmts.append(('ret', expr()))
            elif tok != 'var':
                # 'var a=1,b' are plain assignments, a bare name starts at 0
                value = ('n', 0)
                if toks[pos[0]] == '=':
                    take()
                    value = expr()
                stmts.append(('set', tok, value))
            if toks[pos[0]] in (';', ','):
                take()
        return stmts

    def ev(node, env):
        if node[0] == 'n':
            return node[1]
        if node[0] == 'v':
            return env[node[1]]
        if node[0] == '?':
            return ev(node[2], env) if ev(node[1], env) else ev(node[3], env)
        args = [ev(arg, env) for arg in node[1:]]
        if node[0] == 't.charCodeAt':
            return ord(text[int(args[0])])
        if node[0].endswith('.toString'):
            return _to_base(env[node[0][:-9]], args[0])
        return _OPS[node[0]](*args)

    def run(stmts, env):
        for stmt in stmts:
            if stmt[0] == 'set':
                env[stmt[1]] = ev(stmt[2], env)
            elif stmt[0] == 'ret':
                return ev(stmt[1], env)
            else:
                for _ in range(100000):
                    if not ev(stmt[1], env):
                        break
                    run(stmt[3], env)
                    env[stmt[2]] += 1
                else:
                    raise ResolverError('Unable to sign the link')

    try:
        result = run(block(''), {'t.length': len(text)})
    except (ArithmeticError, IndexError, KeyError, TypeError, ValueError):
        result = None
    if result is None:
        raise ResolverError('Unable to sign the link')
    return result
