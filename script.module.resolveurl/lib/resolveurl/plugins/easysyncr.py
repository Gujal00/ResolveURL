"""
    Plugin for ResolveURL
    Copyright (C) 2026 gujal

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
from resolveurl.lib import helpers
from resolveurl import common
from resolveurl.resolver import ResolveUrl, ResolverError


class EasySyncrResolver(ResolveUrl):
    name = 'EasySyncr'
    domains = ['www.easysyncr.me']
    pattern = r'(?://|\.)(www\.easysyncr\.me)/([0-9a-zA-Z]+(?:\$\$https?://\S+)?)'

    def get_media_url(self, host, media_id):
        media_id, _, referer = media_id.partition('$$')
        web_url = self.get_url(host, media_id)
        ref = urllib_parse.urljoin(web_url, '/')
        headers = {
            'User-Agent': common.RAND_UA,
            'Referer': urllib_parse.urljoin(referer, '/') if referer else ref
        }
        resp = self.net.http_GET(web_url, headers=headers).content
        r = re.search(r'<a\s*href="([^"]+)"\s*class="btn', resp)
        if r:
            if referer:
                headers.update({'Referer': ref})
            resp = self.net.http_GET(
                urllib_parse.urljoin(web_url, r.group(1).replace('&amp;', '&')),
                headers=headers
            ).content
            r = re.search(r'<a\s*href="([^"]+)"\s*class="btn', resp)
            if r:
                common.kodi.sleep(3000)
                str_url = helpers.get_redirect_url(
                    urllib_parse.urljoin(web_url, r.group(1).replace('&amp;', '&')),
                    headers=headers
                )
                return str_url + helpers.append_headers(headers)

        raise ResolverError('Video Link Not Found')

    def get_url(self, host, media_id):
        return self._default_get_url(host, media_id, 'https://{host}/{media_id}')
