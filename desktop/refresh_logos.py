"""Refresh bundled website icons from a reviewed list of public company domains.

Maintainer command only. Never pass profile data, emails or browser history to
a favicon service. Review the resulting diff before shipping the icon pack.
"""

import base64
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen

from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtGui import QImage, QImageWriter

# Use company sites, excluding shared opt-out providers and form hosts.
DOMAINS = """
spokeo.com beenverified.com peoplefinders.com intelius.com whitepages.com acxiom.com
transunion.com dnb.com deepsync.com experian.com equifax.com precisely.com urbanscience.com
definitivehc.com semasio.com aristotle.com blackpearl.com wiland.com finthrive.com ididata.com
inmar.com infillion.com nielsen.com leadfeeder.com ziffdavis.com eab.com salesintel.io
vistarmedia.com thebridgecorp.com lookify.io data-axle.com peopledatalabs.com rrd.com
veeva.com demandbase.com melissa.com nuwber.com juicebox.ai azira.com brandwatch.com
triplelift.com alliantinsight.com statara.com leadiq.com 6sense.com magnite.com catalina.com
quad.com hightouch.com lightboxre.com datonics.com maxmind.com anteriad.com apollo.io
liveramp.com amplemarket.com yobi.ai outlogic.io altrata.com sheerid.com thomsonreuters.com
stackadapt.com merkle.com foursquare.com zoominfo.com deloitte.com blackbaud.com
pipl.com lexisnexis.com rocketreach.co webbula.com civisanalytics.com datanyze.com
dice.com cognism.com windfall.com leadspace.com clay.com buxtonco.com porchgroupmedia.com
semcasting.com faraday.ai warmly.ai swordfish.ai nexxen.com revealmobile.com propertyradar.com
truepeoplesearch.com familytreenow.com pubmatic.com fusion92.com bdex.com unacast.com
ipapi.co blis.com spydialer.com visualvisitor.com postpilot.com snov.io jdpower.com
babelstreet.com videoamp.com loopme.com penlink.com ispot.tv veraset.com cuebiq.com
theorg.com claritas.com cotality.com stirista.com epsilon.com adsquare.com samba.tv
cision.com lusha.com targetsmart.com radaris.com fastpeoplesearch.com instantcheckmate.com
truthfinder.com peoplelooker.com mylife.com checkpeople.com usphonebook.com
adobe.com airbnb.com aliexpress.com apple.com bestbuy.com booking.com bumble.com
canadiantire.ca cash.app craigslist.org cvs.com discord.com doordash.com dropbox.com
ebay.com etsy.com expedia.com facebook.com google.com homedepot.com ikea.com instacart.com
instagram.com kroger.com linkedin.com loblaw.ca lyft.com microsoft.com netflix.com
nextdoor.com nike.com nintendo.com openai.com paypal.com pinterest.com playstation.com
samsung.com us.shein.com shop.app snapchat.com spotify.com squareup.com store.steampowered.com
stripe.com target.com telegram.org temu.com ticketmaster.com tiktok.com tinder.com
twitch.tv uber.com venmo.com walgreens.com walmart.com whatsapp.com x.com yelp.com zillow.com zoom.com
""".split()


def fetch(domain: str) -> str | None:
    """Keep bounded raster icons only. Drop errors and generic placeholders."""
    try:
        with urlopen(f'https://www.google.com/s2/favicons?domain={domain}&sz=64', timeout=8) as response:
            data = response.read(262145)
    except OSError:
        return None
    if len(data) > 262144 or not data.startswith(b'\x89PNG\r\n\x1a\n'):
        return None
    if not all(16 <= int.from_bytes(data[i : i + 4], 'big') <= 128 for i in (16, 20)):
        return None
    image = QImage.fromData(data)
    if image.isNull():
        return None
    buffer = QBuffer()
    if buffer.open(QIODevice.OpenModeFlag.WriteOnly) and QImageWriter(buffer, b'png').write(image):
        return base64.b64encode(buffer.data().data()).decode()
    return None


def main() -> None:
    """Keep last known icons when offline and prune removed domains."""
    path = Path(__file__).parent / 'icons' / 'brokers.json'
    previous = json.loads(path.read_text('ascii')) if path.exists() else {}
    with ThreadPoolExecutor(max_workers=5) as pool:
        icons = {k: v or previous.get(k) for k, v in zip(DOMAINS, pool.map(fetch, DOMAINS))}
    usable = {k: v for k, v in icons.items() if v and list(icons.values()).count(v) == 1}
    if not usable:
        raise RuntimeError('No company icons available.')
    path.write_text(json.dumps(usable, indent=1, sort_keys=True) + '\n', 'ascii', newline='\n')
    print(len(usable), 'icons')


if __name__ == '__main__':
    main()
