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

import re
from six.moves import urllib_parse
from resolveurl import common
from resolveurl.lib import helpers
from resolveurl.resolver import ResolveUrl, ResolverError


class NuploadResolver(ResolveUrl):
    name = 'Nupload'
    domains = ['nupload.my', 'nupload.me']
    pattern = r'(?://|\.)(nupload\.(?:my|me))/watch/([0-9a-zA-Z]+)'

    def get_media_url(self, host, media_id):
        web_url = self.get_url(host, media_id)
        headers = {'User-Agent': common.RAND_UA}
        response = self.net.http_GET(web_url, headers=headers)
        html = response.content

        # the stream host is an array of base64 chunks, each holding a char code
        # among junk letters, shifted by an offset that changes on every page load
        r = re.search(
            r'''(\w+)\.forEach\(\s*function\s*\w*\s*\(\s*\w+\s*\)\s*\{\s*\w+\s*\+=\s*String\.fromCharCode\(\s*parseInt\('''
            r'''\s*atob\(\s*\w+\s*\)\s*\.replace\(\s*/\\D/g\s*,\s*['"]{2}\s*\)\s*\)\s*-\s*(\d+)\s*\)''',
            html
        )
        s = re.search(r'''file\s*:\s*\w+\s*\+\s*["']\?s=["']\s*\+\s*(\w+)''', html)
        if r and s:
            chunks = re.search(r'var\s+' + re.escape(r.group(1)) + r'\s*=\s*\[([^\]]*)\]', html)
            session = re.search(r'''\b''' + re.escape(s.group(1)) + r'''\s*=\s*["']([^"']*)''', html)
            if chunks and session and session.group(1):
                offset = int(r.group(2))
                base = ''.join(
                    chr(int(re.sub(r'\D', '', helpers.b64decode(x))) - offset)
                    for x in re.findall(r'"([^"]+)"', chunks.group(1))
                )
                if base.startswith('http'):
                    rurl = urllib_parse.urljoin(response.get_url(), '/')
                    # the cdn sends a decoy page without a nupload referer
                    # and refuses the segments without the origin
                    headers.update({'Referer': rurl, 'Origin': rurl[:-1]})
                    # follow the redirect here so the player gets the .m3u8 extension
                    stream_url = helpers.get_redirect_url(base + '?s=' + session.group(1), headers=headers)
                    return stream_url + helpers.append_headers(headers)

        raise ResolverError('Video Link Not Found')

    def get_url(self, host, media_id):
        return self._default_get_url(host, media_id, template='https://{host}/watch/{media_id}')
