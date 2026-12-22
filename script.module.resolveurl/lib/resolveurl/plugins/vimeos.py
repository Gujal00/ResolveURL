"""
    Plugin for ResolveURL
    Copyright (C) 2025 gujal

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


class VimeosResolver(ResolveUrl):
    name = 'Vimeos'
    domains = ['vimeos.net']
    pattern = r'(?://|\.)(vimeos\.net)/(?:embed-)?([a-zA-Z0-9]+)'

    def get_media_url(self, host, media_id, subs=False):
        web_url = self.get_url(host, media_id)
        ref = urllib_parse.urljoin(web_url, '/')
        headers = {'User-Agent': common.RAND_UA}
        html = self.net.http_GET(web_url, headers=headers).content
        pdata = helpers.get_hidden(html)
        headers.update({'Referer': ref,
                        'Origin': ref[:-1]})
        html = self.net.http_POST(web_url, form_data=pdata, headers=headers).content
        r = re.search(r'"url":"([^"]+)', html)
        t = re.search(r'"credential":"([^"]+)', html)
        if r and t:
            headers.update({'X-XVS-Playback': t.group(1)})
            url = r.group(1) + helpers.append_headers(headers)
            if subs:
                subtitles = helpers.scrape_subtitles(helpers.get_packed_data(html))
                return url, subtitles
            return url

        raise ResolverError("Unable to locate stream URL.")

    def get_url(self, host, media_id):
        return self._default_get_url(host, media_id, template='https://{host}/embed-{media_id}.html')
