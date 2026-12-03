import urllib.request
import xml.etree.ElementTree as ET

SITE = "https://www.defencepost.live"
NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"

def verify(name):
    with urllib.request.urlopen(f"{SITE}/{name}", timeout=45) as response:
        if response.status != 200:
            raise RuntimeError(f"{name}: HTTP {response.status}")
        root = ET.fromstring(response.read(50 * 1024 * 1024 + 1))
    if root.tag != NS + "urlset":
        raise ValueError(f"{name}: invalid sitemap root")
    urls = [node.text or "" for node in root.iter(NS + "loc")]
    if any(not u.startswith(SITE + "/") for u in urls):
        raise ValueError(f"{name}: unexpected URL origin")
    if name == "sitemap.xml" and not any("/article/" in u for u in urls):
        raise ValueError("Main sitemap has no published articles")
    print(f"{name}: valid XML, {len(urls)} URLs")

if __name__ == "__main__":
    verify("sitemap.xml")
    verify("news-sitemap.xml")
