from __future__ import annotations
import hashlib
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
import httpx

DATASETS = {
    'assessor_roll': 'wv5m-vpq2', 'soft_story': 'beah-shgi',
    'permits': 'i98e-djp9', 'permits_new': 'tyz3-vt28',
    'footprints': 'ynuv-fyni', 'property_classes': 'pa56-ek2h',
}

class SourceError(RuntimeError):
    pass

class Socrata:
    def __init__(self, cache: Path, *, offline=False, refresh=False, client=None):
        self.cache = Path(cache)
        self.cache.mkdir(parents=True, exist_ok=True)
        self.offline, self.refresh = offline, refresh
        self.client = client or httpx.Client(timeout=45, follow_redirects=True)
        self.receipts = {}

    def get(self, path, params=None):
        url = str(httpx.URL(path if path.startswith('https://') else 'https://data.sfgov.org/' + path, params=params))
        key = hashlib.sha256(url.encode()).hexdigest()
        file = self.cache / (key + '.json')
        if file.exists() and not self.refresh:
            envelope = json.loads(file.read_text())
            digest = hashlib.sha256(json.dumps(envelope['data'], sort_keys=True).encode()).hexdigest()
            if digest != envelope['sha256'] or envelope['url'] != url:
                raise SourceError('Cache integrity failure: ' + str(file))
        else:
            if self.offline:
                raise SourceError('Missing offline response: ' + url)
            for attempt in range(4):
                try:
                    response = self.client.get(url)
                    if response.status_code == 429 or response.status_code >= 500:
                        if attempt < 3:
                            time.sleep(min(2 ** attempt, 8))
                            continue
                    response.raise_for_status()
                    data = response.json()
                    break
                except (httpx.HTTPError, ValueError) as exc:
                    if attempt == 3:
                        raise SourceError('Source unavailable: ' + url) from exc
                    time.sleep(2 ** attempt)
            envelope = {'url': url, 'retrieved_at': datetime.now(timezone.utc).isoformat(),
                        'sha256': hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest(), 'data': data}
            temp = file.with_suffix('.tmp')
            temp.write_text(json.dumps(envelope, sort_keys=True))
            os.replace(temp, file)
        self.receipts[key] = {k: v for k, v in envelope.items() if k != 'data'}
        return envelope

    def metadata(self, source):
        return self.get('api/views/' + DATASETS[source] + '.json')

    def rows(self, source, where, *, order=':id', select=None):
        result, receipts = [], []
        for offset in range(0, 100000, 1000):
            params = {'$where': where, '$order': order, '$limit': '1000', '$offset': str(offset)}
            if select:
                params['$select'] = select
            envelope = self.get('resource/' + DATASETS[source] + '.json', params)
            rows = envelope['data']
            if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
                raise SourceError('Unexpected Socrata payload')
            result.extend(rows)
            receipts.append(envelope)
            if len(rows) < 1000:
                return result, receipts
        raise SourceError('Pagination limit reached; refusing truncated result')
