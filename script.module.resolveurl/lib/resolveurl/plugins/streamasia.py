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


class StreamAsiaResolver(ResolveUrl):
    name = 'StreamAsia'
    domains = ['streamasia.live', 'asiastreampro.com']
    pattern = r'(?://|\.)(streamasia\.live|asiastreampro\.com)/(?:e|d)/([0-9a-zA-Z_-]+)'

    def get_media_url(self, host, media_id):
        web_url = self.get_url(host, media_id)
        headers = {'User-Agent': common.RAND_UA}
        response = self.net.http_GET(web_url, headers=headers)
        r = re.search(r'<iframe[^>]+?[?&;]src=([^&"]+)', response.content)
        if r:
            web_url = response.get_url()  # asiastreampro.com redirects to streamasia.live
            headers.update({'Referer': urllib_parse.urljoin(web_url, '/')})
            return urllib_parse.urljoin(web_url, urllib_parse.unquote(r.group(1))) + helpers.append_headers(headers)

        raise ResolverError('Video Link Not Found')

    def get_url(self, host, media_id):
        return self._default_get_url(host, media_id, template='https://{host}/e/{media_id}')
