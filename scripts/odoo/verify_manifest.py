"""Read-only HTTP regression check for dashboard manifest connection exhaustion.

Run against the LAN URL; sends one bounded burst of twelve GET requests.
Does not authenticate, submit forms, or create business records.
"""

import concurrent.futures
import json
import sys
import threading
import urllib.error
import urllib.request


url = sys.argv[1].rstrip('/') + '/web/manifest.webmanifest'
barrier = threading.Barrier(12)
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def check_manifest(_):
    barrier.wait(timeout=30)
    try:
        with opener.open(url, timeout=60) as response:
            payload = json.load(response)
            assert payload.get('name') and payload.get('start_url'), 'Invalid manifest'
            return response.status
    except urllib.error.HTTPError as error:
        return error.code


with concurrent.futures.ThreadPoolExecutor(max_workers=12) as executor:
    statuses = list(executor.map(check_manifest, range(12)))
print(json.dumps({'url': url, 'concurrent_requests': 12, 'statuses': statuses}))
assert all(status == 200 for status in statuses), 'Manifest request failed'
