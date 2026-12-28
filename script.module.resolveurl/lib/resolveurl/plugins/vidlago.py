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
import re
from six.moves import urllib_parse
from resolveurl import common
from resolveurl.lib import helpers
from resolveurl.resolver import ResolveUrl, ResolverError

UUID = re.compile(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}')


class VidlagoResolver(ResolveUrl):
    name = 'Vidlago'
    domains = ['vidlago.com']
    pattern = r'(?://|\.)(vidlago\.com)/(?:v|e|embed|download)/([0-9A-Za-z_-]+)'

    def get_media_url(self, host, media_id):
        web_url = self.get_url(host, media_id)
        origin = 'https://{0}'.format(host)
        ua = common.RAND_UA
        headers = {'User-Agent': ua, 'Referer': origin + '/'}
        html = self.net.http_GET(web_url, headers=headers).content
        vid = UUID.search(html)
        if not vid:
            raise ResolverError('Unable to locate video id')

        headers['Referer'] = web_url
        post_headers = dict(headers, Origin=origin)
        play = self.net.http_POST(origin + '/api/playback/sessions',
                                  form_data={'videoId': vid.group(0)},
                                  headers=post_headers, jdata=True).content
        stream = json.loads(play).get('streamUrl')
        if not stream:
            raise ResolverError('Unable to locate stream')

        media_url = self.net.http_GET(urllib_parse.urljoin(origin, stream), headers=headers).get_url()
        if not media_url or '.m3u8' not in media_url:
            raise ResolverError('Unable to resolve stream')

        return media_url + helpers.append_headers({'User-Agent': ua, 'Referer': web_url})

    def get_url(self, host, media_id):
        return self._default_get_url(host, media_id, template='https://{host}/v/{media_id}')
