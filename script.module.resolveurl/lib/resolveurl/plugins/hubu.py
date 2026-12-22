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


class HubuResolver(ResolveUrl):
    name = 'Hubu'
    domains = ['hubu.cloud']
    pattern = r'(?://|\.)(hubu\.cloud)/video/embed/([0-9a-f]{32})'

    def get_media_url(self, host, media_id):
        web_url = self.get_url(host, media_id)
        headers = {
            'User-Agent': common.RAND_UA,
            'Referer': 'https://{0}/'.format(host)
        }
        html = self.net.http_GET(web_url, headers=headers).content
        # the embed player carries the mp4 as a plain html5 source with a download token
        r = re.search(r'''<source[^>]+src=["']([^"']+)["'][^>]*type=["']video/mp4''', html)
        if r:
            # the path ends in the raw file name, umlauts included
            source = r.group(1).replace('&amp;', '&').encode('utf-8')
            return urllib_parse.quote(source, '/:?=&%') + helpers.append_headers(headers)
        raise ResolverError('Video not found')

    def get_url(self, host, media_id):
        # the page wants a player size after the id, the file name behind it is optional
        return self._default_get_url(host, media_id, template='https://{host}/video/embed/{media_id}/735x414')
