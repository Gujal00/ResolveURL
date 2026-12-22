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
            data = self.get_play_data(web_url + '?' + urllib_parse.urlencode({'ad': data.get('ad')}), headers)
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
