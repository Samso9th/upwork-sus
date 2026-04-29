import requests


class DexScreener:
    BASE_URL = "https://api.dexscreener.com"

    def __init__(self, chain_id: str) -> None:
        self.chain_id = chain_id

    def _get_full_pair_data(self, pair_address: str) -> dict:
        url = f"{self.BASE_URL}/latest/dex/pairs/{self.chain_id}/{pair_address}"
        resp = requests.get(url)
        resp.raise_for_status()
        return resp.json()

    def get_links(self, pair_address: str) -> list:
        pair_data = self._get_full_pair_data(pair_address)
        links = []
        for ws in pair_data["pair"]["info"].get("websites", []):
            links.append({"label": ws["label"], "url": ws["url"]})
        for social in pair_data["pair"]["info"].get("socials", []):
            links.append({"label": social["type"], "url": social["url"]})
        return links
